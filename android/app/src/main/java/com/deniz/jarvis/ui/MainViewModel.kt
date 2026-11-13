package com.deniz.jarvis.ui

import android.app.Application
import android.graphics.BitmapFactory
import androidx.compose.runtime.getValue
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import com.deniz.jarvis.BuildConfig
import com.deniz.jarvis.data.ApkInfo
import com.deniz.jarvis.data.PanelDto
import com.deniz.jarvis.update.Updater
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
        checkUpdate()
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

    // ── Panel ve OBS güvenlik kodu (Aşama 2) ──
    var panel by mutableStateOf<PanelDto?>(null)
        private set
    var panelLoading by mutableStateOf(false)
        private set
    var panelError by mutableStateOf<String?>(null)
        private set
    var obsDialogOpen by mutableStateOf(false)
        private set
    var obsCaptcha by mutableStateOf<ImageBitmap?>(null)
        private set
    var obsStatus by mutableStateOf<String?>(null)
        private set
    var obsBusy by mutableStateOf(false)
        private set
    /** Bildirime dokununca açılacak sekme (JarvisRoot okuyup sıfırlar). */
    var requestedTab by mutableStateOf<Int?>(null)

    fun loadPanel(refresh: Boolean = false) {
        if (!paired || panelLoading) return
        viewModelScope.launch {
            panelLoading = true
            panelError = null
            try {
                val p = if (refresh) api.schoolRefresh() else api.panel()
                panel = p
                panelError = p.errors.firstOrNull()
            } catch (e: ApiException) {
                panelError = e.message
            } finally {
                panelLoading = false
            }
        }
    }

    fun requestObsLogin() {
        requestedTab = 1
        openObsLogin()
    }

    fun openObsLogin() {
        obsDialogOpen = true
        obsStatus = null
        newCaptcha()
    }

    fun closeObsLogin() {
        obsDialogOpen = false
        obsCaptcha = null
    }

    fun newCaptcha() {
        viewModelScope.launch {
            obsBusy = true
            obsCaptcha = null
            try {
                val bytes = api.obsCaptcha()
                obsCaptcha = BitmapFactory.decodeByteArray(bytes, 0, bytes.size)?.asImageBitmap()
                if (obsCaptcha == null) obsStatus = "Güvenlik kodu resmi açılamadı."
            } catch (e: ApiException) {
                obsStatus = e.message
            } finally {
                obsBusy = false
            }
        }
    }

    fun submitObs(code: String) {
        viewModelScope.launch {
            obsBusy = true
            obsStatus = "Giriş yapılıyor…"
            try {
                api.obsLogin(code.trim())
                closeObsLogin()
                obsStatus = null
                delay(4_000) // PC giriş sonrası OBS'yi kontrol ediyor
                loadPanel()
            } catch (e: ApiException) {
                obsStatus = e.message
                obsBusy = false
                newCaptcha() // kullanılan kod geçersiz oldu, yenisini getir
                return@launch
            }
            obsBusy = false
        }
    }

    // ── Kendi kendini güncelleme ──
    var update by mutableStateOf<ApkInfo?>(null)
        private set
    var updateProgress by mutableStateOf<Float?>(null)
        private set
    var updateStatus by mutableStateOf<String?>(null)
        private set
    /** Bilinmeyen uygulama izni gerekiyorsa Activity ayar ekranını açar. */
    var needsInstallPermission by mutableStateOf(false)

    fun checkUpdate(announce: Boolean = false) {
        viewModelScope.launch {
            runCatching { api.latestApk() }
                .onSuccess {
                    update = it.takeIf { it.versionCode > BuildConfig.VERSION_CODE }
                    if (announce) updateStatus = if (update == null) "Jarvis güncel (${BuildConfig.VERSION_NAME})." else null
                }
                .onFailure { if (announce) updateStatus = it.message }
        }
    }

    fun startUpdate() {
        val info = update ?: run { checkUpdate(announce = true); return }
        if (updateProgress != null) return
        val ctx = getApplication<Application>()
        if (!Updater.canInstall(ctx)) {
            needsInstallPermission = true
            updateStatus = "Jarvis'e \"bilinmeyen uygulamaları yükle\" izni ver, sonra tekrar Güncelle'ye bas."
            return
        }
        viewModelScope.launch {
            updateStatus = "Sürüm ${info.versionName} indiriliyor…"
            updateProgress = 0f
            try {
                val file = java.io.File(ctx.cacheDir, "jarvis-update.apk")
                api.downloadApk(file) { p -> updateProgress = p }
                updateStatus = "Kuruluyor…"
                Updater.install(ctx, file)
            } catch (e: Exception) {
                updateStatus = "Güncelleme başarısız: ${e.message}"
            } finally {
                updateProgress = null
            }
        }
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
