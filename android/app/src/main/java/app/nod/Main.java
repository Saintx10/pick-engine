package app.nod;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ContentValues;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.MediaStore;
import android.provider.Settings;
import android.util.Base64;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.CookieManager;
import android.webkit.PermissionRequest;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;

import androidx.core.graphics.Insets;
import androidx.core.splashscreen.SplashScreen;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.core.view.WindowInsetsControllerCompat;
import androidx.webkit.JavaScriptReplyProxy;
import androidx.webkit.WebViewCompat;
import androidx.webkit.WebViewFeature;

import org.json.JSONObject;

import java.io.OutputStream;
import java.util.Collections;

/** The app's one window: Nod itself, on the whole screen, and the few things only a phone can do for it (js/phone.js asks for them). */
public class Main extends Activity {
  static final String HOME = "https://" + BuildConfig.HOST + "/";
  static Main front;                                            // the window, while somebody is looking at it
  private static final int PHOTO = 1, MIC = 2, TELL = 3;
  private FrameLayout frame; private WebView web; private boolean ready, up; private String later; private ValueCallback<Uri[]> chooser; private PermissionRequest wants; private Runnable told;

  @Override protected void onCreate(Bundle state) {
    SplashScreen splash = SplashScreen.installSplashScreen(this); super.onCreate(state);
    splash.setKeepOnScreenCondition(() -> !ready); WindowCompat.setDecorFitsSystemWindows(getWindow(), false); if (Build.VERSION.SDK_INT >= 29) getWindow().setNavigationBarContrastEnforced(false);
    frame = new FrameLayout(this); frame.setBackgroundColor(getPreferences(0).getInt("paper", Color.BLACK)); setContentView(frame);
    // the page keeps clear of the clock, the buttons of the phone and the keyboard
    ViewCompat.setOnApplyWindowInsetsListener(frame, (v, all) -> { Insets b = all.getInsets(WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout()), k = all.getInsets(WindowInsetsCompat.Type.ime()); v.setPadding(b.left, b.top, b.right, Math.max(b.bottom, k.bottom)); return WindowInsetsCompat.CONSUMED; });
    Alerts.channels(this); open(); web.loadUrl(where(getIntent())); frame.postDelayed(() -> ready = true, 5000);
  }

  private void open() {
    up = false;
    web = new WebView(this); web.setBackgroundColor(Color.TRANSPARENT); web.setOverScrollMode(View.OVER_SCROLL_NEVER); web.setVerticalScrollBarEnabled(false); frame.addView(web, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    WebSettings s = web.getSettings(); s.setJavaScriptEnabled(true); s.setDomStorageEnabled(true); s.setMediaPlaybackRequiresUserGesture(false); s.setAllowFileAccess(false); s.setAllowContentAccess(false); s.setSupportMultipleWindows(false); s.setTextZoom(Math.min(130, Math.round(getResources().getConfiguration().fontScale * 100))); s.setUserAgentString(s.getUserAgentString().replace("; wv)", ")") + " NodApp/" + BuildConfig.VERSION_CODE);
    CookieManager.getInstance().setAcceptCookie(true); WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG);
    if (WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER)) WebViewCompat.addWebMessageListener(web, "NodApp", Collections.singleton("https://" + BuildConfig.HOST), (view, message, origin, main, reply) -> { if (main) asked(message.getData(), reply); });
    web.setWebViewClient(new WebViewClient() {
      @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest r) { Uri u = r.getUrl(); if (BuildConfig.HOST.equals(u.getHost()) && !String.valueOf(u.getPath()).endsWith(".apk")) return false; outside(u); return true; }
      @Override public void onReceivedError(WebView view, WebResourceRequest r, WebResourceError e) { if (r.isForMainFrame()) { ready = true; up = false; view.loadUrl("file:///android_asset/away.html#" + Uri.encode(r.getUrl().toString())); } }
      // the page's own process can be ended by a phone that needs the room: then it is opened again where it was
      @Override public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail d) { if (view != web) return true; String at = view.getUrl(); frame.removeView(view); view.destroy(); open(); web.loadUrl(at != null && at.startsWith(HOME) ? at : HOME); return true; }
    });
    web.setWebChromeClient(new WebChromeClient() {
      @Override public void onPermissionRequest(PermissionRequest r) { runOnUiThread(() -> { boolean mic = false; for (String x : r.getResources()) mic |= PermissionRequest.RESOURCE_AUDIO_CAPTURE.equals(x); if (!mic || !BuildConfig.HOST.equals(r.getOrigin().getHost())) { r.deny(); return; } if (has(Manifest.permission.RECORD_AUDIO)) r.grant(new String[]{PermissionRequest.RESOURCE_AUDIO_CAPTURE}); else { wants = r; requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, MIC); } }); }
      @Override public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> back, FileChooserParams p) { if (chooser != null) chooser.onReceiveValue(null); chooser = back; try { startActivityForResult(new Intent(Intent.ACTION_GET_CONTENT).addCategory(Intent.CATEGORY_OPENABLE).setType("image/*"), PHOTO); } catch (ActivityNotFoundException e) { chooser = null; return false; } return true; }
    });
    web.setDownloadListener((url, agent, how, type, size) -> { if (url.startsWith("https:")) outside(Uri.parse(url)); });
  }

  private boolean has(String what) { return checkSelfPermission(what) == PackageManager.PERMISSION_GRANTED; }
  private void outside(Uri u) { try { Intent i = new Intent(Intent.ACTION_VIEW, u).addCategory(Intent.CATEGORY_BROWSABLE); if (BuildConfig.HOST.equals(u.getHost())) i.setPackage(browser()); startActivity(i); } catch (ActivityNotFoundException e) { Toast.makeText(this, "Nothing on this phone opens that", Toast.LENGTH_SHORT).show(); } }
  // a browser, for a page of Nod that has to be seen there and not here
  private String browser() { android.content.pm.ResolveInfo r = getPackageManager().resolveActivity(new Intent(Intent.ACTION_VIEW, Uri.parse("https://example.com")).addCategory(Intent.CATEGORY_BROWSABLE), PackageManager.MATCH_DEFAULT_ONLY); String p = r == null ? null : r.activityInfo.packageName; return p == null || p.equals("android") || p.equals(getPackageName()) ? "com.android.chrome" : p; }

  /** A link, an alert that was tapped, or a profile on its way from the browser (nod://arrive/…). */
  private static String where(Intent i) { Uri u = i.getData(); if (u == null) return HOME; if ("nod".equals(u.getScheme())) return HOME + "#/" + (u.getHost() == null ? "" : u.getHost() + String.valueOf(u.getPath())); return BuildConfig.HOST.equals(u.getHost()) ? u.toString() : HOME; }
  @Override protected void onNewIntent(Intent i) { super.onNewIntent(i); if (i.getData() == null) return; String to = where(i); int h = to.indexOf('#'); if (h < 0 || !to.startsWith(HOME + "#")) web.loadUrl(to); else if (up) say("go", to.substring(h)); else later = to.substring(h); }          // a page that is still opening goes there as soon as it can

  /** Something for the page: window.nodPhone(what, data). */
  void say(String what, Object data) { if (web != null) web.evaluateJavascript("window.nodPhone&&nodPhone(" + JSONObject.quote(what) + "," + (data instanceof JSONObject ? data.toString() : JSONObject.quote(String.valueOf(data))) + ")", null); }

  private void asked(String text, JavaScriptReplyProxy reply) {
    try {
      JSONObject x = new JSONObject(text == null ? "{}" : text); int id = x.optInt("id"); String what = x.optString("do");
      switch (what) {
        case "ready": ready = up = true; if (later != null) { say("go", later); later = null; } answer(reply, id, Alerts.state(this)); break;
        case "bars": { int c = Color.parseColor(x.getString("paper")); frame.setBackgroundColor(c); getPreferences(0).edit().putInt("paper", c).apply(); WindowInsetsControllerCompat w = WindowCompat.getInsetsController(getWindow(), frame); w.setAppearanceLightStatusBars(x.optBoolean("light")); w.setAppearanceLightNavigationBars(x.optBoolean("light")); break; }
        case "share": startActivity(Intent.createChooser(new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, x.optString("text")), null)); answer(reply, id, new JSONObject()); break;
        // turning alerts on: the phone is asked first, then Google's service for an address
        case "alerts": { Runnable go = () -> Alerts.register(this, x.optString("key"), (r) -> runOnUiThread(() -> answer(reply, id, r))); if (Build.VERSION.SDK_INT >= 33 && !has(Manifest.permission.POST_NOTIFICATIONS)) { told = go; requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, TELL); } else go.run(); break; }
        case "silence": Alerts.silence(this); answer(reply, id, new JSONObject()); break;
        case "settings": startActivity(new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, getPackageName())); break;
        case "browser": outside(Uri.parse(HOME + x.optString("at"))); break;
        case "clear": Alerts.clear(this, x.optString("tag")); break;
        case "keep": answer(reply, id, keep(x)); break;
        default: answer(reply, id, new JSONObject().put("wrong", "This version of the app can't do that yet"));
      }
    } catch (Exception e) { android.util.Log.w("Nod", e); }
  }
  private static void answer(JavaScriptReplyProxy r, int id, JSONObject x) { try { r.postMessage(x.put("id", id).toString()); } catch (Exception e) { android.util.Log.w("Nod", e); } }
  private JSONObject keep(JSONObject x) throws Exception {
    if (Build.VERSION.SDK_INT < 29) return new JSONObject().put("wrong", "This phone can't keep it from here"); ContentValues v = new ContentValues(); v.put(MediaStore.Images.Media.DISPLAY_NAME, "nod-" + System.currentTimeMillis() + ".jpg"); v.put(MediaStore.Images.Media.MIME_TYPE, x.optString("type", "image/jpeg")); v.put(MediaStore.Images.Media.RELATIVE_PATH, Environment.DIRECTORY_PICTURES + "/Nod");
    Uri u = getContentResolver().insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, v); try (OutputStream o = getContentResolver().openOutputStream(u)) { o.write(Base64.decode(x.getString("data"), Base64.DEFAULT)); } return new JSONObject();
  }

  @Override public void onRequestPermissionsResult(int code, String[] names, int[] got) {
    boolean yes = got.length > 0 && got[0] == PackageManager.PERMISSION_GRANTED;
    if (code == MIC && wants != null) { if (yes) wants.grant(new String[]{PermissionRequest.RESOURCE_AUDIO_CAPTURE}); else wants.deny(); wants = null; }
    if (code == TELL && told != null) { Runnable go = told; told = null; go.run(); }
  }
  @Override protected void onActivityResult(int code, int how, Intent x) { super.onActivityResult(code, how, x); if (code == PHOTO && chooser != null) { chooser.onReceiveValue(how == RESULT_OK && x != null && x.getData() != null ? new Uri[]{x.getData()} : null); chooser = null; } }
  // back: the page says whether it had something to close; if not, Nod steps aside and stays as it is
  @Override public void onBackPressed() { web.evaluateJavascript("window.nodPhone?nodPhone('back'):false", (r) -> { if (!"true".equals(r)) { if (!String.valueOf(web.getUrl()).startsWith(HOME) && web.canGoBack()) web.goBack(); else moveTaskToBack(true); } }); }
  @Override protected void onResume() { super.onResume(); front = this; }
  @Override protected void onPause() { super.onPause(); if (front == this) front = null; CookieManager.getInstance().flush(); }
  @Override protected void onDestroy() { super.onDestroy(); if (web != null) { frame.removeView(web); web.destroy(); web = null; } }
}
