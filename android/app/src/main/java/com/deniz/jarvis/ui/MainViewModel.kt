package com.deniz.jarvis.ui

import android.app.Application
import android.graphics.BitmapFactory
import androidx.compose.runtime.getValue
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.toArgb
import com.deniz.jarvis.BuildConfig
import com.deniz.jarvis.Notifications
import com.deniz.jarvis.data.ApkInfo
import com.deniz.jarvis.data.Envelope
import com.deniz.jarvis.data.PanelDto
import com.deniz.jarvis.data.StatusDto
import com.deniz.jarvis.data.Tema
import com.deniz.jarvis.data.WakeOnLan
import com.deniz.jarvis.data.checkServerUrl
import com.deniz.jarvis.update.Updater
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.deniz.jarvis.JarvisApp
import com.deniz.jarvis.data.ApiException
import com.deniz.jarvis.data.CalendarSync
import com.deniz.jarvis.phone.Foto
import com.deniz.jarvis.phone.Komut
import com.deniz.jarvis.phone.Komutlar
import com.deniz.jarvis.phone.Mesaj
import com.deniz.jarvis.phone.Telefon
import com.deniz.jarvis.pilot.PilotService
import com.deniz.jarvis.push.FcmRegistrar
import com.deniz.jarvis.voice.Player
import com.deniz.jarvis.voice.Recorder
import com.deniz.jarvis.voice.YerelSes
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeoutOrNull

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
    /** Telefonun kendi yaptığı iş: PC'nin geçmişinde yok. */
    val local: Boolean = false,
    val photo: ImageBitmap? = null,
)

/** Arkasında müzik çalınan cevaplar (PC'deki hud/index.html ile aynı liste). */
val MUSIC_INTENTS = setOf("gunaydin", "ozet_morning", "ozet_startup")

private const val MAX_RECORD_MS = 60_000L
/** STT + yerel komut genelde bundan kısa sürer; geçtiyse soru Claude'a gitmiştir. */
private const val FILLER_AFTER_MS = 1_800L

class MainViewModel(app: Application) : AndroidViewModel(app) {
    private val jarvis = app as JarvisApp
    private val api = jarvis.api
    private val settings = jarvis.settings
    private var nextKey = 0L
    private val recorder = Recorder(app)
    private val player = Player(app)
    private val telefon = Telefon(app)
    private val yerelSes = YerelSes(app)
    val gemma = jarvis.gemma

    // ── Ders kaydı (ders/DersKaydi.kt) ──
    val dersSuren = com.deniz.jarvis.ders.DersKaydi.suren
    val dersBekleyen = com.deniz.jarvis.ders.DersKutusu.bekleyen
    val dersDurum = com.deniz.jarvis.ders.DersKutusu.durum
    fun dersBasla() { viewModelScope.launch { telefon.yap(Komut.DersKaydet(""))?.let { com.deniz.jarvis.ders.DersKutusu.bildir(it) } } }
    fun dersBitir() = com.deniz.jarvis.ders.DersKaydi.bitir(getApplication())
    fun dersYolla() = com.deniz.jarvis.ders.DersKutusu.yolla(jarvis)

    // ── İnternetsiz yapay zekâ: yalnız PC'ye ulaşılamıyorken ──
    fun gemmaSil() { viewModelScope.launch { gemma.sil() } }

    /** true: telefondaki model cevapladı. */
    private suspend fun gemmaCevapla(soru: String, sesli: Boolean): Boolean {
        if (!gemma.hazir) return false
        val gecmis = items.filter { !it.failed && it.photo == null }.map { it.fromUser to it.text.take(600) }
            .let { if (it.lastOrNull() == (true to soru.take(600))) it.dropLast(1) else it }.takeLast(6).dropWhile { !it.first }
        val item = ChatItem(nextKey++, false, "…", "gemma", local = true)
        items += item
        val cevap = gemma.sor(soru, gecmis, tema.ultron) { m -> viewModelScope.launch { replace(item.key) { it.copy(text = m) } } }
        val metin = cevap ?: "Telefondaki model şu an çalışamadı. Öbür uygulamaları kapatıp yeniden dene."
        delay(30) // son parça sıradaysa önce o yazılsın
        replace(item.key) { it.copy(text = metin, failed = cevap == null) }
        lastReply = metin
        if (sesli) yerelSoyle(item.copy(text = metin))
        return true
    }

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

    /** Ekranda mıyız (Activity onStart/onStop). Arka planda PC yoklanmaz. */
    private val foreground = MutableStateFlow(true)

    fun setForeground(on: Boolean) {
        foreground.value = on
        if (!on) gemma.birak()
        if (!on) finishRecording(cancel = true) // ekran kapanınca/uygulamadan çıkınca mikrofon açık kalmasın
    }

    init {
        player.onInterrupted = { speakingKey = null }
        viewModelScope.launch {
            var misses = 0
            while (isActive) {
                foreground.first { it }
                val was = online
                online = api.health()
                vpnUp = vpnActive()
                if (online == true) {
                    misses = 0
                    if (was != true) onBackOnline() else if (paired) modTazele()
                } else {
                    misses++
                    tema = tema.gecerli(android.os.SystemClock.elapsedRealtime() - temaAni)
                }
                // Kapalı PC'yi sürekli yoklama: 5, 10, 20, en çok 30 sn. Ekrana dönünce hemen bakılır.
                val wait = if (online == true) 15_000L else (5_000L shl (misses - 1).coerceIn(0, 3)).coerceAtMost(30_000L)
                withTimeoutOrNull(wait) {
                    foreground.first { !it }
                    foreground.first { it }
                }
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

    /** PC'ye yeniden ulaşıldı: PC'de olan biteni al, bildirim kaydı düştüyse kendiliğinden yenile. */
    private suspend fun onBackOnline() {
        wakeStatus = null
        if (!paired) return
        dersYolla()
        val status = modTazele()
        learnWol(status)
        if (status?.push == false) syncPush(force = true, renew = true)
        loadHistory()
    }

    // ── Mod ve renk (Jarvis / Ultron): PC söyler, HUD ve bütün arayüz uyar ──
    var tema by mutableStateOf(Tema())
        private set
    private var temaAni = 0L
    private var temaSira = 0
    /** Ayarlar'daki mod/renk seçiminin sonucu. */
    var modDurum by mutableStateOf<String?>(null)
        private set
    var modBekliyor by mutableStateOf(false)
        private set

    private suspend fun modTazele(): StatusDto? {
        val sira = ++temaSira
        val s = runCatching { api.status() }.getOrNull() ?: return null
        if (sira != temaSira) return s // daha yeni bir istek yolda: eski cevap modu geri çevirmesin
        temaAni = android.os.SystemClock.elapsedRealtime()
        val yeni = s.tema()
        if (yeni.ultron != tema.ultron) fillers.clear() // dolgu cümleleri modun sesiyle
        tema = yeni
        yerelSes.kalin = yeni.ultron
        return s
    }

    /** Telefonda çalışan komut "Ultron, …" / "Jarvis, …" diye başladıysa PC'deki mod da değişsin. */
    private suspend fun hitabaUy(metin: String) {
        val ultron = Komutlar.hitap(metin) ?: return
        if (!paired || online != true || ultron == tema.ultron) return
        runCatching { api.chat(modCumlesi(ultron)) }
        modTazele()
    }

    private fun modCumlesi(ultron: Boolean) = if (ultron) "ultron moduna geç" else "jarvis'e dön"

    fun modSec(ultron: Boolean) { if (ultron != tema.ultron) modYolla(modCumlesi(ultron)) }

    fun renkSec(renk: String) = modYolla("küreyi $renk yap")

    private fun modYolla(cumle: String) {
        if (modBekliyor) return
        modBekliyor = true
        viewModelScope.launch {
            modDurum = try { api.chat(cumle).display } catch (e: ApiException) { e.message }
            modTazele()
            modBekliyor = false
        }
    }

    fun loadHistory() {
        viewModelScope.launch {
            runCatching { api.messages() }.onSuccess { list ->
                if (sending || recording || speakingKey != null) return@onSuccess // süren konuşmayı bozma
                // PC'ye hiç gitmemiş son mesajlar (bağlantı yokken yazılan + hata balonu) listede kalsın
                val unsent = if (items.lastOrNull()?.let { it.failed || it.local } == true) items.takeLastWhile { it.serverId == null } else emptyList()
                items.clear()
                list.forEach {
                    items += ChatItem(nextKey++, it.role == "user", it.text, it.source, it.source == "error",
                        serverId = it.id.takeIf { _ -> it.role != "user" })
                }
                items += unsent
            }
        }
    }

    /** Sohbet kutusundaki taslak; gönderilemezse geri konur. */
    var draft by mutableStateOf("")

    /** Gönderildiyse true (giriş kutusu ancak o zaman temizlenir). */
    fun send(text: String): Boolean {
        val t = text.trim()
        if (t.isEmpty() || sending) return false
        val komut = mesajSecimi(t) ?: Komutlar.coz(t, pcVar = online == true)
        if (komut == null && !paired && !gemma.hazir) return false
        if (komut !is Komut.Bak) items += ChatItem(nextKey++, fromUser = true, text = t, local = komut != null)
        sending = true
        viewModelScope.launch {
            try {
                if (komut != null && yerelYap(komut, t, sesli = false)) return@launch
                if ((!paired || online == false) && gemmaCevapla(t, sesli = false)) return@launch
                if (!paired) throw ApiException("Bunu PC'deki Jarvis yapabilir; önce Ayarlar'dan eşleştir.")
                val r = api.chat(t)
                if (telefonaDus(r.phoneTask, t, sesli = false)) return@launch
                items += ChatItem(nextKey++, false, r.display, r.source, failed = !r.ok, serverId = r.id, music = r.intent in MUSIC_INTENTS)
                launch { modTazele() }
            } catch (e: ApiException) {
                if (e.status == 0 && gemmaCevapla(t, sesli = false)) return@launch
                showError(e)
                if (e.status == 0 && draft.isBlank()) draft = t // PC'ye ulaşmadı: yeniden yazmak zorunda kalma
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
        if (online == false && yerelSes.duyabilir()) return yerelDinle()
        if (!recorder.start()) {
            voiceHint = "Mikrofon açılamadı."
            return
        }
        recording = true
        viewModelScope.launch {
            var left = MAX_RECORD_MS
            while (recording) {
                micLevel = recorder.level()
                delay(80)
                left -= 80
                if (left <= 0) finishRecording() // buton takılı kalırsa sonsuza kadar kaydetme
            }
            micLevel = 0f
        }
    }

    /** Buton bırakıldı: kaydı gönder. cancel=true ise at. */
    fun finishRecording(cancel: Boolean = false) {
        if (!recording) return
        recording = false
        if (yerelKulak) {
            if (cancel) { yerelKulak = false; yerelSes.kapat() } else { sending = true; yerelSes.birak() }
            return
        }
        val file = recorder.stop()
        if (cancel) return
        if (file == null) {
            voiceHint = "Konuşurken butonu basılı tut."
            return
        }
        val placeholder = ChatItem(nextKey++, fromUser = true, text = "🎤 …")
        items += placeholder
        sending = true
        val filler = startFiller()
        viewModelScope.launch {
            try {
                val duyulan = api.stt(file)
                if (duyulan.unsure) throw ApiException("Tam anlayamadım (“${duyulan.text.take(60)}” gibi duydum). Tekrar söyler misin?", 422)
                if (duyulan.text.isBlank()) throw ApiException("Seni duyamadım, tekrar söyler misin?", 422)
                replace(placeholder.key) { it.copy(text = duyulan.text) }
                lastHeard = duyulan.text
                val komut = mesajSecimi(duyulan.text) ?: Komutlar.coz(duyulan.text, pcVar = true)
                if (komut != null) {
                    replace(placeholder.key) { it.copy(local = true) }
                    if (yerelYap(komut, duyulan.text, sesli = true)) return@launch
                    replace(placeholder.key) { it.copy(local = false) }
                }
                val r = api.chat(duyulan.text)
                launch { modTazele() }
                filler.cancel()
                withTimeoutOrNull(2_500) { while (fillerPlaying) delay(40) } // dolgu cümlesi bitsin, üst üste binmesin
                if (telefonaDus(r.phoneTask, duyulan.text, sesli = true)) return@launch
                lastReply = r.speak
                val reply = ChatItem(nextKey++, false, r.display, r.source, failed = !r.ok, serverId = r.id, music = r.intent in MUSIC_INTENTS)
                items += reply
                speak(reply) // sesli soruya sesli cevap
            } catch (e: ApiException) {
                items.removeAll { it.key == placeholder.key }
                if (e.status == 422) voiceHint = e.message else showError(e)
            } finally {
                filler.cancel()
                sending = false
                file.delete()
            }
        }
    }

    // ── Dolgu sesi: cevap gecikirse (Claude) "Bir bakayım." (PC'deki HUD ile aynı üç cümle, bir kez iner) ──
    private val fillers = mutableMapOf<Int, ByteArray>()
    private var fillerPlaying = false

    private fun startFiller() = viewModelScope.launch {
        delay(FILLER_AFTER_MS)
        val n = (0..2).random()
        val bytes = fillers[n] ?: runCatching { api.filler(n) }.getOrNull()?.also { fillers[n] = it } ?: return@launch
        if (!sending) return@launch
        fillerPlaying = true
        player.play(bytes) { fillerPlaying = false }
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
                // Zarf sadece HUD animasyonu için: ses onu beklemeden başlar, zarf gelince animasyona katılır.
                var env: Envelope? = null
                launch { env = runCatching { api.ttsEnvelope(id) }.getOrNull() }
                val speech = api.tts(id)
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
                    val e = env
                    speechLevel = if (e == null || pos < 0) 0f else e.levels.getOrElse(pos * e.fps / 1000) { 0f }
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
        yerelSes.sus()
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
        yerelSes.bitir()
    }

    // ── Telefonun kendi işleri (24 Ara): anında komutlar, kamera, Pilot ──
    /** "annemi ara" ilk kez denince rehber izni istenir; cevap gelince komut sürer (JarvisRoot). */
    var rehberSor by mutableStateOf(false)
    private var rehberCevap: CompletableDeferred<Unit>? = null

    fun rehberCevaplandi() { rehberSor = false; rehberCevap?.complete(Unit) }

    private suspend fun rehberIste() {
        if (telefon.rehberIzni() || settings.rehberSoruldu) return
        settings.rehberSoruldu = true
        rehberCevap = CompletableDeferred()
        rehberSor = true
        rehberCevap?.await()
    }

    // ── WhatsApp mesajı: rehber telefonda, Claude ve PC gerekmez ──
    private class MesajSoru(val adlar: List<String>, val kisiler: Map<String, String>, val metin: String, val an: Long = System.currentTimeMillis())
    private var mesajSoru: MesajSoru? = null

    /** "Hangi Ali?" sorusunun cevabı (1 dk). Başka bir şey dendiyse soru düşer. */
    private fun mesajSecimi(cevap: String): Komut? {
        val s = mesajSoru ?: return null
        mesajSoru = null
        if (System.currentTimeMillis() - s.an > 60_000) return null
        if (Regex("iptal|vazgeç|boşver|boş ver|hiçbiri").matches(Komutlar.sade(cevap))) return Komut.Olmaz("Tamam, yazmadım.")
        val ad = Mesaj.sec(cevap, s.adlar) ?: return null
        settings.mesajKisisi(s.adlar, ad)
        return Komut.MesajKisi(ad, s.kisiler.getValue(ad), s.metin)
    }

    private suspend fun mesaj(k: Komut.Mesaj, metin: String, sesli: Boolean): Boolean {
        val kisiler = if (telefon.rehberIzni()) telefon.mesajKisileri() else emptyMap()
        val (es, yazi) = Mesaj.bul(k.govde, kisiler.keys.toList())
        if (!k.acik && (es.isEmpty() || yazi.isEmpty())) return false // "Excel'e yaz": mesaj değil
        hitabaUy(metin)
        val jarvisDedi = Komutlar.hitap(metin) == false
        if (es.isEmpty()) { // grup, rehberde olmayan biri ya da izin yok: ekranı Pilot kullanır
            if (PilotService.acik != null && online == true) pilot(k.istek, sesli, jarvisDedi)
            else yerelCevap(if (!telefon.rehberIzni()) "Kime yazacağımı bulmam için rehber izni gerek: telefonun Ayarlar, Uygulamalar, Jarvis, İzinler, Kişiler." else "Rehberinde bu adda birini bulamadım. Rehberde nasıl kayıtlıysa öyle söyle.", sesli)
            return true
        }
        val ad = es.singleOrNull() ?: settings.mesajKisisi(es)
        if (ad == null) {
            mesajSoru = MesajSoru(es.take(4), kisiler, yazi)
            yerelCevap("Birden çok kişi var: ${es.take(4).joinToString(", ")}. Hangisi?", sesli)
        } else mesajYaz(ad, kisiler.getValue(ad), yazi, sesli, jarvisDedi)
        return true
    }

    private fun mesajYaz(ad: String, no: String, yazi: String, sesli: Boolean, jarvisDedi: Boolean) {
        val p = PilotService.acik
        if (p == null || yazi.isEmpty()) {
            yerelCevap(
                if (!telefon.whatsappAc(no, yazi)) "Telefonda WhatsApp bulamadım."
                else if (yazi.isEmpty()) "$ad sohbetini açtım."
                else "$ad için mesajı yazdım, gönder düğmesine sen bas. Göndermeyi de ben yapayım istersen Ayarlar'dan Pilot'u aç.", sesli)
            return
        }
        val renk = rgb(tema.renkler[0]).toArgb()
        val modAdi = tema.ad
        viewModelScope.launch { yerelCevap(withContext(Dispatchers.IO) { p.whatsapp(ad, no, yazi, modAdi, renk, ultronMu(jarvisDedi)) }, sesli) }
    }

    /** Her riskli dokunuşta PC'ye taze sorulur; ulaşılamazsa ya da "Jarvis, …" dendiyse Jarvis kuralları (önce sorar). */
    private fun ultronMu(jarvisDedi: Boolean): () -> Boolean =
        { !jarvisDedi && runBlocking { runCatching { api.status() }.getOrNull()?.tema()?.ultron == true } }

    /** true: burada bitti. false: cümle PC'ye gitsin. */
    private suspend fun yerelYap(k: Komut, metin: String, sesli: Boolean): Boolean {
        when (k) {
            is Komut.Bak -> { viewModelScope.launch { hitabaUy(metin) }; cek(if (k.soru == metin) metin else k.soru, sesli); return true }
            // Önce mod: "Ultron, telefonda …" sormadan yapacak
            is Komut.Pilot -> { hitabaUy(metin); pilot(k.istek, sesli, jarvisDedi = Komutlar.hitap(metin) == false); return true }
            is Komut.Mesaj -> { if (k.acik) rehberIste(); return mesaj(k, metin, sesli) }
            is Komut.MesajKisi -> { mesajYaz(k.ad, k.no, k.metin, sesli, jarvisDedi = false); return true }
            is Komut.KisiAra -> rehberIste()
            else -> {}
        }
        val cevap = telefon.yap(k) ?: return false // PC'ye giden cümlede modu PC değiştirir
        viewModelScope.launch { hitabaUy(metin) }
        yerelCevap(cevap, sesli)
        return true
    }

    /** Telefonun kalıplarına uymayan ama Claude'un telefon işi olduğunu anladığı cümle. */
    private suspend fun telefonaDus(gorev: String?, metin: String, sesli: Boolean): Boolean {
        if (gorev.isNullOrBlank()) return false
        modTazele()
        val jarvisDedi = Komutlar.hitap(metin) == false
        val k = Mesaj.coz(gorev) as? Komut.Mesaj
        if (k != null) { rehberIste(); if (mesaj(k, if (jarvisDedi) "Jarvis, $gorev" else gorev, sesli)) return true }
        pilot(gorev, sesli, jarvisDedi)
        return true
    }

    private fun yerelCevap(metin: String, sesli: Boolean) {
        val item = ChatItem(nextKey++, false, metin, "telefon", local = true)
        items += item
        lastReply = metin
        if (sesli) yerelSoyle(item)
    }

    private fun yerelSoyle(item: ChatItem) {
        stopSpeaking()
        speakingKey = item.key
        playing = true
        yerelSes.soyle(item.text) { viewModelScope.launch { if (speakingKey == item.key) { speakingKey = null; playing = false; speechLevel = 0f } } }
        viewModelScope.launch { // telefonun kendi sesinin zarfı yok: HUD yumuşak bir dalgayla konuşur
            var t = 0.0
            while (speakingKey == item.key) { t += 0.033; speechLevel = (0.35 + 0.25 * kotlin.math.sin(t * 17) * kotlin.math.sin(t * 5)).toFloat(); delay(33) }
        }
    }

    // PC kapalıyken bas-konuş: telefonun kendi ses tanıması
    private var yerelKulak = false

    private fun yerelDinle() {
        yerelKulak = true
        recording = true
        yerelSes.dinle { duyulan ->
            val iptal = !yerelKulak
            yerelKulak = false; recording = false; sending = false; micLevel = 0f
            if (iptal) return@dinle
            if (duyulan == null) { voiceHint = "Seni duyamadım, tekrar söyler misin?"; return@dinle }
            lastHeard = duyulan
            val k = mesajSecimi(duyulan) ?: Komutlar.coz(duyulan, pcVar = false)
            if (k !is Komut.Bak) items += ChatItem(nextKey++, true, duyulan, local = true)
            sending = true
            viewModelScope.launch {
                try {
                    if ((k == null || !yerelYap(k, duyulan, sesli = true)) && !gemmaCevapla(duyulan, sesli = true))
                        yerelCevap("Bilgisayara ulaşamıyorum. Şu an yalnız telefonun kendi işlerini yapabilirim: alarm, fener, ses, arama, uygulama açma. Ayarlar'dan internetsiz yapay zekâyı indirirsen soruları da cevaplarım.", sesli = true)
                } finally { sending = false }
            }
        }
        viewModelScope.launch { while (yerelKulak && recording) { micLevel = yerelSes.seviye; delay(80) } }
    }

    // Kamera
    /** Kamera açılsın mı (JarvisRoot okuyup sıfırlar). */
    var kameraIste by mutableStateOf(false)
    private var fotoSesli = false

    fun cek(soru: String, sesli: Boolean = false) {
        if (!paired) { voiceHint = "Fotoğrafa PC'deki Claude bakıyor; önce Ayarlar'dan eşleştir."; return }
        settings.fotoSoru = soru.trim() // kamera açıkken Android uygulamayı öldürebilir: soru kaybolmasın
        fotoSesli = sesli
        kameraIste = true
    }

    /** Galeriden seçilecek fotoğrafın sorusu. */
    fun fotoSorusu(soru: String) { settings.fotoSoru = soru.trim(); fotoSesli = false }

    /** Çekmekten vazgeçildi: yazılan soru kutuya geri döner. */
    fun fotoVazgecildi() {
        if (draft.isBlank() && !fotoSesli && settings.fotoSoru != Komutlar.BAK) draft = settings.fotoSoru
        settings.fotoSoru = ""
    }

    fun fotoGeldi(uri: android.net.Uri) {
        val soru = settings.fotoSoru.ifBlank { Komutlar.BAK }
        settings.fotoSoru = ""
        if (sending) return
        sending = true
        viewModelScope.launch {
            try {
                val (jpeg, kucuk) = withContext(Dispatchers.IO) { Foto.hazirla(getApplication(), uri) }
                    ?: throw ApiException("Fotoğraf okunamadı, tekrar çeker misin?")
                items += ChatItem(nextKey++, true, soru, photo = kucuk.asImageBitmap())
                lastHeard = soru
                val r = api.look(soru, jpeg)
                val cevap = ChatItem(nextKey++, false, r.display, r.source, failed = !r.ok, serverId = r.id)
                items += cevap
                lastReply = r.speak
                if (fotoSesli) speak(cevap)
            } catch (e: ApiException) {
                showError(e)
            } finally {
                sending = false
                Foto.sil(getApplication())
            }
        }
    }

    // Pilot
    /** Erişilebilirlik ayarından açık mı (Ayarlar ekranı gösterir). */
    var pilotAcik by mutableStateOf(PilotService.acik != null)
        private set

    fun pilotKapat() { PilotService.acik?.disableSelf(); pilotAcik = false }

    private fun pilot(istek: String, sesli: Boolean, jarvisDedi: Boolean) {
        val p = PilotService.acik
        if (p == null) {
            yerelCevap("Bunun için Pilot'u açman gerek: Ayarlar sayfasında Pilot bölümü nasıl açılacağını anlatıyor.", sesli)
            requestedTab = 2
            return
        }
        if (online != true) return yerelCevap("Pilot'un beyni bilgisayarda, ona ulaşamıyorum.", sesli)
        yerelCevap("Tamam, telefonu kullanıyorum. Durdurmak için üstteki DUR'a ya da iki kez ses kısmaya bas.", sesli = false)
        val ad = tema.ad
        val renk = rgb(tema.renkler[0]).toArgb()
        viewModelScope.launch {
            val said = withContext(Dispatchers.IO) { p.uc(istek, ad, renk, ultronMu(jarvisDedi), api::pilot).also { runCatching { api.pilotStop() } } }
            yerelCevap(said, sesli)
        }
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
            } catch (e: java.security.GeneralSecurityException) {
                pairStatus = "Anahtar telefonda saklanamadı (Android Keystore). Telefonu yeniden başlatıp yeni kodla dene."
            }
        }
    }

    fun unpair() {
        settings.token = null
        settings.sentFcmToken = null
        paired = false
        tema = Tema()
        items.clear()
        pairStatus = null
        pushStatus = "Bildirimler için önce eşleştir."
    }

    /** Ayarlar'daki adres kutusunun taslağı ve hatası. */
    var urlDraft by mutableStateOf(settings.serverUrl)
    var urlError by mutableStateOf<String?>(null)
        private set
    val urlDirty: Boolean
        get() = urlDraft.trim().trimEnd('/') != serverUrl

    /** Bozuk adres kaydedilmez (eskiden kaydedilip her açılışta uygulamayı çökertiyordu). */
    fun saveServerUrl() {
        val (good, error) = checkServerUrl(urlDraft)
        urlError = error
        if (good == null) return
        settings.serverUrl = good
        serverUrl = settings.serverUrl
        urlDraft = serverUrl
        online = null
    }

    /** Çıkarken kaybolacak bir şey var mı (çıkış onayında söylenir). */
    val unsaved: String?
        get() = when {
            draft.isNotBlank() -> "Yazdığın mesaj henüz gönderilmedi."
            urlDirty -> "PC adresindeki değişikliği kaydetmedin."
            else -> null
        }

    var canNotify by mutableStateOf(Notifications.canPost(app))
        private set

    fun refreshPermissions() {
        canNotify = Notifications.canPost(getApplication())
        pilotAcik = PilotService.acik != null
    }

    // ── PC'yi uyandır (Aşama 5, Wake-on-LAN) ──
    var canWake by mutableStateOf(settings.wolMac != null)
        private set
    var wakeStatus by mutableStateOf<String?>(null)
        private set

    /** PC açıkken ağ kartı adresini öğren: PC uyuyunca lazım olacak. */
    private fun learnWol(status: StatusDto?) {
        if (status == null) return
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
        if (updateProgress != null) return
        val info = update ?: run {
            // "Güncelleme hazır" bildirimine dokunuldu ama sürüm bilgisi henüz gelmedi: öğren, sonra devam et
            viewModelScope.launch {
                updateStatus = "Sürüm bilgisi alınıyor…"
                runCatching { api.latestApk() }
                    .onSuccess { latest ->
                        if (latest.versionCode > BuildConfig.VERSION_CODE) {
                            update = latest
                            startUpdate()
                        } else updateStatus = "Jarvis güncel (${BuildConfig.VERSION_NAME})."
                    }
                    .onFailure { updateStatus = it.message }
            }
            return
        }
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

    fun syncPush(force: Boolean = false, renew: Boolean = false) {
        viewModelScope.launch {
            pushStatus = try {
                FcmRegistrar.sync(settings, api, force, renew)
            } catch (e: ApiException) {
                "Bildirim kaydı başarısız: ${e.message}"
            }
        }
    }
}
