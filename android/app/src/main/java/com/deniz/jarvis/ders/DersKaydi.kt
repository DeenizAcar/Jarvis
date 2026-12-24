package com.deniz.jarvis.ders

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.content.pm.ServiceInfo
import android.media.MediaRecorder
import android.os.Build
import android.os.IBinder
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat
import androidx.core.content.ContextCompat
import com.deniz.jarvis.JarvisApp
import com.deniz.jarvis.MainActivity
import com.deniz.jarvis.R
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

/**
 * Ders kaydı: ekran kapalıyken de sürer, bildirimi hep görünür, oradan bitirilir.
 * Dosya ADTS (.aac): telefon kapansa bile o ana kadarki kısım okunur. Kayıt bitince [DersKutusu] PC'ye yollar.
 */
class DersKaydi : Service() {
    private var kayitci: MediaRecorder? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == BITIR) { bitir(); return START_NOT_STICKY }
        val ad = intent?.getStringExtra(AD) ?: ""
        val bas = System.currentTimeMillis()
        // startForegroundService'ten sonra bildirim ZORUNLU: önce o, sonra mikrofon
        val tur = if (Build.VERSION.SDK_INT >= 30) ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE else 0
        try {
            ServiceCompat.startForeground(this, BILDIRIM, bildirim(ad, bas), tur)
        } catch (_: Exception) { // Android arka plandan mikrofona izin vermedi
            _suren.value = null; stopSelf(); return START_NOT_STICKY
        }
        if (kayitci != null) return START_NOT_STICKY
        val d = DersKutusu.yeni(this, ad, bas)
        @Suppress("DEPRECATION")
        val r = if (Build.VERSION.SDK_INT >= 31) MediaRecorder(this) else MediaRecorder()
        try {
            r.setAudioSource(MediaRecorder.AudioSource.MIC)
            r.setOutputFormat(MediaRecorder.OutputFormat.AAC_ADTS)
            r.setAudioEncoder(MediaRecorder.AudioEncoder.AAC)
            r.setAudioSamplingRate(16_000)
            r.setAudioChannels(1)
            r.setAudioEncodingBitRate(DersKutusu.BIT)
            r.setOutputFile(d.ses.absolutePath)
            r.setMaxDuration(EN_UZUN_MS) // unutulan kayıt
            r.setOnInfoListener { _, ne, _ -> if (ne == MediaRecorder.MEDIA_RECORDER_INFO_MAX_DURATION_REACHED) bitir() }
            r.setOnErrorListener { _, _, _ -> bitir() }
            r.prepare()
            r.start()
            kayitci = r
            _suren.value = Suren(d.id, ad, bas)
        } catch (_: Exception) {
            runCatching { r.release() }
            DersKutusu.sil(d)
            _suren.value = null
            hata = "Mikrofon açılamadı, ders kaydı başlamadı."
            kapan()
        }
        return START_NOT_STICKY
    }

    private fun bitir() {
        val r = kayitci
        kayitci = null
        if (r != null) {
            runCatching { r.stop() }
            runCatching { r.release() }
        }
        _suren.value = null
        kapan()
        DersKutusu.yolla(application as JarvisApp)
    }

    private fun kapan() { ServiceCompat.stopForeground(this, ServiceCompat.STOP_FOREGROUND_REMOVE); stopSelf() }

    override fun onDestroy() { if (kayitci != null) bitir(); super.onDestroy() }

    private fun bildirim(ad: String, bas: Long) = NotificationCompat.Builder(this, KANAL)
        .setSmallIcon(R.drawable.ic_notification)
        .setContentTitle(if (ad.isBlank()) "Ders kaydediliyor" else "$ad dersi kaydediliyor")
        .setContentText("Bitince Bitir'e dokun; notu PC hazırlar.")
        .setWhen(bas).setUsesChronometer(true).setOngoing(true).setSilent(true)
        .setForegroundServiceBehavior(NotificationCompat.FOREGROUND_SERVICE_IMMEDIATE)
        .setContentIntent(PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP), PendingIntent.FLAG_IMMUTABLE))
        .addAction(0, "Bitir", PendingIntent.getService(this, 1, Intent(this, DersKaydi::class.java).setAction(BITIR), PendingIntent.FLAG_IMMUTABLE))
        .build()

    data class Suren(val id: String, val ad: String, val baslangic: Long)

    companion object {
        private const val BITIR = "bitir"
        private const val AD = "ad"
        private const val KANAL = "ders"
        private const val BILDIRIM = 4242
        private const val EN_UZUN_MS = 4 * 60 * 60 * 1000

        private val _suren = MutableStateFlow<Suren?>(null)
        val suren: StateFlow<Suren?> = _suren
        var hata: String? = null
            private set

        /** Uygulama ekrandayken çağrılır. null = başladı, yoksa neden başlamadığı. */
        fun basla(ctx: Context, ad: String): String? {
            if (_suren.value != null) return "Zaten kaydediyorum. Bitince \"dersi bitir\" de."
            if (ContextCompat.checkSelfPermission(ctx, Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED)
                return "Mikrofon izni yok. Jarvis ekranındaki mikrofon düğmesine bir kez basıp izin ver, sonra yeniden söyle."
            hata = null
            ctx.getSystemService(NotificationManager::class.java)
                .createNotificationChannel(NotificationChannel(KANAL, "Ders kaydı", NotificationManager.IMPORTANCE_LOW))
            return try {
                ContextCompat.startForegroundService(ctx, Intent(ctx, DersKaydi::class.java).putExtra(AD, ad))
                null
            } catch (_: Exception) { "Android kaydı başlatmama izin vermedi. Jarvis ekrandayken yeniden dene." }
        }

        fun bitir(ctx: Context) { ctx.startService(Intent(ctx, DersKaydi::class.java).setAction(BITIR)) }
    }
}
