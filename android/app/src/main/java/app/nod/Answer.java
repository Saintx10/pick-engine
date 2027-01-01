package app.nod;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.os.Bundle;

import androidx.core.app.NotificationCompat;
import androidx.core.app.NotificationManagerCompat;
import androidx.core.app.RemoteInput;

import org.json.JSONObject;

/** An answer typed into an alert, or "Read": told to the server without opening Nod. */
public class Answer extends BroadcastReceiver {
  @Override public void onReceive(Context c, Intent i) {
    Bundle in = RemoteInput.getResultsFromIntent(i); CharSequence text = in == null ? null : in.getCharSequence("text"); String tag = i.getStringExtra("tag"), to = i.getStringExtra("to"), room = i.getStringExtra("room"); boolean group = room != null && !room.isEmpty(), read = i.getBooleanExtra("read", false); PendingResult r = goAsync();
    new Thread(() -> {
      try {
        if (read) Web.get(c, group ? "group/" + room : "chat/" + to);
        else if (text != null && text.toString().trim().length() > 0) { JSONObject x = new JSONObject().put("text", text.toString().trim()); if (group) Web.post(c, "say", x.put("id", room)); else Web.post(c, "write", x.put("to", to)); Web.get(c, group ? "group/" + room : "chat/" + to); }
        NotificationManagerCompat.from(c).cancel(Alerts.id(tag));
      } catch (Exception e) {
        // it didn't go: say so where it was typed, and a tap opens the conversation
        try { NotificationManagerCompat.from(c).notify(Alerts.id(tag), new NotificationCompat.Builder(c, "people").setSmallIcon(R.drawable.mark).setContentTitle("Not sent").setContentText(text == null ? "Try again in Nod" : text).setContentIntent(Alerts.tap(c, group ? "/#/group/" + room : "/#/chat/" + to, "")).setAutoCancel(true).build()); } catch (SecurityException x) { android.util.Log.w("Nod", x); }
      } finally { r.finish(); }
    }).start();
  }
}
