package dev.vigil.app

import android.annotation.SuppressLint
import android.graphics.Color
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import android.widget.TextView
import androidx.activity.OnBackPressedCallback
import androidx.appcompat.app.AppCompatActivity
import org.json.JSONObject

/**
 * Stories open here, never in a browser. The page loads on this phone, a
 * reader script lifts out the article, and it is shown in Vigil's own
 * typeface. If a page can't be cleaned up, the page itself is shown, still
 * inside Vigil.
 */
class ReaderActivity : AppCompatActivity() {
    private lateinit var web: WebView
    private lateinit var cover: TextView
    private var done = false
    private val main = Handler(Looper.getMainLooper())

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val url = intent.getStringExtra("url") ?: return finish()
        val source = intent.getStringExtra("source") ?: ""
        val readability = assets.open("readability.js").bufferedReader().use { it.readText() }
        web = WebView(this).apply {
            setBackgroundColor(Color.parseColor("#ECEEEB"))
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest) = false
                override fun onPageFinished(view: WebView, u: String) {
                    if (done || u.startsWith("data:") || u == "about:blank") return
                    view.evaluateJavascript(readability + """
                        ;(function(){try{var a=new Readability(document.cloneNode(true)).parse();
                        if(!a||!a.content||a.textContent.length<500)return null;
                        var im=document.querySelector('meta[property="og:image"]');
                        return JSON.stringify({t:a.title,b:a.byline||'',c:a.content,i:im?im.content:''});}catch(e){return null}})()
                    """.trimIndent()) { res -> show(res, source, u) }
                }
            }
        }
        cover = TextView(this).apply {
            text = "VIGIL\nopening the story…"
            setTextColor(Color.parseColor("#8B9497")); textSize = 14f
            typeface = android.graphics.Typeface.MONOSPACE
            gravity = Gravity.CENTER
            setBackgroundColor(Color.parseColor("#101314"))
        }
        val root = FrameLayout(this)
        root.addView(web, ViewGroup.LayoutParams(-1, -1))
        root.addView(cover, ViewGroup.LayoutParams(-1, -1))
        setContentView(root)
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() { if (!done && web.canGoBack()) web.goBack() else finish() }
        })
        web.loadUrl(url)
        main.postDelayed({ if (!done) cover.visibility = View.GONE }, 9000)  // show the page itself if it never settles
    }

    private fun show(res: String?, source: String, url: String) {
        if (done) return
        if (res == null || res == "null") return
        val o = try { JSONObject(JSONObject("{\"v\":$res}").getString("v")) } catch (e: Exception) { return }
        done = true
        val img = o.optString("i").takeIf { it.startsWith("http") }?.let { "<img src=\"$it\">" } ?: ""
        val html = """<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
            <link href="https://fonts.googleapis.com/css2?family=Newsreader:opsz,wght@6..72,400;6..72,600&family=Chakra+Petch:wght@600&display=swap" rel="stylesheet">
            <style>body{margin:0;background:#ECEEEB;color:#141618;font:19px/1.62 Newsreader,Georgia,serif}
            header{background:#101314;color:#E9EAE4;padding:16px 20px;font:600 13px 'Chakra Petch',sans-serif;letter-spacing:.04em}
            header b{color:#F2C230}
            article{max-width:640px;margin:0 auto;padding:20px 20px 70px}
            h1{font:600 30px/1.16 Newsreader,serif;margin:0 0 8px} .by{font:600 13px 'Chakra Petch',sans-serif;color:#4E5559;margin-bottom:16px}
            img,figure,video,iframe{max-width:100%;height:auto} figure{margin:18px 0} figcaption{font-size:14px;color:#4E5559}
            a{color:#141618} blockquote{border-left:3px solid #F2C230;margin:16px 0;padding-left:14px;color:#4E5559}</style></head>
            <body><header><b>VIGIL</b> READER / ${esc(source)}</header><article>$img<h1>${esc(o.optString("t"))}</h1>
            <div class="by">${esc(o.optString("b"))}</div>${o.optString("c")}</article></body></html>"""
        web.loadDataWithBaseURL(url, html, "text/html", "utf-8", null)
        cover.visibility = View.GONE
    }

    private fun esc(s: String) = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
}
