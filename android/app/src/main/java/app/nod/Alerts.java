package app.nod;

import android.app.ActivityOptions;
import android.app.BroadcastOptions;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.BitmapShader;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Shader;
import android.net.Uri;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.util.Base64;

import androidx.core.app.NotificationCompat;
import androidx.core.app.NotificationManagerCompat;
import androidx.core.app.Person;
import androidx.core.app.RemoteInput;
import androidx.core.graphics.drawable.IconCompat;

import org.json.JSONObject;

import java.net.HttpURLConnection;
import java.net.URL;
import java.util.Calendar;
import java.util.UUID;

/** Alerts that are Nod's own: they come from Google's service on the phone straight to this app, and wake it when it is closed. What is in them only this phone can read (Box). */
public class Alerts extends BroadcastReceiver {
  interface Then { void say(JSONObject x); }
  private static final String UP = "org.unifiedpush.android."; private static Then waiting; private static int tries;
  static SharedPreferences keep(Context c) { return c.getSharedPreferences("alerts", 0); }

  static void channels(Context c) {
    if (Build.VERSION.SDK_INT < 26) return; NotificationManager m = c.getSystemService(NotificationManager.class);
    for (String[] x : new String[][]{{"people", "Messages and people", "4"}, {"slips", "My slips", "4"}, {"picks", "Today's picks", "3"}, {"nod", "From Nod", "3"}, {"night", "At night, without a sound", "2"}}) m.createNotificationChannel(new NotificationChannel(x[0], x[1], Integer.parseInt(x[2])));
  }
  static boolean allowed(Context c) { return NotificationManagerCompat.from(c).areNotificationsEnabled(); }
  /** What the page needs to know: may this phone be told things, and at which address. */
  static JSONObject state(Context c) { JSONObject x = new JSONObject(); try { String at = keep(c).getString("at", null); x.put("allowed", allowed(c)).put("version", BuildConfig.VERSION_CODE); if (at != null) x.put("sub", new JSONObject().put("endpoint", at).put("keys", new JSONObject().put("p256dh", Box.key(c)).put("auth", Box.auth(c)))); } catch (Exception e) { android.util.Log.w("Nod", e); } return x; }

  static void register(Context c, String key, Then then) {
    if (!allowed(c)) { then.say(state(c)); return; } String t = keep(c).getString("token", null); if (t == null) { t = UUID.randomUUID().toString(); keep(c).edit().putString("token", t).apply(); } waiting = then;
    keep(c).edit().putString("key", key).apply(); tries = 0; ask(c);
    new Handler(Looper.getMainLooper()).postDelayed(() -> done(c, "Google's alerts didn't answer. Try again on a better connection."), 25000);
  }
  private static void ask(Context c) {
    Intent i = new Intent(UP + "distributor.REGISTER").setPackage(c.getPackageName()).putExtra("token", keep(c).getString("token", "")).putExtra("vapid", keep(c).getString("key", "")).putExtra("pi", PendingIntent.getBroadcast(c, 0, new Intent(), PendingIntent.FLAG_IMMUTABLE));
    // from Android 14 the receiver is told who sends this: us
    if (Build.VERSION.SDK_INT >= 34) c.sendBroadcast(i, null, BroadcastOptions.makeBasic().setShareIdentityEnabled(true).toBundle()); else c.sendBroadcast(i);
  }
  private static synchronized void done(Context c, String wrong) { Then t = waiting; waiting = null; if (t == null) return; JSONObject x = state(c); try { if (wrong != null) x.put("wrong", wrong); } catch (Exception e) { android.util.Log.w("Nod", e); } t.say(x); }
  static void silence(Context c) { String t = keep(c).getString("token", null); if (t != null) { Intent i = new Intent(UP + "distributor.UNREGISTER").setPackage(c.getPackageName()).putExtra("token", t); c.sendBroadcast(i); } keep(c).edit().remove("at").remove("token").apply(); }

  @Override public void onReceive(Context c, Intent i) {
    String what = String.valueOf(i.getAction()), t = keep(c).getString("token", null); if (t == null || !t.equals(i.getStringExtra("token"))) return;
    if (what.endsWith("NEW_ENDPOINT")) { String at = i.getStringExtra("endpoint"); if (at == null) return; String was = keep(c).getString("at", null); keep(c).edit().putString("at", at).apply(); done(c, null); if (was != null && !was.equals(at)) moved(c, was); }
    else if (what.endsWith("REGISTRATION_FAILED") && waiting != null && tries++ < 4) new Handler(Looper.getMainLooper()).postDelayed(() -> ask(c.getApplicationContext()), 2500);               // Google's service may still be waking up
    else if (what.endsWith("REGISTRATION_FAILED")) done(c, "Alerts need Google Play services, and this phone didn't give Nod an address. Update Google Play services, then try again.");
    else if (what.endsWith("UNREGISTERED")) keep(c).edit().remove("at").apply();
    else if (what.endsWith("MESSAGE")) { byte[] b = i.getByteArrayExtra("bytesMessage"); if (b == null) return; PendingResult r = goAsync(); new Thread(() -> { try { show(c, new JSONObject(new String(Box.open(c, b), "UTF-8"))); } catch (Exception e) { android.util.Log.w("Nod", e); } finally { r.finish(); } }).start(); }
  }
  // Google gave this phone another address: the server hears of it at once
  private void moved(Context c, String was) { PendingResult r = goAsync(); new Thread(() -> { try { Web.post(c, "alerts", new JSONObject().put("sub", state(c).getJSONObject("sub")).put("old", was)); } catch (Exception e) { android.util.Log.w("Nod", e); } finally { r.finish(); } }).start(); }

  static int id(String tag) { return tag.hashCode(); }
  static void clear(Context c, String tag) { NotificationManagerCompat.from(c).cancel(id(tag)); }
  static PendingIntent tap(Context c, String url, String i) { return PendingIntent.getActivity(c, url.hashCode(), new Intent(Intent.ACTION_VIEW, Uri.parse(new StringBuilder(Main.HOME).append(url.replaceFirst("^/", "")).toString()), c, Main.class).putExtra("i", i).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE); }

  static void show(Context c, JSONObject x) throws Exception {
    Main m = Main.front; if (m != null) { m.runOnUiThread(() -> m.say("alert", x)); return; }                       // Nod is open in front of you: it says so itself
    if (!allowed(c)) return; channels(c); String title = x.optString("title", "Nod"), body = x.optString("body"), url = x.optString("url", "/"), tag = x.optString("tag", "nod"), from = x.optString("from"), room = x.optString("room"); int h = Calendar.getInstance().get(Calendar.HOUR_OF_DAY); boolean chat = tag.startsWith("chat-") || tag.startsWith("group-");
    String channel = h < 7 ? "night" : chat || !from.isEmpty() || url.contains("/u/") ? "people" : tag.startsWith("slip") || url.contains("history") || url.contains("climb") ? "slips" : tag.matches(".*(six|fifty|daily|picks|board).*") ? "picks" : "nod"; Bitmap face = Web.picture(x.optString("icon"));
    NotificationCompat.Builder n = new NotificationCompat.Builder(c, channel).setSmallIcon(R.drawable.mark).setContentTitle(title).setContentText(body).setStyle(new NotificationCompat.BigTextStyle().bigText(body)).setContentIntent(tap(c, url, x.optString("i"))).setAutoCancel(true).setPriority(NotificationCompat.PRIORITY_HIGH).setColor(0xff000000); if (face != null) n.setLargeIcon(round(face));
    if (chat && !from.isEmpty()) {
      // a conversation: what was said before stays above it, and it can be answered from here
      NotificationCompat.MessagingStyle s = null; for (android.service.notification.StatusBarNotification o : c.getSystemService(NotificationManager.class).getActiveNotifications()) if (o.getId() == id(tag)) s = NotificationCompat.MessagingStyle.extractMessagingStyleFromNotification(o.getNotification());
      if (s == null) s = new NotificationCompat.MessagingStyle(new Person.Builder().setName("You").build()); Person.Builder p = new Person.Builder().setName(from).setKey(from); if (face != null) p.setIcon(IconCompat.createWithBitmap(round(face)));
      String said = !room.isEmpty() && body.startsWith(from + ": ") ? body.substring(from.length() + 2) : body; s.addMessage(said, System.currentTimeMillis(), p.build()); if (!room.isEmpty()) s.setConversationTitle(title).setGroupConversation(true); n.setStyle(s).setCategory(NotificationCompat.CATEGORY_MESSAGE);
      Intent a = new Intent(c, Answer.class).putExtra("tag", tag).putExtra("to", from).putExtra("room", room); int flags = PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0);
      n.addAction(new NotificationCompat.Action.Builder(0, "Answer", PendingIntent.getBroadcast(c, id(tag), a, flags)).addRemoteInput(new RemoteInput.Builder("text").setLabel("Message").build()).setAllowGeneratedReplies(true).setSemanticAction(NotificationCompat.Action.SEMANTIC_ACTION_REPLY).build());
      n.addAction(new NotificationCompat.Action.Builder(0, "Read", PendingIntent.getBroadcast(c, id(tag) + 1, new Intent(a).putExtra("read", true), PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE)).setSemanticAction(NotificationCompat.Action.SEMANTIC_ACTION_MARK_AS_READ).build());
    }
    try { NotificationManagerCompat.from(c).notify(id(tag), n.build()); } catch (SecurityException e) { android.util.Log.w("Nod", e); }
  }
  static Bitmap round(Bitmap b) { int s = Math.min(b.getWidth(), b.getHeight()); Bitmap o = Bitmap.createBitmap(s, s, Bitmap.Config.ARGB_8888); Paint p = new Paint(Paint.ANTI_ALIAS_FLAG); p.setShader(new BitmapShader(b, Shader.TileMode.CLAMP, Shader.TileMode.CLAMP)); new Canvas(o).drawCircle(s / 2f, s / 2f, s / 2f, p); return o; }
}
