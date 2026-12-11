package dev.vigil.app

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.webkit.JavascriptInterface

/** What the web app may ask of the phone: read a story, set a reminder, save settings, keep MY SLIP. */
class Bridge(private val ctx: Context) {
    @JavascriptInterface
    fun read(url: String, title: String, source: String) {
        ctx.startActivity(Intent(ctx, ReaderActivity::class.java)
            .putExtra("url", url).putExtra("title", title).putExtra("source", source)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }

    @JavascriptInterface
    fun remind(id: String, title: String, kickoffMs: Double, on: Boolean) {
        val am = ctx.getSystemService(Context.ALARM_SERVICE) as AlarmManager
        val pi = PendingIntent.getBroadcast(ctx, id.hashCode(),
            Intent(ctx, ReminderReceiver::class.java).putExtra("title", title).putExtra("id", id),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        if (on) {
            val at = kickoffMs.toLong() - 30 * 60_000L
            if (at > System.currentTimeMillis()) am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi)
        } else am.cancel(pi)
    }

    /** MY SLIP, so the phone can say when each of its legs lands or falls: ["fixture|option", ...] for a date */
    @JavascriptInterface
    fun slip(date: String, json: String) {
        ctx.getSharedPreferences("vigil", Context.MODE_PRIVATE).edit()
            .putString("slip_date", date).putString("slip", json).apply()
    }

    @JavascriptInterface
    fun prefs(json: String) {
        ctx.getSharedPreferences("vigil", Context.MODE_PRIVATE).edit().putString("prefs", json).apply()
    }
}
