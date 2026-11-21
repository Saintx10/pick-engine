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
            setBackgroundColor(Color.parseColor("#D5DBDC"))
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            settings.cacheMode = WebSettings.LOAD_DEFAULT
            settings.userAgentString = settings.userAgentString + " VigilAndroid/" + BuildConfig.VERSION_NAME
            webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                    val uri = request.url
                    if (uri.host == home.host) return false
                    startActivity(Intent(Intent.ACTION_VIEW, uri))  // other links open in the browser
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
            setColorSchemeColors(Color.parseColor("#1D2528"))
            setProgressBackgroundColorSchemeColor(Color.parseColor("#F2C300"))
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
        if (savedInstanceState != null) web.restoreState(savedInstanceState) else web.loadUrl(home.toString())
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        web.saveState(outState)
    }
}
