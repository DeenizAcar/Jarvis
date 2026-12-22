package com.deniz.jarvis.push

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import androidx.core.app.NotificationManagerCompat
import com.deniz.jarvis.JarvisApp
import com.deniz.jarvis.Notifications
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull

/**
 * Bildirim düğmeleri: ajan onayı (Evet/Hayır) ve paylaşım İptal.
 * Dışa kapalı (exported=false). Eskiden bunlar dışa açık MainActivity'ye intent ile gidiyordu: telefondaki
 * herhangi bir uygulama aynı intent'i yollayıp ajanın riskli adımını onaylayabilirdi (22 Ara denetimi).
 */
class NotificationActionReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val app = context.applicationContext as JarvisApp
        val notifId = intent.getIntExtra(EXTRA_NOTIF, -1)
        if (notifId >= 0) NotificationManagerCompat.from(context).cancel(notifId)
        val id = intent.getStringExtra(EXTRA_ID)
        val pending = goAsync()
        CoroutineScope(Dispatchers.IO).launch {
            try {
                val result = withTimeoutOrNull(9_000) {
                    runCatching {
                        when (intent.action) {
                            AGENT_CONFIRM -> app.api.agentConfirm(id, intent.getBooleanExtra(EXTRA_YES, false)).message
                            PUBLISH_CANCEL -> app.api.publishCancel(id).message
                            else -> return@runCatching null
                        }
                    }
                }
                val text = when {
                    result == null -> "PC zamanında cevap vermedi."
                    result.isFailure -> "PC'ye ulaşmadı: ${result.exceptionOrNull()?.message}"
                    else -> result.getOrNull() ?: return@launch
                }
                val failed = result == null || result.isFailure
                val hint = if (!failed) "" else if (intent.action == AGENT_CONFIRM) " PC'de \"evet\" ya da \"hayır\" de."
                else " \"Paylaşımı iptal et\" demeyi dene."
                Notifications.show(context, "sistem", "Jarvis", text + hint)
            } finally {
                pending.finish()
            }
        }
    }

    companion object {
        const val AGENT_CONFIRM = "com.deniz.jarvis.AGENT_CONFIRM"
        const val PUBLISH_CANCEL = "com.deniz.jarvis.PUBLISH_CANCEL"
        const val EXTRA_ID = "id"
        const val EXTRA_YES = "yes"
        const val EXTRA_NOTIF = "notif_id"
    }
}
