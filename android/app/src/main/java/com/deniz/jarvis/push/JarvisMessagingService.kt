package com.deniz.jarvis.push

import com.deniz.jarvis.JarvisApp
import com.deniz.jarvis.Notifications
import com.deniz.jarvis.data.CalendarSync
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeoutOrNull
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch

class JarvisMessagingService : FirebaseMessagingService() {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    override fun onNewToken(token: String) {
        val app = application as JarvisApp
        scope.launch { runCatching { FcmRegistrar.sync(app.settings, app.api) } }
    }

    /** Uygulama açıkken gelen bildirimi kendimiz gösteririz; arka plandayken sistem gösterir. */
    override fun onMessageReceived(message: RemoteMessage) {
        // Görünmez istek: PC takvimi istiyor (ör. sabah özetinden önce). Bu metot zaten arka plan
        // iş parçacığında çalışır; FCM ~20 sn tanır.
        if (message.notification == null && message.data["action"] == "calendar_sync") {
            val app = application as JarvisApp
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

    override fun onDestroy() {
        scope.cancel()
        super.onDestroy()
    }
}
