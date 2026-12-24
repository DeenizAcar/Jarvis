package com.deniz.jarvis.ui

import android.annotation.SuppressLint
import android.graphics.Color
import android.webkit.RenderProcessGoneDetail
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.AndroidView
import org.json.JSONArray
import org.json.JSONObject

/**
 * HUD ekranı: repo kökündeki hud/index.html (APK'ya gömülü, PC kapalıyken de açılır).
 * Sayfa sadece çizer; durum, ses seviyesi ve altyazı buradan verilir. Ekranın tamamı bas-konuş alanıdır.
 */
@SuppressLint("SetJavaScriptEnabled")
@Composable
fun HudScreen(vm: MainViewModel) {
    var web by remember { mutableStateOf<WebView?>(null) }
    var ready by remember { mutableStateOf(false) }
    var generation by remember { mutableStateOf(0) } // WebView süreci ölürse yeniden kurulur

    Box(Modifier.fillMaxSize()) {
        key(generation) { AndroidView(
            modifier = Modifier.fillMaxSize(),
            factory = { context ->
                WebView(context).apply {
                    setBackgroundColor(Color.rgb(11, 19, 31))
                    settings.javaScriptEnabled = true // sadece gömülü, yerel sayfa; ağa çıkmaz
                    settings.domStorageEnabled = true // sayfa localStorage okuyor; kapalıyken betik yarıda kesilip küre hiç çizilmiyordu
                    settings.allowFileAccess = false
                    settings.allowContentAccess = false
                    webViewClient = object : WebViewClient() {
                        override fun onPageFinished(view: WebView?, url: String?) { ready = true }

                        // Android bellek için WebView sürecini öldürünce uygulama da çökmesin
                        override fun onRenderProcessGone(view: WebView?, detail: RenderProcessGoneDetail?): Boolean {
                            ready = false
                            if (web === view) web = null
                            view?.destroy()
                            generation++
                            return true
                        }
                    }
                    loadUrl("file:///android_asset/index.html")
                    web = this
                }
            },
        ) }
        // WebView dokunuşları yutmasın: üstte saydam bas-konuş katmanı.
        Box(Modifier.fillMaxSize().pushToTalk(vm, enabled = vm.paired && !vm.sending))
    }
    DisposableEffect(Unit) { onDispose { web?.destroy(); web = null } }

    if (ready) {
        LaunchedEffect(web) {
            snapshotFlow { vm.tema }.collect { t ->
                val d = JSONObject().put("mod", if (t.ultron) "ultron" else "jarvis").put("renkler", JSONArray(t.renkler)).put("gorunum", t.gorunum).put("is", t.calisiyor)
                web?.evaluateJavascript("hud.setTheme && hud.setTheme($d)", null)
            }
        }
        LaunchedEffect(web) {
            snapshotFlow { vm.hudState }.collect { web?.evaluateJavascript("hud.setState('$it')", null) }
        }
        LaunchedEffect(web) {
            snapshotFlow { vm.hudLevel }.collect { web?.evaluateJavascript("hud.setLevel($it)", null) }
        }
        LaunchedEffect(web) {
            snapshotFlow { Triple(vm.lastHeard, vm.lastReply, vm.voiceHint) }.collect { (heard, reply, hint) ->
                val shown = hint ?: reply
                web?.evaluateJavascript("hud.setCaption(${JSONObject.quote(heard)}, ${JSONObject.quote(shown)})", null)
            }
        }
    }
}
