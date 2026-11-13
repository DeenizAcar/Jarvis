package com.deniz.jarvis.push

import com.deniz.jarvis.JarvisApp
import com.deniz.jarvis.Notifications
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
        val title = message.notification?.title ?: message.data["title"] ?: "Jarvis"
        val body = message.notification?.body ?: message.data["body"] ?: return
        Notifications.show(this, message.data["channel"], title, body, message.data["action"])
    }

    override fun onDestroy() {
        scope.cancel()
        super.onDestroy()
    }
}
