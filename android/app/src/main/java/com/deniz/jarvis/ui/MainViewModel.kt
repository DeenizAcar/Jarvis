package com.deniz.jarvis.ui

import android.app.Application
import android.graphics.BitmapFactory
import androidx.compose.runtime.getValue
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import com.deniz.jarvis.BuildConfig
import com.deniz.jarvis.data.ApkInfo
import com.deniz.jarvis.data.PanelDto
import com.deniz.jarvis.data.WakeOnLan
import com.deniz.jarvis.update.Updater
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.deniz.jarvis.JarvisApp
import com.deniz.jarvis.data.ApiException
import com.deniz.jarvis.data.CalendarSync
import com.deniz.jarvis.push.FcmRegistrar
import com.deniz.jarvis.voice.Player
import com.deniz.jarvis.voice.Recorder
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

data class ChatItem(
    val key: Long,
    val fromUser: Boolean,
    val text: String,
    val source: String? = null,
    val failed: Boolean = false,
    /** PC'deki mesaj numarası: cevabı seslendirmek için (/api/tts/{id}). */
    val serverId: Long? = null,
    /** Bu cevabı en son hangi ses okudu: "elevenlabs" | "edge". */
    val voice: String? = null,
    /** Günaydın/sabah özeti: arkada kısık müzikle okunur. */
    val music: Boolean = false,
)

/** Arkasında müzik çalınan cevaplar (PC'deki hud/index.html ile aynı liste). */
val MUSIC_INTENTS = setOf("gunaydin", "ozet_morning", "ozet_startup")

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
    /** Telefonda bir VPN (Tailscale) açık mı; kapalıyken "PC uyuyor" demek yanlış (16 Ara test raporu, hata 18). */
    var vpnUp by mutableStateOf(true)
        private set

    private fun vpnActive(): Boolean = runCatching {
        val cm = getApplication<Application>().getSystemService(android.net.ConnectivityManager::class.java)
        cm.allNetworks.any {
            cm.getNetworkCapabilities(it)?.hasTransport(android.net.NetworkCapabilities.TRANSPORT_VPN) == true
        }
    }.getOrDefault(true)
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
                val was = online
                online = api.health()
                vpnUp = vpnActive()
                if (online == true && was != true) {
                    wakeStatus = null
                    learnWol()
                }
                delay(if (online == true) 15_000 else 5_000)
            }
        }
        checkUpdate()
        if (paired) {
            loadHistory()
            syncPush()
            syncCalendar()
        } else {
            pushStatus = "Bildirimler için önce eşleştir."
        }
    }

    fun loadHistory() {
        viewModelScope.launch {
            runCatching { api.messages() }.onSuccess { list ->
                items.clear()
                list.forEach {
                    items += ChatItem(nextKey++, it.role == "user", it.text, it.source, it.source == "error",
                        serverId = it.id.takeIf { _ -> it.role != "user" })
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
                items += ChatItem(nextKey++, false, r.display, r.source, failed = !r.ok, serverId = r.id, music = r.intent in MUSIC_INTENTS)
            } catch (e: ApiException) {
                showError(e)
            } finally {
                sending = false
            }
        }
        return true
    }

    private fun showError(e: ApiException) {
        items += ChatItem(nextKey++, false, e.message ?: "Hata", "error", failed = true)
        // 401 eşleşmeyi SİLMEZ (16 Ara test raporu, hata 16): tek bir ret ya da Keystore'un bir kez açamaması
        // yüzünden token gidiyordu ve yeniden eşleşmek PC'de terminal istiyordu. Silmek Deniz'in kararı (Ayarlar).
        if (e.status == 401) {
            pairStatus = "PC bu telefonu tanımadı. Sorun sürerse Ayarlar'dan eşleştirmeyi kaldırıp yeniden eşleştir."
        }
    }

    // ── Ses (Aşama 3): bas-konuş ve cevabı sesli çalma ──
    private val recorder = Recorder(app)
    private val player = Player(app)
    var recording by mutableStateOf(false)
        private set
    /** Kayıt sırasındaki anlık ses seviyesi, 0..1. */
    var micLevel by mutableStateOf(0f)
        private set
    /** Şu an seslendirilen balonun anahtarı. */
    var speakingKey by mutableStateOf<Long?>(null)
        private set
    var voiceHint by mutableStateOf<String?>(null)
        private set

    fun startRecording() {
        if (recording || sending || !paired) return
        stopSpeaking()
        voiceHint = null
        if (!recorder.start()) {
            voiceHint = "Mikrofon açılamadı."
            return
        }
        recording = true
        viewModelScope.launch {
            while (recording) {
                micLevel = recorder.level()
                delay(80)
            }
            micLevel = 0f
        }
    }

    /** Buton bırakıldı: kaydı gönder. cancel=true ise at. */
    fun finishRecording(cancel: Boolean = false) {
        if (!recording) return
        recording = false
        val file = recorder.stop()
        if (cancel) return
        if (file == null) {
            voiceHint = "Konuşurken butonu basılı tut."
            return
        }
        val placeholder = ChatItem(nextKey++, fromUser = true, text = "🎤 …")
        items += placeholder
        sending = true
        viewModelScope.launch {
            try {
                val r = api.voice(file)
                replace(placeholder.key) { it.copy(text = r.heard ?: "🎤") }
                lastHeard = r.heard ?: ""
                lastReply = r.speak
                val reply = ChatItem(nextKey++, false, r.display, r.source, failed = !r.ok, serverId = r.id, music = r.intent in MUSIC_INTENTS)
                items += reply
                speak(reply) // sesli soruya sesli cevap
            } catch (e: ApiException) {
                items.removeAll { it.key == placeholder.key }
                if (e.status == 422) voiceHint = e.message else showError(e)
            } finally {
                sending = false
                file.delete()
            }
        }
    }

    /** Bir cevabı seslendirir; aynı balon çalıyorsa durdurur. */
    fun speak(item: ChatItem) {
        val id = item.serverId ?: return
        if (speakingKey == item.key) {
            stopSpeaking()
            return
        }
        stopSpeaking()
        speakingKey = item.key
        viewModelScope.launch {
            try {
                val speech = api.tts(id)
                // Zarf sadece HUD animasyonu için; alınamazsa ses yine çalar.
                val env = runCatching { api.ttsEnvelope(id) }.getOrNull()
                if (speakingKey != item.key) return@launch // bu arada durduruldu
                replace(item.key) { it.copy(voice = speech.engine) }
                if (player.isMuted()) voiceHint = "Telefonun medya sesi kapalı; ses tuşuyla aç."
                if (item.music) {
                    val bytes = musicBytes ?: runCatching { api.music() }.getOrNull()?.also { musicBytes = it }
                    if (bytes != null && speakingKey == item.key) {
                        player.startMusic(bytes)
                        delay(1500) // müzik önce gelsin, konuşma üstüne binsin
                        if (speakingKey != item.key) return@launch
                    }
                }
                player.play(speech.audio) { error ->
                    if (error != null) voiceHint = "Ses çalınamadı: $error"
                    player.fadeOutMusic()
                    if (speakingKey == item.key) speakingKey = null
                }
                playing = speakingKey == item.key
                while (speakingKey == item.key) {
                    val pos = player.positionMs()
                    speechLevel = if (env == null || pos < 0) 0f
                    else env.levels.getOrElse(pos * env.fps / 1000) { 0f }
                    delay(33)
                }
                speechLevel = 0f
                playing = false
            } catch (e: ApiException) {
                if (speakingKey == item.key) speakingKey = null
                voiceHint = "Seslendirilemedi: ${e.message}"
            }
        }
    }

    /** Günaydın müziği (PC'den bir kez indirilir; PC'de dosya yoksa null). */
    private var musicBytes: ByteArray? = null

    fun stopSpeaking() {
        player.stop()
        speakingKey = null
    }

    // ── HUD (sadece görüntü; durum buradan gelir) ──
    private var playing by mutableStateOf(false)
    private var speechLevel by mutableStateOf(0f)
    /** Son sesli/yazılı alışveriş: HUD'un altında görünür. */
    var lastHeard by mutableStateOf("")
        private set
    var lastReply by mutableStateOf("")
        private set

    val hudState: String
        get() = when {
            recording -> "listening"
            sending || (speakingKey != null && !playing) -> "thinking"
            playing -> "speaking"
            else -> "idle"
        }
    val hudLevel: Float
        get() = if (recording) (micLevel * 2.2f).coerceAtMost(1f) else speechLevel

    private fun replace(key: Long, change: (ChatItem) -> ChatItem) {
        val i = items.indexOfFirst { it.key == key }
        if (i >= 0) items[i] = change(items[i])
    }

    override fun onCleared() {
        recorder.stop()
        player.stop()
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
                syncCalendar(force = true)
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

    // ── PC'yi uyandır (Aşama 5, Wake-on-LAN) ──
    var canWake by mutableStateOf(settings.wolMac != null)
        private set
    var wakeStatus by mutableStateOf<String?>(null)
        private set
    val watchNames: String
        get() = settings.watchNames.joinToString(", ")

    /** PC açıkken ağ kartı adresini öğren: PC uyuyunca lazım olacak. */
    private suspend fun learnWol() {
        if (!paired) return
        val status = runCatching { api.status() }.getOrNull() ?: return
        status.watch?.let { settings.watchNames = it.toSet() }
        val wol = status.wol ?: return
        settings.wolMac = wol.mac
        settings.wolBroadcast = wol.broadcast
        canWake = true
    }

    fun wakePc() {
        val mac = settings.wolMac ?: return
        viewModelScope.launch {
            wakeStatus = "Uyandırma paketi gönderiliyor…"
            val error = WakeOnLan.send(getApplication(), mac, settings.wolBroadcast ?: "255.255.255.255")
            wakeStatus = error ?: "Paket gönderildi. PC 10–30 saniyede açılır."
        }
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

    /** "N dk sonra paylaşılacak" bildirimindeki İptal (V5). */
    fun cancelPublish(id: String?) {
        val ctx = getApplication<Application>()
        viewModelScope.launch {
            val msg = runCatching { api.publishCancel(id).message }
                .getOrElse { "Paylaşım iptal edilemedi: ${it.message}. \"Paylaşımı iptal et\" demeyi dene." }
            android.widget.Toast.makeText(ctx, msg, android.widget.Toast.LENGTH_LONG).show()
        }
    }

    /** Bilgisayar ajanının riskli adım onayı (bildirimdeki Evet/Hayır). */
    fun agentConfirm(id: String?, answer: Boolean) {
        val ctx = getApplication<Application>()
        viewModelScope.launch {
            val msg = runCatching { api.agentConfirm(id, answer).message }
                .getOrElse { "Cevap PC'ye ulaşmadı: ${it.message}. \"Evet\" ya da \"hayır\" demeyi dene." }
            android.widget.Toast.makeText(ctx, msg, android.widget.Toast.LENGTH_LONG).show()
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

    // ── Takvim + sabah özeti (Aşama 4) ──
    /** Panel'de gösterilen son takvim senkron durumu. */
    var calendarStatus by mutableStateOf<String?>(null)
        private set

    fun syncCalendar(force: Boolean = false) {
        if (!paired) return
        val ctx = getApplication<Application>()
        if (!CalendarSync.hasPermission(ctx)) {
            calendarStatus = "Takvim izni verilmedi: Ayarlar → Uygulamalar → Jarvis → İzinler → Takvim."
            return
        }
        viewModelScope.launch {
            calendarStatus = try {
                val n = CalendarSync.sync(ctx, settings, api, force) ?: return@launch
                if (force) loadPanel()
                "Takvim gönderildi: $n etkinlik."
            } catch (e: ApiException) {
                "Takvim gönderilemedi: ${e.message}"
            }
        }
    }

    /** Bildirimden açılan mesajı (sabah özeti) HUD'da gösterip sesli okur. */
    fun playMessage(id: Long) {
        if (!paired) return
        requestedTab = 3 // HUD
        viewModelScope.launch {
            try {
                val m = api.message(id)
                val item = items.firstOrNull { it.serverId == id }
                    ?: ChatItem(nextKey++, false, m.display, m.source, serverId = m.id, music = m.intent in MUSIC_INTENTS).also { items += it }
                lastHeard = ""
                lastReply = m.speak
                speak(item)
            } catch (e: ApiException) {
                voiceHint = "Özet açılamadı: ${e.message}"
            }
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
