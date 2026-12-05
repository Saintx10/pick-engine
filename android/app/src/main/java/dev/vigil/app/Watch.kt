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
import java.time.OffsetDateTime
import java.util.concurrent.TimeUnit

/**
 * The phone's own watch. Every 15 minutes (every 3 while a call is being played)
 * it reads /api/today, where every call of the day is already settled by the
 * Machine's own rules, and tells you:
 *   - the day's numbers are in
 *   - Admin's One kicks off in about half an hour
 *   - Admin's One landed or missed, the moment its match ends
 *   - the Machine's running tally (one notification, kept up to date)
 *   - The Number landed or fell, once every leg is settled
 *   - an evidence verdict changed, and Relevant itself was updated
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

    private fun pick(c: JSONObject): String {
        val label = c.optString("label")
        if (label.isNotEmpty() && label != "null") return label     // only OR calls carry a line ("Chelsea or Over 2.5 Goals")
        val sel = c.optString("selection")
        val who = when (sel) { "Home" -> c.optString("home"); "Away" -> c.optString("away"); else -> sel }
        return "$who, ${c.optString("market")}"
    }

    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val ctx = applicationContext
        Notify.channels(ctx)
        val t = get("api/today")
        var playing = false
        if (t != null && t.optString("date").isNotEmpty()) {
            val date = t.optString("date")
            val calls = t.optJSONArray("calls") ?: JSONArray()
            val list = (0 until calls.length()).map { calls.getJSONObject(it) }
            val machine = list.filter { it.optString("product") == "machine" && !it.optBoolean("withdrawn") }
            val one = list.firstOrNull { it.optString("product") == "one" }
            val legs = list.filter { it.optString("product") == "number" }
            playing = list.any { it.optString("state") == "in" }

            // the day's numbers are in
            if (once("day:$date")) {
                val parts = mutableListOf("${machine.size} relevant of ${t.optInt("studied")} observed.")
                one?.let { parts.add("Admin's One: ${pick(it)}${if (it.has("odds") && !it.isNull("odds")) ", ${"%.2f".format(it.optDouble("odds"))}" else ""}.") }
                if (!t.isNull("number")) parts.add("The Number: ${"%.2f".format(t.optDouble("number"))}, ${legs.size} legs.")
                Notify.send(ctx, "picks", 100, "Today's numbers are in", parts.joinToString(" "), "brief")
            }

            // Admin's One, half an hour before
            one?.let { o ->
                val mins = try { java.time.Duration.between(OffsetDateTime.now(), OffsetDateTime.parse(o.optString("kickoff"))).toMinutes() } catch (e: Exception) { -1 }
                if (mins in 0..35 && once("one-soon:$date")) {
                    Notify.send(ctx, "one", 101, "Admin's One kicks off in $mins min", "${o.optString("match")}: ${pick(o)}", "finch")
                }
                if (o.optString("state") == "post" && o.optString("standing") in listOf("win", "lose", "void") && once("one-end:$date")) {
                    val s = o.optString("standing")
                    val head = when (s) { "win" -> "Admin's One landed"; "lose" -> "Admin's One missed"; else -> "Admin's One: void" }
                    Notify.send(ctx, "one", 102, head, "${o.optString("match")} ${o.optString("score")}: ${pick(o)}", "finch")
                }
            }

            // the Machine's running tally: one notification, updated as matches end
            val done = machine.filter { it.optString("state") == "post" && it.optString("standing") in listOf("win", "lose") }
            val tallyKey = "tally:$date:${done.size}"
            if (done.isNotEmpty() && once(tallyKey)) {
                val w = done.count { it.optString("standing") == "win" }
                val left = machine.size - done.size
                val last = done.last()
                Notify.send(ctx, "results", 103, "Machine: $w landed, ${done.size - w} missed${if (left > 0) ", $left to play" else ""}",
                    "Latest: ${last.optString("match")} ${last.optString("score")}, ${pick(last)} ${if (last.optString("standing") == "win") "landed" else "missed"}.", "machine")
            }

            // The Number, once every leg is settled
            if (legs.isNotEmpty() && legs.all { it.optString("state") == "post" && it.optString("standing") in listOf("win", "lose", "void") }
                && once("number:$date")) {
                val fell = legs.any { it.optString("standing") == "lose" }
                Notify.send(ctx, "results", 104, if (fell) "The Number fell" else "The Number landed",
                    "${if (!t.isNull("number")) "%.2f".format(t.optDouble("number")) + ", " else ""}${legs.count { it.optString("standing") == "win" }} of ${legs.size} legs landed.", "number")
            }
        }

        // the evidence: a verdict changed
        get("scorecard.json")?.let { sc ->
            val p = sc.optJSONObject("products")
            for (name in listOf("Machine", "The One", "The Number")) {
                val v = p?.optJSONObject(name)?.optJSONObject("verdict") ?: continue
                val st = v.optString("status")
                if (st.isNotEmpty() && st != "not enough evidence yet" && once("verdict:$name:$st")) {
                    Notify.send(ctx, "evidence", 105 + name.length, "Evidence: ${if (name == "The One") "Admin's One" else name} — $st", v.optString("line"), "brief")
                }
            }
            val kf = sc.optJSONObject("knew_first")?.optString("status")
            if (kf != null && kf in listOf("knew first", "did not know first") && once("knew:$kf")) {
                Notify.send(ctx, "evidence", 110, "Evidence: the Machine $kf", "Measured against the market's move after each call was stamped.", "brief")
            }
        }

        // Relevant itself was updated
        get("update.json")?.let { u ->
            val id = u.optString("id")
            if (id.isNotEmpty() && once("update:$id")) Notify.send(ctx, "updates", 111, u.optString("title"), u.optString("text"), "brief")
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
