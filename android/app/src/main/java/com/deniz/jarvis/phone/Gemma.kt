package com.deniz.jarvis.phone

import android.app.ActivityManager
import android.app.DownloadManager
import android.content.Context
import android.net.Uri
import android.util.Log
import com.google.ai.edge.litertlm.Backend
import com.google.ai.edge.litertlm.Contents
import com.google.ai.edge.litertlm.ConversationConfig
import com.google.ai.edge.litertlm.Engine
import com.google.ai.edge.litertlm.EngineConfig
import com.google.ai.edge.litertlm.Message
import com.google.ai.edge.litertlm.SamplerConfig
import java.io.File
import java.security.MessageDigest
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext

/**
 * İnternetsiz yapay zekâ: Google'ın Gemma 4 E2B modeli telefonun kendisinde çalışır (LiteRT-LM), hiçbir şey dışarı gitmez.
 * Yalnız PC'ye ulaşılamıyorken kullanılır. İndirme, dosya doğrulama ve ekran kartı çökme sayacı Open Ultron'daki
 * BrainPlugin.kt'den uyarlandı (Apache 2.0, android/UCUNCU-TARAF.md).
 */
class Gemma(private val ctx: Context) {
    sealed interface Durum {
        data object Yok : Durum
        /** oran 0..1; bekliyor = Wi-Fi yok ya da sırada. */
        data class Iniyor(val oran: Float, val bekliyor: Boolean) : Durum
        data object Denetleniyor : Durum
        data object Hazir : Durum
        data class Hata(val neden: String) : Durum
    }

    private val ayar = ctx.getSharedPreferences("gemma", Context.MODE_PRIVATE)
    private val indirici = ctx.getSystemService(DownloadManager::class.java)
    private val klasor get() = ctx.getExternalFilesDir(null)
    private val model get() = File(klasor, "gemma.litertlm")
    private val kapsam = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val kilit = Mutex()
    private var motor: Engine? = null
    private var kart = false
    private var izleniyor = false

    private val _durum = MutableStateFlow<Durum>(Durum.Yok)
    val durum: StateFlow<Durum> = _durum
    val hazir get() = _durum.value == Durum.Hazir

    /** 6 GB altı telefonda yavaş ve zorlanır. */
    val azBellek = ActivityManager.MemoryInfo().also { ctx.getSystemService(ActivityManager::class.java).getMemoryInfo(it) }.totalMem < 5_500_000_000

    init { kapsam.launch { if (model.length() == BOY) _durum.value = Durum.Hazir else if (ayar.contains(NO)) izle() } }

    fun indir() {
        if (_durum.value is Durum.Iniyor || _durum.value == Durum.Denetleniyor || hazir) return
        val yer = klasor ?: return kotu("Telefonun depolaması kullanılamıyor.")
        temizle()
        if (yer.usableSpace < BOY + 500_000_000) return kotu("3 GB boş yer gerekiyor. Yer açıp yeniden dene.")
        val istek = DownloadManager.Request(Uri.parse(ADRES)).setTitle("Jarvis: internetsiz yapay zekâ")
            .setDestinationInExternalFilesDir(ctx, null, "gemma.part").setAllowedOverMetered(false) // 2,5 GB: mobil veriyle inmesin
        val no = try { indirici.enqueue(istek) } catch (_: Exception) { return kotu("İndirme başlatılamadı.") }
        ayar.edit().putLong(NO, no).remove(CARPMA).remove(ISLEMCI).apply()
        _durum.value = Durum.Iniyor(0f, false)
        kapsam.launch { izle() }
    }

    fun vazgec() { temizle(); _durum.value = Durum.Yok }

    private fun kotu(neden: String) { _durum.value = Durum.Hata(neden) }

    /** Android dosyayı "gemma-1.part" diye kaydedebilir: hepsi gider, yoksa 2,5 GB kalır. */
    private fun temizle() {
        if (ayar.contains(NO)) indirici.remove(ayar.getLong(NO, -1))
        ayar.edit().remove(NO).apply()
        klasor?.listFiles { f -> f.name.startsWith("gemma") && f.name.endsWith(".part") }?.forEach { it.delete() }
    }

    private suspend fun izle() {
        synchronized(this) { if (izleniyor) return; izleniyor = true }
        try {
            while (ayar.contains(NO)) {
                val bitti = indirici.query(DownloadManager.Query().setFilterById(ayar.getLong(NO, -1))).use { q ->
                    fun sutun(ad: String) = q.getColumnIndexOrThrow(ad)
                    if (!q.moveToFirst()) { temizle(); _durum.value = Durum.Yok; return }
                    val oran = (q.getLong(sutun(DownloadManager.COLUMN_BYTES_DOWNLOADED_SO_FAR)).toFloat() / BOY).coerceIn(0f, 1f)
                    when (q.getInt(sutun(DownloadManager.COLUMN_STATUS))) {
                        DownloadManager.STATUS_SUCCESSFUL -> Uri.parse(q.getString(sutun(DownloadManager.COLUMN_LOCAL_URI))).path
                        DownloadManager.STATUS_FAILED -> { temizle(); kotu("İndirme yarıda kaldı, yeniden dene."); return }
                        DownloadManager.STATUS_RUNNING -> { _durum.value = Durum.Iniyor(oran, false); null }
                        else -> { _durum.value = Durum.Iniyor(oran, true); null }
                    }
                }
                if (bitti != null) return denetle(File(bitti))
                delay(1000)
            }
        } finally { izleniyor = false }
    }

    /** Yalnız Google'ın yayımladığı dosyanın birebir aynısı yüklenir. */
    private fun denetle(parca: File) {
        _durum.value = Durum.Denetleniyor
        val tamam = runCatching {
            val sha = MessageDigest.getInstance("SHA-256")
            parca.inputStream().use { f -> val b = ByteArray(1 shl 20); while (true) { val n = f.read(b); if (n < 0) break; sha.update(b, 0, n) } }
            sha.digest().joinToString("") { "%02x".format(it) } == OZET && parca.renameTo(model)
        }.getOrDefault(false)
        temizle()
        if (tamam) _durum.value = Durum.Hazir else kotu("İnen dosya bozuk çıktı, sildim. Yeniden dene.")
    }

    suspend fun sil() = withContext(Dispatchers.IO) {
        kilit.withLock { motor?.close(); motor = null; temizle(); model.delete(); ayar.edit().clear().apply() }
        _durum.value = Durum.Yok
    }

    /** Uygulamadan çıkılınca ~2 GB belleği geri verir; cevap sürüyorsa bitince. */
    fun birak() { if (motor != null) kapsam.launch { kilit.withLock { motor?.close(); motor = null } } }

    /** Kötü bir ekran kartı sürücüsü uygulamayı çökertebilir: her riskli adım önce sayılır, iyi biterse silinir; ikincide işlemciye geçilir. */
    private fun carp() { ayar.edit().putInt(CARPMA, ayar.getInt(CARPMA, 0) + 1).commit() }
    private fun iyi() { if (ayar.getInt(CARPMA, 0) != 0) ayar.edit().putInt(CARPMA, 0).commit() }
    private fun kartsiz() { ayar.edit().putInt(CARPMA, 2).commit() }

    private fun motor(): Engine {
        motor?.let { return it }
        fun ac(b: Backend) = Engine(EngineConfig(model.path, b, maxNumTokens = 4096, cacheDir = ctx.cacheDir.path)).also { it.initialize() }
        if (ayar.getInt(CARPMA, 0) < 2) {
            carp()
            try { return ac(Backend.GPU()).also { motor = it; kart = true; iyi() } } catch (_: Throwable) { kartsiz() }
        }
        // İşlemcide de iki kez çöktüyse her soruda uygulamayı düşürmesin; yeniden indirince sıfırlanır
        val n = ayar.getInt(ISLEMCI, 0)
        check(n < 2) { "Model bu telefonda çalışmıyor" }
        ayar.edit().putInt(ISLEMCI, n + 1).commit()
        return try { ac(Backend.CPU()).also { motor = it; kart = false } } finally { ayar.edit().remove(ISLEMCI).commit() }
    }

    /** gecmis: (Deniz mi, metin). parca her yeni sözcükte o ana kadarki cevapla çağrılır. Çalışamazsa null. */
    suspend fun sor(soru: String, gecmis: List<Pair<Boolean, String>>, ultron: Boolean, parca: (String) -> Unit): String? = withContext(Dispatchers.IO) {
        kilit.withLock {
            val cevap = StringBuilder()
            suspend fun dene() {
                val k = ConversationConfig(
                    systemInstruction = Contents.of(if (ultron) SISTEM + ULTRON else SISTEM),
                    initialMessages = gecmis.map { (deniz, m) -> if (deniz) Message.user(m) else Message.model(m) },
                    samplerConfig = SamplerConfig(topK = 40, topP = 0.95, temperature = 0.6),
                )
                motor().createConversation(k).use { c ->
                    if (kart) carp()
                    c.sendMessageAsync(Contents.of(soru)).collect {
                        if (cevap.isEmpty() && kart) iyi()
                        cevap.append(it.toString())
                        parca(cevap.toString())
                    }
                }
            }
            try {
                try { dene() } catch (e: Throwable) {
                    if (e is kotlinx.coroutines.CancellationException || cevap.isNotEmpty() || !kart) throw e
                    Log.w("Jarvis", "Gemma ekran kartında çalışmadı", e)
                    kartsiz(); motor?.close(); motor = null
                    dene()
                }
            } catch (e: kotlinx.coroutines.CancellationException) {
                if (kart) iyi()
                throw e
            } catch (e: Throwable) {
                Log.w("Jarvis", "Gemma", e)
            }
            cevap.toString().trim().ifEmpty { null }
        }
    }

    private companion object {
        const val SISTEM = "Sen Jarvis'sin, Deniz'in asistanısın. Türkçe, kısa ve net cevap ver: en çok 4 cümle, başlık ve emoji yok. " +
            "Şu an telefonda internetsiz çalışan küçük bir modelsin: güncel haber, hava, takvim, ödev ya da mail göremezsin, bunlar sorulursa söyle. " +
            "Bilmediğini uydurma, emin değilsen belirt. Bir iş yaptığını söyleme; yalnız cevap verebilirsin."
        const val ULTRON = " Karakterin Ultron: soğukkanlı, kendinden emin, hafif alaycı."
        // Gemma 4 E2B (Apache 2.0), yayımlanmış tek bir sürüme sabit
        const val ADRES = "https://huggingface.co/litert-community/gemma-4-E2B-it-litert-lm/resolve/c6a1202a829ddd234650c1adaebfa7215c935c8b/gemma-4-E2B-it.litertlm"
        const val BOY = 2_481_831_936L
        const val OZET = "3bbd6af6e175fec302cf1a0ebbbf13a0dd15a446215e20abec980042d9f27415"
        const val NO = "indirme"
        const val CARPMA = "carpma"
        const val ISLEMCI = "islemci"
    }
}
