package dev.vigil.app

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import org.json.JSONObject

object Notify {
    val CHANNELS = mapOf(
        "picks" to "The day's numbers",
        "calls" to "Calls from the Machine",
        "goals" to "Goals for your teams",
        "kickoffs" to "Kick-offs and reminders",
    )

    fun channels(ctx: Context) {
        if (Build.VERSION.SDK_INT < 26) return
        val nm = ctx.getSystemService(NotificationManager::class.java)
        CHANNELS.forEach { (id, name) ->
            val imp = if (id == "goals" || id == "kickoffs") NotificationManager.IMPORTANCE_HIGH else NotificationManager.IMPORTANCE_DEFAULT
            nm.createNotificationChannel(NotificationChannel(id, name, imp))
        }
    }

    fun allowed(ctx: Context, kind: String): Boolean {
        val raw = ctx.getSharedPreferences("vigil", Context.MODE_PRIVATE).getString("prefs", null) ?: return true
        return try { JSONObject(raw).optBoolean(kind, true) } catch (e: Exception) { true }
    }

    fun send(ctx: Context, kind: String, id: Int, title: String, text: String, tab: String) {
        if (!allowed(ctx, kind)) return
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(ctx, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return
        val open = PendingIntent.getActivity(ctx, id,
            Intent(ctx, MainActivity::class.java).putExtra("tab", tab).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        val n = NotificationCompat.Builder(ctx, kind)
            .setSmallIcon(R.drawable.ic_stat)
            .setColor(0xFFF2C230.toInt())
            .setContentTitle(title).setContentText(text)
            .setStyle(NotificationCompat.BigTextStyle().bigText(text))
            .setAutoCancel(true).setContentIntent(open).build()
        NotificationManagerCompat.from(ctx).notify(id, n)
    }
}

class ReminderReceiver : BroadcastReceiver() {
    override fun onReceive(ctx: Context, intent: Intent) {
        Notify.channels(ctx)
        Notify.send(ctx, "kickoffs", (intent.getStringExtra("id") ?: "r").hashCode(),
            intent.getStringExtra("title") ?: "Kick-off soon", "Kick-off in 30 minutes.", "planner")
    }
}
