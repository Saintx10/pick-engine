package dev.vigil.app

import android.annotation.SuppressLint
import android.content.Intent
import android.graphics.Color
import android.net.Uri
import android.os.Bundle
import android.view.ViewGroup
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.OnBackPressedCallback
import androidx.appcompat.app.AppCompatActivity
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout

/**
 * Vigil: a thin shell around the live web app. Everything the Machine
 * publishes shows up here without reinstalling. Your name is stored by the
 * web app on this phone only.
 */
class MainActivity : AppCompatActivity() {
    private lateinit var web: WebView
    private lateinit var refresh: SwipeRefreshLayout
    private val home: Uri = Uri.parse(BuildConfig.SITE_URL)

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        web = WebView(this).apply {
            setBackgroundColor(Color.parseColor("#101314"))
            addJavascriptInterface(Bridge(this@MainActivity), "VigilApp")
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            settings.cacheMode = WebSettings.LOAD_DEFAULT
            settings.userAgentString = settings.userAgentString + " VigilAndroid/" + BuildConfig.VERSION_NAME
            webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                    val uri = request.url
                    if (uri.host == home.host) return false
                    // nothing leaves Vigil: outside links open in the in-app reader
                    startActivity(Intent(this@MainActivity, ReaderActivity::class.java).putExtra("url", uri.toString()))
                    return true
                }
                override fun onPageFinished(view: WebView, url: String) {
                    refresh.isRefreshing = false
                }
                override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
                    if (request.isForMainFrame) view.loadUrl("file:///android_asset/offline.html")
                }
            }
        }
        refresh = SwipeRefreshLayout(this).apply {
            setColorSchemeColors(Color.parseColor("#101314"))
            setProgressBackgroundColorSchemeColor(Color.parseColor("#F2C230"))
            addView(web, ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
            setOnRefreshListener {
                if (web.url?.startsWith("file:") == true) web.loadUrl(home.toString()) else web.reload()
            }
            // only pull-to-refresh when the page is scrolled to the top
            setOnChildScrollUpCallback { _, _ -> web.scrollY > 0 }
        }
        setContentView(refresh)
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (web.canGoBack()) web.goBack() else finish()
            }
        })
        Notify.channels(this)
        if (android.os.Build.VERSION.SDK_INT >= 33) requestPermissions(arrayOf(android.Manifest.permission.POST_NOTIFICATIONS), 7)
        Watch.start(this)
        if (savedInstanceState != null) web.restoreState(savedInstanceState) else web.loadUrl(withTab(intent))
    }

    private fun withTab(i: Intent?): String {
        val tab = i?.getStringExtra("tab") ?: return home.toString()
        return home.buildUpon().fragment(tab).build().toString()
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        intent.getStringExtra("tab")?.let { web.evaluateJavascript("window.show && show('$it')", null) }
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        web.saveState(outState)
    }
}
