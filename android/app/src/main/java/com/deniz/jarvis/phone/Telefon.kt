package com.deniz.jarvis.phone

import android.Manifest
import android.app.SearchManager
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraManager
import android.media.AudioManager
import android.net.Uri
import android.os.BatteryManager
import android.provider.AlarmClock
import android.provider.ContactsContract.CommonDataKinds.Phone
import android.provider.ContactsContract.Data
import android.provider.MediaStore
import android.provider.Settings
import android.view.KeyEvent
import androidx.core.content.ContextCompat
import com.deniz.jarvis.ders.DersKaydi
import com.deniz.jarvis.pilot.PilotKurallari.kat
import java.util.Calendar
import kotlin.math.roundToInt
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext

/**
 * Telefonun kendi komutları. [yap] ne söyleneceğini döndürür; null = burada olmadı, cümle PC'ye gitsin.
 * Ses, medya, fener ve zamanlayıcı yöntemleri Open Ultron'daki CommandPlugin.kt'den (Apache 2.0, android/UCUNCU-TARAF.md).
 */
class Telefon(private val ctx: Context) {
    private val ses = ctx.getSystemService(Context.AUDIO_SERVICE) as AudioManager

    fun rehberIzni() = ContextCompat.checkSelfPermission(ctx, Manifest.permission.READ_CONTACTS) == PackageManager.PERMISSION_GRANTED

    suspend fun yap(k: Komut): String? = try {
        when (k) {
            is Komut.Fener -> fener(k.ac)
            is Komut.Alarm -> alarm(k)
            Komut.AlarmlariGoster -> { git(Intent(AlarmClock.ACTION_SHOW_ALARMS)); "Alarmlarını açtım. Kapatmayı ya da silmeyi buradan sen yapabilirsin." }
            is Komut.Zamanlayici -> zamanlayici(k)
            is Komut.Ses -> sesAyarla(k.yuzde)
            is Komut.SesDegis -> {
                val yon = if (k.yukari) AudioManager.ADJUST_RAISE else AudioManager.ADJUST_LOWER
                repeat(2) { ses.adjustStreamVolume(AudioManager.STREAM_MUSIC, yon, AudioManager.FLAG_SHOW_UI) }
                if (k.yukari) "Sesi açtım." else "Sesi kıstım."
            }
            is Komut.Zil -> zil(k)
            is Komut.Medya -> medya(k.ne)
            is Komut.Cal -> cal(k.ne)
            Komut.Pil -> pil()
            is Komut.NumaraAra -> { cevir(k.numara); "Numarayı yazdım, yeşil tuşa basman yeter." }
            is Komut.KisiAra -> kisi(k.ad)
            is Komut.Uygulama -> uygulama(k)
            is Komut.Ayar -> { git(Intent(SAYFA.getValue(k.sayfa))); "Ayarları açtım." }
            Komut.KameraAc -> { git(Intent(MediaStore.INTENT_ACTION_STILL_IMAGE_CAMERA)); "Kamerayı açtım." }
            is Komut.Olmaz -> k.neden
            is Komut.DersKaydet -> DersKaydi.basla(ctx, k.ad) ?: ("${k.ad.ifEmpty { "Ders" }.let { if (it == "Ders") "Dersi" else "$it dersini" }} kaydediyorum, ekranı kapatabilirsin. Bitince \"dersi bitir\" de." + izinHatirlat())
            Komut.DersBitir -> if (DersKaydi.suren.value == null) null else { DersKaydi.bitir(ctx); "Kaydı bitirdim, PC'ye gönderiyorum. Notu hazır olunca haber gelecek." }
            is Komut.Bak, is Komut.Pilot, is Komut.Mesaj, is Komut.MesajKisi -> null // MainViewModel yapar
        }
    } catch (_: ActivityNotFoundException) {
        "Telefonda bunu yapacak bir uygulama bulamadım."
    } catch (_: SecurityException) {
        "Telefon buna izin vermedi."
    }

    /** İlk kayıtta bir kez. */
    private fun izinHatirlat(): String {
        val p = ctx.getSharedPreferences("jarvis", Context.MODE_PRIVATE)
        if (p.getBoolean("ders_izin", false)) return ""
        p.edit().putBoolean("ders_izin", true).apply()
        return " Hocandan izin aldığından emin ol."
    }

    private fun git(i: Intent) = ctx.startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))

    private fun fener(ac: Boolean): String {
        val kam = ctx.getSystemService(Context.CAMERA_SERVICE) as CameraManager
        return try {
            val id = kam.cameraIdList.firstOrNull { kam.getCameraCharacteristics(it).get(CameraCharacteristics.FLASH_INFO_AVAILABLE) == true }
                ?: return "Bu telefonda fener yok."
            kam.setTorchMode(id, ac)
            if (ac) "Feneri açtım." else "Feneri kapattım."
        } catch (_: Exception) {
            "Kamera meşgul, feneri değiştiremedim."
        }
    }

    private fun alarmKur(h: Int, dk: Int, etiket: String, gunler: List<Int> = emptyList()) = git(
        Intent(AlarmClock.ACTION_SET_ALARM).putExtra(AlarmClock.EXTRA_HOUR, h).putExtra(AlarmClock.EXTRA_MINUTES, dk)
            .putExtra(AlarmClock.EXTRA_SKIP_UI, true).apply {
                if (etiket.isNotEmpty()) putExtra(AlarmClock.EXTRA_MESSAGE, etiket.take(100))
                if (gunler.isNotEmpty()) putExtra(AlarmClock.EXTRA_DAYS, ArrayList(gunler))
            },
    )

    private fun alarm(k: Komut.Alarm): String {
        val c = Calendar.getInstance()
        val bugunGecti = k.saat * 60 + k.dakika <= c.get(Calendar.HOUR_OF_DAY) * 60 + c.get(Calendar.MINUTE)
        if (k.yarin && !bugunGecti) return "Saat uygulaması yalnız önümüzdeki 24 saate alarm alıyor, ${s(k.saat, k.dakika)} bugün çalardı. Bugün o saat geçince yeniden söyle."
        alarmKur(k.saat, k.dakika, k.etiket, k.gunler)
        val ne = when { k.gunler.size == 7 -> "Her gün "; k.gunler.size == 5 -> "Hafta içi "; k.gunler.size == 2 -> "Hafta sonu "; bugunGecti -> "Yarın "; else -> "Bugün " }
        return "$ne${s(k.saat, k.dakika)} alarmını kurdum."
    }

    private fun s(h: Int, dk: Int) = "%02d:%02d".format(h, dk)

    private fun zamanlayici(k: Komut.Zamanlayici): String = try {
        git(Intent(AlarmClock.ACTION_SET_TIMER).putExtra(AlarmClock.EXTRA_LENGTH, k.saniye).putExtra(AlarmClock.EXTRA_SKIP_UI, true)
            .apply { if (k.etiket.isNotEmpty()) putExtra(AlarmClock.EXTRA_MESSAGE, k.etiket) })
        "${sureSoz(k.saniye)} zamanlayıcı kurdum."
    } catch (e: ActivityNotFoundException) {
        // Samsung'un saati başka uygulamadan zamanlayıcı almıyor: yerine alarm, saatini söyleyerek (tam dakikaya, asla erken değil)
        if (k.saniye < 60) throw e
        val at = Calendar.getInstance().apply { add(Calendar.SECOND, k.saniye + 59) }
        alarmKur(at.get(Calendar.HOUR_OF_DAY), at.get(Calendar.MINUTE), k.etiket)
        "Saat uygulaması zamanlayıcı almıyor, yerine ${s(at.get(Calendar.HOUR_OF_DAY), at.get(Calendar.MINUTE))} alarmını kurdum."
    }

    private fun sureSoz(n: Int) = listOf(n / 3600 to "saat", n / 60 % 60 to "dakika", n % 60 to "saniye").filter { it.first > 0 }.joinToString(" ") { "${it.first} ${it.second}" }

    private fun sesAyarla(yuzde: Int): String {
        val en = ses.getStreamMaxVolume(AudioManager.STREAM_MUSIC)
        ses.setStreamVolume(AudioManager.STREAM_MUSIC, (yuzde * en / 100.0).roundToInt().coerceAtLeast(if (yuzde > 0) 1 else 0), AudioManager.FLAG_SHOW_UI)
        return if (yuzde == 0) "Medya sesini kapattım." else "Medya sesi yüzde $yuzde."
    }

    private fun zil(k: Komut.Zil): String {
        if (k.sessiz) {
            try { ses.ringerMode = AudioManager.RINGER_MODE_SILENT; return "Telefonu sessize aldım." } catch (_: SecurityException) {}
            ses.ringerMode = AudioManager.RINGER_MODE_VIBRATE
            return "Tam sessiz için Android ayrı izin istiyor, titreşime aldım."
        }
        ses.ringerMode = if (k.titresim) AudioManager.RINGER_MODE_VIBRATE else AudioManager.RINGER_MODE_NORMAL
        return if (k.titresim) "Titreşime aldım." else "Zil sesini açtım."
    }

    /** Müzik uygulaması tuşu yok sayabilir: 1,5 sn sonra gerçekte ne olduğunu söyle. */
    private suspend fun medya(ne: String): String {
        if (ne == "dur" && !ses.isMusicActive) return "Şu an bir şey çalmıyor."
        val kod = when (ne) { "dur" -> KeyEvent.KEYCODE_MEDIA_PAUSE; "sonraki" -> KeyEvent.KEYCODE_MEDIA_NEXT; "onceki" -> KeyEvent.KEYCODE_MEDIA_PREVIOUS; else -> KeyEvent.KEYCODE_MEDIA_PLAY }
        ses.dispatchMediaKeyEvent(KeyEvent(KeyEvent.ACTION_DOWN, kod))
        ses.dispatchMediaKeyEvent(KeyEvent(KeyEvent.ACTION_UP, kod))
        delay(1500)
        if (ne == "dur") return if (ses.isMusicActive) "Hâlâ çalıyor, uygulamasından durdurman gerek." else "Durdurdum."
        return if (!ses.isMusicActive) "Bir şey çalmaya başlamadı. Önce müzik uygulamanı aç." else when (ne) { "sonraki" -> "Sonrakine geçtim."; "onceki" -> "Öncekine döndüm."; else -> "Çalıyor." }
    }

    private fun cal(ne: String): String {
        val ara = Intent(MediaStore.INTENT_ACTION_MEDIA_PLAY_FROM_SEARCH).putExtra(SearchManager.QUERY, ne).putExtra(MediaStore.EXTRA_MEDIA_FOCUS, "vnd.android.cursor.item/*")
        val spotify = ctx.packageManager.getLaunchIntentForPackage("com.spotify.music") != null
        return try {
            git(if (spotify) ara.setPackage("com.spotify.music") else ara)
            "$ne açılıyor."
        } catch (_: ActivityNotFoundException) {
            git(Intent(Intent.ACTION_VIEW, Uri.parse("https://www.youtube.com/results?search_query=${Uri.encode(ne)}")))
            "YouTube'da $ne sonuçlarını açtım."
        }
    }

    private fun pil(): String {
        val b = ctx.getSystemService(Context.BATTERY_SERVICE) as BatteryManager
        return "Telefonun şarjı yüzde ${b.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)}${if (b.isCharging) ", şarj oluyor" else ""}."
    }

    /** Arama ekranı numarayla açılır; aramayı Deniz başlatır. */
    private fun cevir(no: String) = git(Intent(Intent.ACTION_DIAL, Uri.fromParts("tel", no, null)))

    /** Rehber yalnız telefonda okunur, hiçbir yere gönderilmez. Kişi yoksa null: "ışığı ara" gibi cümle PC'ye gider. */
    private suspend fun kisi(ad: String): String? = withContext(Dispatchers.IO) {
        if (!rehberIzni()) return@withContext null
        val kisiler = LinkedHashMap<String, String>()
        ctx.contentResolver.query(Phone.CONTENT_URI, arrayOf(Phone.DISPLAY_NAME, Phone.NUMBER), null, null, "${Phone.IS_SUPER_PRIMARY} DESC")?.use {
            while (it.moveToNext()) kisiler.putIfAbsent(it.getString(0) ?: continue, it.getString(1) ?: continue)
        }
        for (a in Komutlar.adaylar(ad).map(::kat)) {
            val es = kisiler.keys.filter { kat(it) == a }.ifEmpty { kisiler.keys.filter { kat(it).startsWith("$a ") } }.ifEmpty { kisiler.keys.filter { kat(it).endsWith(" $a") } }
            if (es.size == 1) { cevir(kisiler.getValue(es[0])); return@withContext "${es[0]} hazır, yeşil tuşa basman yeter." }
            if (es.size > 1) return@withContext "Rehberde birden çok kişi var: ${es.take(4).joinToString(", ")}. Hangisi?"
        }
        null
    }

    /**
     * Ad → uluslararası numara. WhatsApp'ın rehbere eklediği kayıtlar varsa yalnız onlar (WhatsApp'ı olmayan "Ali" araya girmesin),
     * yoksa bütün rehber. Yalnız telefonda okunur, hiçbir yere gönderilmez.
     */
    suspend fun mesajKisileri(): Map<String, String> = withContext(Dispatchers.IO) {
        val wp = LinkedHashMap<String, String>()
        val hepsi = LinkedHashMap<String, String>()
        ctx.contentResolver.query(Data.CONTENT_URI, arrayOf(Data.DISPLAY_NAME, Data.DATA1), "${Data.MIMETYPE}=?", arrayOf("vnd.android.cursor.item/vnd.com.whatsapp.profile"), null)?.use {
            while (it.moveToNext()) {
                val no = (it.getString(1) ?: continue).takeIf { j -> j.endsWith("@s.whatsapp.net") }?.substringBefore('@')?.takeIf { n -> n.all(Char::isDigit) } ?: continue
                wp.putIfAbsent(it.getString(0) ?: continue, no)
            }
        }
        ctx.contentResolver.query(Phone.CONTENT_URI, arrayOf(Phone.DISPLAY_NAME, Phone.NORMALIZED_NUMBER, Phone.NUMBER), null, null, "${Phone.IS_SUPER_PRIMARY} DESC")?.use {
            while (it.moveToNext()) hepsi.putIfAbsent(it.getString(0) ?: continue, Mesaj.numara(it.getString(1) ?: it.getString(2) ?: continue) ?: continue)
        }
        wp.ifEmpty { hepsi }
    }

    /** WhatsApp sohbetini yazı hazır açar; göndermez. */
    fun whatsappAc(no: String, metin: String): Boolean = try { git(whatsapp(no, metin)); true } catch (_: ActivityNotFoundException) { false }

    private fun uygulama(k: Komut.Uygulama): String? {
        val pm = ctx.packageManager
        val hepsi = pm.queryIntentActivities(Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER), 0)
            .map { it.loadLabel(pm).toString() to it.activityInfo.packageName }
        for (a in Komutlar.adaylar(k.ad).map(::kat)) {
            val (ad, id) = hepsi.firstOrNull { kat(it.first) == a } ?: hepsi.filter { kat(it.first).startsWith("$a ") }.minByOrNull { it.first.length } ?: continue
            git(pm.getLaunchIntentForPackage(id) ?: continue)
            return "$ad açılıyor."
        }
        return if (k.zorunlu) "Telefonda bu adda bir uygulama bulamadım." else null
    }

    companion object {
        fun whatsapp(no: String, metin: String): Intent = Intent(Intent.ACTION_VIEW, Uri.parse("whatsapp://send?phone=$no" + if (metin.isEmpty()) "" else "&text=${Uri.encode(metin)}")).setPackage("com.whatsapp")


        private val SAYFA = mapOf(
            "genel" to Settings.ACTION_SETTINGS, "wifi" to Settings.ACTION_WIFI_SETTINGS, "bluetooth" to Settings.ACTION_BLUETOOTH_SETTINGS,
            "ekran" to Settings.ACTION_DISPLAY_SETTINGS, "ses" to Settings.ACTION_SOUND_SETTINGS, "pil" to Intent.ACTION_POWER_USAGE_SUMMARY,
            "depolama" to Settings.ACTION_INTERNAL_STORAGE_SETTINGS, "uygulama" to Settings.ACTION_APPLICATION_SETTINGS,
            "konum" to Settings.ACTION_LOCATION_SOURCE_SETTINGS, "bildirim" to "android.settings.ALL_APPS_NOTIFICATION_SETTINGS",
        )
    }
}
