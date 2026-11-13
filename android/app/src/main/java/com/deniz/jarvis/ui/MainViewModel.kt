package com.deniz.jarvis.ui

import android.app.Application
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.deniz.jarvis.JarvisApp
import com.deniz.jarvis.data.ApiException
import com.deniz.jarvis.push.FcmRegistrar
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

data class ChatItem(
    val key: Long,
    val fromUser: Boolean,
    val text: String,
    val source: String? = null,
    val failed: Boolean = false,
)

class MainViewModel(app: Application) : AndroidViewModel(app) {
    private val jarvis = app as JarvisApp
    private val api = jarvis.api
    private val settings = jarvis.settings
    private var nextKey = 0L

    val items = mutableStateListOf<ChatItem>()
    var sending by mutableStateOf(false)
        private set
    var online by mutableStateOf<Boolean?>(null)
        private set
    var paired by mutableStateOf(settings.token != null)
        private set
    var pairStatus by mutableStateOf<String?>(null)
        private set
    var pushStatus by mutableStateOf("…")
        private set
    var serverUrl by mutableStateOf(settings.serverUrl)
        private set

    init {
        viewModelScope.launch {
            while (isActive) {
                online = api.health()
                delay(if (online == true) 15_000 else 5_000)
            }
        }
        if (paired) {
            loadHistory()
            syncPush()
        } else {
            pushStatus = "Bildirimler için önce eşleştir."
        }
    }

    fun loadHistory() {
        viewModelScope.launch {
            runCatching { api.messages() }.onSuccess { list ->
                items.clear()
                list.forEach {
                    items += ChatItem(nextKey++, it.role == "user", it.text, it.source, it.source == "error")
                }
            }
        }
    }

    /** Gönderildiyse true (giriş kutusu ancak o zaman temizlenir). */
    fun send(text: String): Boolean {
        val t = text.trim()
        if (t.isEmpty() || sending || !paired) return false
        items += ChatItem(nextKey++, fromUser = true, text = t)
        sending = true
        viewModelScope.launch {
            try {
                val r = api.chat(t)
                items += ChatItem(nextKey++, false, r.display, r.source, failed = !r.ok)
            } catch (e: ApiException) {
                items += ChatItem(nextKey++, false, e.message ?: "Hata", "error", failed = true)
                if (e.status == 401) {
                    unpair()
                    pairStatus = "PC bu telefonu tanımadı, tekrar eşleştir."
                }
            } finally {
                sending = false
            }
        }
        return true
    }

    fun pair(code: String) {
        viewModelScope.launch {
            pairStatus = "Eşleştiriliyor…"
            try {
                settings.token = api.pair(code)
                paired = true
                pairStatus = "Eşleştirildi."
                loadHistory()
                syncPush(force = true)
            } catch (e: ApiException) {
                pairStatus = e.message
            }
        }
    }

    fun unpair() {
        settings.token = null
        settings.sentFcmToken = null
        paired = false
        items.clear()
        pairStatus = null
        pushStatus = "Bildirimler için önce eşleştir."
    }

    fun updateServerUrl(url: String) {
        settings.serverUrl = url
        serverUrl = settings.serverUrl
        online = null
    }

    fun syncPush(force: Boolean = false) {
        viewModelScope.launch {
            pushStatus = try {
                FcmRegistrar.sync(settings, api, force)
            } catch (e: ApiException) {
                "Bildirim kaydı başarısız: ${e.message}"
            }
        }
    }
}
