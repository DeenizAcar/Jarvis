package com.deniz.jarvis.push

import com.deniz.jarvis.JarvisApp
import com.deniz.jarvis.Notifications
import com.deniz.jarvis.data.CalendarSync
import com.deniz.jarvis.data.TakvimSil
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeoutOrNull
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage

class JarvisMessagingService : FirebaseMessagingService() {
    override fun onNewToken(token: String) {
        val app = application as JarvisApp
        // Bu metot arka plan iş parçacığında çalışır ve bitince servis kapanabilir: beklemeden dönülürse istek
        // yarıda kesiliyordu. PC kapalıysa SyncJob / uygulama açılışı yeniden dener.
        runBlocking { withTimeoutOrNull(15_000) { runCatching { FcmRegistrar.sync(app.settings, app.api) } } }
    }

    /** Uygulama açıkken gelen bildirimi kendimiz gösteririz; arka plandayken sistem gösterir. */
    override fun onMessageReceived(message: RemoteMessage) {
        // Görünmez istek: PC takvimi istiyor (ör. sabah özetinden önce). Bu metot zaten arka plan
        // iş parçacığında çalışır; FCM ~20 sn tanır.
        val is_ = message.data["action"]
        if (message.notification == null && is_ in setOf("calendar_sync", "calendar_delete", "calendar_undo")) {
            val app = application as JarvisApp
            // Takvimi yalnız eşleşmiş telefonda değiştir; PC sonucu yeniden gönderilen takvimden anlar
            if (app.settings.token != null) runCatching {
                if (is_ == "calendar_delete") TakvimSil.sil(this, message.data["ids"].orEmpty().split(",").mapNotNull { it.toLongOrNull() })
                if (is_ == "calendar_undo") TakvimSil.geri(this)
            }.onFailure { android.util.Log.w("Jarvis", "Takvim değiştirilemedi", it) }
            runBlocking {
                withTimeoutOrNull(15_000) {
                    runCatching { CalendarSync.sync(this@JarvisMessagingService, app.settings, app.api, force = true) }
                }
            }
            return
        }
        val title = message.notification?.title ?: message.data["title"] ?: "Jarvis"
        val body = message.notification?.body ?: message.data["body"] ?: return
        val extras = message.data.filterKeys { it == "message_id" || it == "publish_id" || it == "confirm_id" }
        Notifications.show(this, message.data["channel"], title, body, message.data["action"], extras)
    }
}
