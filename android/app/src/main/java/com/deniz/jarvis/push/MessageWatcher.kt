package com.deniz.jarvis.push

import android.app.Notification
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import android.speech.tts.TextToSpeech
import android.util.Log
import com.deniz.jarvis.JarvisApp
import java.util.Locale
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch

/**
 * "Güzin acil": WhatsApp'ta izlenen kişiden (PC'nin /api/status → watch listesi) mesaj bildirimi gelince
 * PC'ye SADECE gönderen adını yollar. Mesaj içeriği okunmaz, gönderilmez, saklanmaz.
 * PC duyuruyu kendisi yapamadıysa (kilitli/kapalı) telefon Android TTS ile "Güzin yazdı" der.
 * Bildirim telefonda açılır/kaldırılırsa PC'ye "bakıldı" denir (WhatsApp Web açılmasın).
 * İzin: Ayarlar → Bildirim erişimi → Jarvis (uygulamadaki Ayarlar ekranından açılır).
 */
class MessageWatcher : NotificationListenerService() {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private var tts: TextToSpeech? = null

    private fun watched(sbn: StatusBarNotification): String? {
        if (sbn.packageName !in WHATSAPP) return null
        val n = sbn.notification
        if (n.flags and Notification.FLAG_GROUP_SUMMARY != 0) return null
        val title = n.extras.getCharSequence(Notification.EXTRA_TITLE)?.toString() ?: return null
        val names = (application as JarvisApp).settings.watchNames
        val t = title.lowercase(TR)
        return title.takeIf { names.any { name -> t.contains(name.lowercase(TR)) } }
    }

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        val sender = watched(sbn) ?: return
        val app = application as JarvisApp
        scope.launch {
            val spokenOnPc = runCatching { app.api.watchMessage(sender) }
                .onFailure { Log.w(TAG, "PC'ye ulaşılamadı: ${it.message}") }
                .getOrNull()
            when {
                // PC'nin tekrar susturması (cooldown) burada yok: art arda mesajlarda telefon durmadan konuşuyordu
                spokenOnPc == null -> if (firstInAWhile(sender)) {
                    say(sender.substringBefore(":").substringBefore("(").trim() + " yazdı.")
                }
                spokenOnPc.alert && spokenOnPc.spokenOn == "phone" -> say(spokenOnPc.text ?: "$sender yazdı.")
            }
        }
    }

    private val lastSaid = java.util.concurrent.ConcurrentHashMap<String, Long>()

    private fun firstInAWhile(sender: String): Boolean {
        val now = android.os.SystemClock.elapsedRealtime()
        val last = lastSaid[sender]
        if (last != null && now - last < LOCAL_COOLDOWN_MS) return false
        lastSaid[sender] = now
        return true
    }

    override fun onNotificationRemoved(sbn: StatusBarNotification) {
        val sender = watched(sbn) ?: return
        val app = application as JarvisApp
        scope.launch { runCatching { app.api.watchSeen(sender) } }
    }

    private fun say(text: String) {
        val existing = tts
        if (existing != null) {
            existing.speak(text, TextToSpeech.QUEUE_ADD, null, "watch")
            return
        }
        var created: TextToSpeech? = null
        created = TextToSpeech(applicationContext) { status ->
            if (status == TextToSpeech.SUCCESS) {
                created?.language = TR
                created?.speak(text, TextToSpeech.QUEUE_ADD, null, "watch")
            }
        }
        tts = created
    }

    override fun onListenerDisconnected() {
        tts?.shutdown()
        tts = null
    }

    override fun onDestroy() {
        scope.cancel()
        tts?.shutdown()
        super.onDestroy()
    }

    companion object {
        private const val TAG = "MessageWatcher"
        private const val LOCAL_COOLDOWN_MS = 5L * 60 * 1000
        private val TR = Locale.forLanguageTag("tr-TR")
        private val WHATSAPP = setOf("com.whatsapp", "com.whatsapp.w4b")
    }
}
