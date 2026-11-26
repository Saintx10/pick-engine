package dev.vigil.app

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.Constraints
import androidx.work.NetworkType
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.TimeUnit

/**
 * The phone keeps its own small watch: new picks, new calls, and your teams'
 * kick-offs and goals. Every 15 minutes normally, every 3 while one of your
 * teams is playing.
 */
class Watch(ctx: Context, params: WorkerParameters) : CoroutineWorker(ctx, params) {
    private val prefs = ctx.getSharedPreferences("vigil", Context.MODE_PRIVATE)
    private val base = BuildConfig.SITE_URL.trimEnd('/')

    private fun get(path: String): JSONObject? = try {
        val c = URL("$base/$path").openConnection() as HttpURLConnection
        c.connectTimeout = 15000; c.readTimeout = 20000
        c.setRequestProperty("Cache-Control", "no-cache")
        c.inputStream.bufferedReader().use { JSONObject(it.readText()) }
    } catch (e: Exception) { null }

    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val ctx = applicationContext
        Notify.channels(ctx)
        get("latest.json")?.let { doc ->
            val date = doc.optString("date")
            if (date.isNotEmpty() && prefs.getString("seen.picks", "") != date) {
                prefs.edit().putString("seen.picks", date).apply()
                val fx = doc.optJSONArray("fixtures")
                var line = "${fx?.length() ?: 0} matches observed."
                for (i in 0 until (fx?.length() ?: 0)) {
                    val f = fx!!.getJSONObject(i)
                    if (f.optBoolean("pick_of_the_day")) {
                        val p = f.optJSONObject("pick")
                        line = "${f.optString("home")} v ${f.optString("away")}: ${p?.optString("selection")} (${p?.optString("market")}), ${p?.optDouble("min_odds")}+"
                    }
                }
                Notify.send(ctx, "picks", 1, "Today's numbers are in", line, "machine")
            }
        }
        get("calls.json")?.let { c ->
            val list = c.optJSONArray("calls")
            val key = c.optString("date") + (list?.length() ?: 0)
            if ((list?.length() ?: 0) > 0 && prefs.getString("seen.calls", "") != key) {
                prefs.edit().putString("seen.calls", key).apply()
                val first = list!!.getJSONObject(0)
                Notify.send(ctx, "calls", 2, "The Machine is calling (${list.length()})",
                    "${first.optString("match")}: ${first.optString("signal")}", "calls")
            }
        }
        var live = false
        for (hub in listOf("liverpool", "barcelona", "messi")) {
            val m = get("api/hub/$hub/matches") ?: continue
            val ev = m.optJSONObject("live") ?: continue
            live = true
            val id = ev.optString("id")
            val h = ev.optJSONObject("home"); val a = ev.optJSONObject("away")
            val score = "${h?.optString("score")}-${a?.optString("score")}"
            val name = "${h?.optString("name")} v ${a?.optString("name")}"
            val before = prefs.getString("live.$id", null)
            if (before == null) Notify.send(ctx, "kickoffs", id.hashCode(), "Kick-off", name, "clubs")
            else if (before != score) Notify.send(ctx, "goals", id.hashCode() + 7, "GOAL  $score",
                "$name, ${ev.optString("clock")}", "clubs")
            prefs.edit().putString("live.$id", score).apply()
        }
        if (live) WorkManager.getInstance(ctx).enqueueUniqueWork("vigil-live", ExistingWorkPolicy.REPLACE,
            OneTimeWorkRequestBuilder<Watch>().setInitialDelay(3, TimeUnit.MINUTES).build())
        Result.success()
    }

    companion object {
        fun start(ctx: Context) {
            val net = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()
            WorkManager.getInstance(ctx).enqueueUniquePeriodicWork("vigil-watch", ExistingPeriodicWorkPolicy.KEEP,
                PeriodicWorkRequestBuilder<Watch>(15, TimeUnit.MINUTES).setConstraints(net).build())
        }
    }
}
