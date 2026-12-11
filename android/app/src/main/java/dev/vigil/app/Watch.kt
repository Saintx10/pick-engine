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

/**
 * The phone's own watch. Every 15 minutes (every 3 while a leg is being played) it reads
 * /api/tickets, where the day's two tickets are already settled live, and tells you:
 *   - today's tickets are in (CLIMB and ANCHOR, with their total odds)
 *   - each ticket landed or fell, the moment it is decided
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
        val date = t?.optString("today") ?: ""
        val days = t?.optJSONArray("days") ?: JSONArray()
        val day = (0 until days.length()).map { days.getJSONObject(it) }.firstOrNull { it.optString("date") == date }
        if (day != null && date.isNotEmpty()) {
            val tickets = listOf("climb", "anchor").mapNotNull { day.optJSONObject(it) }.filter { legsOf(it).isNotEmpty() }
            playing = tickets.any { tk -> legsOf(tk).any { it.optString("state") == "in" } }

            // today's tickets are in
            if (tickets.isNotEmpty() && once("tickets:$date")) {
                val text = tickets.joinToString("  ·  ") { tk ->
                    val n = legsOf(tk).size
                    "${tk.optString("name")} ${"%.2f".format(tk.optDouble("odds"))} ($n ${if (n == 1) "leg" else "legs"})"
                }
                Notify.send(ctx, "picks", 100, "Today's tickets are in", text, "today")
            }

            // each ticket, once it is decided
            tickets.forEachIndexed { k, tk ->
                val st = legsOf(tk).map { it.optString("standing") }
                val fell = st.contains("lose")
                if ((fell || st.all { it == "win" || it == "void" }) && once("ticket:$date:${tk.optString("name")}")) {
                    val w = st.count { it == "win" }
                    Notify.send(ctx, "results", 103 + k, "${tk.optString("name")} ${if (fell) "fell" else "landed"}",
                        "$w of ${st.size} legs landed.", "today")
                }
            }
        }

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
