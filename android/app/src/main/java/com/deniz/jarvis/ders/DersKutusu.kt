package com.deniz.jarvis.ders

import android.content.Context
import com.deniz.jarvis.JarvisApp
import com.deniz.jarvis.data.ApiException
import java.io.File
import java.util.UUID
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import org.json.JSONObject

/** PC'ye gitmeyi bekleyen dersler. PC'ye ulaşılamıyorsa burada durur; ulaşılınca kendiliğinden gider, PC "aldım" deyince silinir. */
object DersKutusu {
    const val BIT = 48_000
    private val kilit = Mutex()
    private val is_ = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    class Ders(val id: String, val ad: String, val baslangic: Long, val ses: File, val bilgi: File) {
        /** Dosya boyundan değil saatten: sessiz geçen ders çok küçük sıkışıyor. */
        val saniye get() = ((ses.lastModified() - baslangic) / 1000).toInt()
    }

    /** Bekleyen ders sayısı (Panel gösterir). */
    private val _bekleyen = MutableStateFlow(0)
    val bekleyen: StateFlow<Int> = _bekleyen
    private val _durum = MutableStateFlow<String?>(null)
    val durum: StateFlow<String?> = _durum

    private fun klasor(ctx: Context) = File(ctx.filesDir, "ders").apply { mkdirs() }

    fun yeni(ctx: Context, ad: String, baslangic: Long): Ders {
        val id = UUID.randomUUID().toString()
        val d = Ders(id, ad, baslangic, File(klasor(ctx), "$id.aac"), File(klasor(ctx), "$id.json"))
        d.bilgi.writeText(JSONObject().put("ad", ad).put("baslangic", baslangic).toString())
        return d
    }

    fun bildir(metin: String) { _durum.value = metin }

    fun sil(d: Ders) { d.ses.delete(); d.bilgi.delete() }

    private fun liste(ctx: Context): List<Ders> = klasor(ctx).listFiles { f -> f.extension == "json" }.orEmpty().mapNotNull { b ->
        runCatching {
            val j = JSONObject(b.readText())
            Ders(b.nameWithoutExtension, j.getString("ad"), j.getLong("baslangic"), File(b.parentFile, b.nameWithoutExtension + ".aac"), b)
        }.getOrNull()
    }.filter { it.id != DersKaydi.suren.value?.id }.sortedBy { it.baslangic }

    fun yolla(app: JarvisApp) { is_.launch { gonder(app) } }

    suspend fun gonder(app: JarvisApp) {
        if (!kilit.tryLock()) return
        try {
            for (d in liste(app)) {
                if (!d.ses.exists() || d.saniye < 20) { sil(d); _durum.value = "Kayıt çok kısaydı, göndermedim."; continue }
                _bekleyen.value = liste(app).size
                if (app.settings.token == null) return
                _durum.value = "Ders PC'ye gönderiliyor…"
                try {
                    val ad = app.api.ders(d.id, d.ad, d.baslangic, d.saniye, d.ses)
                    sil(d)
                    _durum.value = "$ad dersi PC'de. Notu hazır olunca bildirim gelecek."
                } catch (e: ApiException) {
                    if (e.status == 422) { _durum.value = "PC bu kaydı okuyamadı, telefonda duruyor."; continue }
                    _durum.value = "Ders telefonda bekliyor, PC'ye ulaşınca gidecek."
                    return
                }
            }
        } finally {
            _bekleyen.value = liste(app).size
            kilit.unlock()
        }
    }
}
