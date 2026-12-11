package dev.vigil.app

import android.content.Context
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.TimeUnit

/** a JSON field as text, with JSON null read as empty (org.json would give "null") */
private fun JSONObject.s(k: String): String = if (isNull(k)) "" else optString(k)

/**
 * The phone's own watch. Every 15 minutes (every 3 while a match is being played) it reads
 * /api/tickets, where the day's board and tickets are already settled live, and tells you:
 *   - today's board is in (THE MACHINE's picks, THE NUMBER and THE ONE with their odds)
 *   - THE NUMBER and THE ONE landed or fell, the moment each is decided
 *   - each leg of MY SLIP landed or fell, and the slip as a whole
 *   - the board's day in one line once every pick is settled (one alert, not one per pick)
 *   - BLACKBOX itself was updated
 * Each thing is said once.
 */
class Watch(ctx: Context, params: WorkerParameters) : CoroutineWorker(ctx, params) {
    private val prefs = ctx.getSharedPreferences("vigil", Context.MODE_PRIVATE)
    private val base = BuildConfig.SITE_URL.trimEnd('/')

    private fun get(path: String): JSONObject? = try {
        val c = URL("$base/$path").openConnection() as HttpURLConnection
        c.connectTimeout = 15000; c.readTimeout = 25000
        c.setRequestProperty("Cache-Control", "no-cache")
        c.inputStream.bufferedReader().use { JSONObject(it.readText()) }
    } catch (e: Exception) { null }

    /** true the first time a key is seen (then remembered) */
    private fun once(key: String): Boolean {
        val seen = prefs.getStringSet("said", emptySet())!!.toMutableSet()
        if (key in seen) return false
        seen.add(key)
        if (seen.size > 600) seen.removeAll(seen.take(200).toSet())
        prefs.edit().putStringSet("said", seen).apply()
        return true
    }

    private fun legsOf(t: JSONObject): List<JSONObject> {
        val a = t.optJSONArray("legs") ?: JSONArray()
        return (0 until a.length()).map { a.getJSONObject(it) }
    }

    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val ctx = applicationContext
        Notify.channels(ctx)
        val t = get("api/tickets")
        var playing = false
        val date = t?.s("today") ?: ""
        val days = t?.optJSONArray("days") ?: JSONArray()
        val day = (0 until days.length()).map { days.getJSONObject(it) }.firstOrNull { it.s("date") == date }
        val board = t?.optJSONObject("board")
        val picks = listOf("relevant", "irrelevant").flatMap { k ->
            val a = board?.optJSONArray(k) ?: JSONArray(); (0 until a.length()).map { a.getJSONObject(it) } }
        val relevant = picks.take(board?.optJSONArray("relevant")?.length() ?: 0)
        playing = picks.any { it.s("state") == "in" }
        if (day != null && date.isNotEmpty()) {
            val tickets = listOf("climb", "anchor").mapNotNull { day.optJSONObject(it) }.filter { legsOf(it).isNotEmpty() }
            playing = playing || tickets.any { tk -> legsOf(tk).any { it.s("state") == "in" } }

            // today's board is in
            if ((tickets.isNotEmpty() || relevant.isNotEmpty()) && once("tickets:$date")) {
                val text = (listOf("${relevant.size} ${if (relevant.size == 1) "pick" else "picks"}") + tickets.map { tk ->
                    "${tk.s("name")} ${"%.2f".format(tk.optDouble("odds"))}" }).joinToString("  ·  ")
                Notify.send(ctx, "picks", 100, "Today's board is in", text, "today")
            }

            // THE NUMBER and THE ONE, once each is decided
            tickets.forEachIndexed { k, tk ->
                val st = legsOf(tk).map { it.s("standing").ifEmpty { it.s("result") } }
                val settled = legsOf(tk).all { it.s("state") == "post" || it.s("result").isNotEmpty() }
                val fell = legsOf(tk).any { it.s("result") == "lose" || (it.s("state") == "post" && it.s("standing") == "lose") }
                if ((fell || (settled && st.all { it == "win" || it == "void" })) && once("ticket:$date:$k")) {
                    val w = st.count { it == "win" }
                    Notify.send(ctx, "results", 103 + k, "${tk.s("name")} ${if (fell) "fell" else "landed"}",
                        "$w of ${st.size} legs landed.", "today")
                }
            }
        }

        // MY SLIP: each leg as it is decided, then the slip
        val slipDate = prefs.getString("slip_date", "") ?: ""
        if (slipDate.isNotEmpty() && slipDate == board?.s("date")) {
            val keys = try { JSONArray(prefs.getString("slip", "[]")).let { a -> (0 until a.length()).map { a.getString(it) } } } catch (e: Exception) { emptyList() }
            fun find(key: String): Pair<JSONObject, JSONObject>? {
                val (fid, oid) = key.split("|", limit = 2).let { it[0] to it.getOrElse(1) { "" } }
                val p = picks.firstOrNull { it.optLong("fixture_id").toString() == fid } ?: return null
                if (p.s("id") == oid) return p to p
                val more = p.optJSONArray("more") ?: return null
                return (0 until more.length()).map { more.getJSONObject(it) }.firstOrNull { it.s("id") == oid }?.let { p to it }
            }
            val legs = keys.mapNotNull { k -> find(k)?.let { k to it } }
            val done = legs.map { (k, pm) ->
                val (p, o) = pm
                val r = o.s("result").ifEmpty { if (p.s("state") == "post") o.s("standing") else "" }
                if ((r == "win" || r == "lose") && once("slip:$slipDate:$k")) {
                    Notify.send(ctx, "results", 120 + (k.hashCode() and 0x3ff), "${o.s("label").ifEmpty { o.s("selection") }} ${if (r == "win") "landed" else "fell"}",
                        "${p.s("home")} ${p.s("score")} ${p.s("away")} · MY SLIP", "today")
                }
                r
            }
            if (legs.isNotEmpty() && (done.contains("lose") || done.all { it == "win" || it == "void" }) && once("slipall:$slipDate:${keys.joinToString(",").hashCode()}")) {
                val w = done.count { it == "win" }
                Notify.send(ctx, "results", 110, "MY SLIP ${if (done.contains("lose")) "fell" else "landed"}", "$w of ${legs.size} legs landed.", "today")
            }
        }

        // the board's day, once every pick is settled
        val bdate = board?.s("date") ?: ""
        if (relevant.isNotEmpty() && relevant.all { it.s("result").isNotEmpty() || it.s("state") == "post" } && once("board:$bdate")) {
            val w = relevant.count { (it.s("result").ifEmpty { it.s("standing") }) == "win" }
            Notify.send(ctx, "results", 109, "THE MACHINE: $w of ${relevant.size} landed", "Today's board is settled.", "today")
        }

        get("update.json")?.let { u ->
            val id = u.s("id")
            if (id.isNotEmpty() && once("update:$id")) Notify.send(ctx, "updates", 111, u.s("title"), u.s("text"), "brief")
        }

        if (playing) WorkManager.getInstance(ctx).enqueueUniqueWork("vigil-live", ExistingWorkPolicy.REPLACE,
            OneTimeWorkRequestBuilder<Watch>().setInitialDelay(3, TimeUnit.MINUTES).build())
        Result.success()
    }

    companion object {
        fun start(ctx: Context) {
            val net = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()
            WorkManager.getInstance(ctx).enqueueUniquePeriodicWork("vigil-watch", ExistingPeriodicWorkPolicy.UPDATE,
                PeriodicWorkRequestBuilder<Watch>(15, TimeUnit.MINUTES).setConstraints(net).build())
            WorkManager.getInstance(ctx).enqueueUniqueWork("vigil-now", ExistingWorkPolicy.REPLACE,
                OneTimeWorkRequestBuilder<Watch>().setConstraints(net).build())
        }
    }
}
