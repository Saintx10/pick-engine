package app.nod;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.webkit.CookieManager;

import org.json.JSONObject;

import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;

/** The server, asked from outside the page, as whoever is signed in there. */
final class Web {
  private static HttpURLConnection call(String path) throws IOException { HttpURLConnection h = (HttpURLConnection) new URL(Main.HOME + "api/" + path).openConnection(); h.setConnectTimeout(8000); h.setReadTimeout(8000); String k = CookieManager.getInstance().getCookie(Main.HOME); if (k != null) h.setRequestProperty("Cookie", k); return h; }
  private static void check(HttpURLConnection h) throws IOException { int s = h.getResponseCode(); h.disconnect(); if (s >= 400) throw new IOException("the server said " + s); }
  static void get(Context c, String path) throws IOException { check(call(path)); }
  static void post(Context c, String path, JSONObject x) throws IOException { HttpURLConnection h = call(path); h.setDoOutput(true); h.setRequestProperty("Content-Type", "application/json"); h.getOutputStream().write(x.toString().getBytes("UTF-8")); check(h); }
  static Bitmap picture(String at) { if (at == null || !at.startsWith("/")) return null; try { HttpURLConnection h = (HttpURLConnection) new URL(Main.HOME + at.substring(1)).openConnection(); h.setConnectTimeout(4000); h.setReadTimeout(4000); try (InputStream s = h.getInputStream()) { return BitmapFactory.decodeStream(s); } } catch (Exception e) { return null; } }
}
