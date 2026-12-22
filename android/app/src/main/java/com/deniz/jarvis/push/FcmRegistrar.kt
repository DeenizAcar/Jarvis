package com.deniz.jarvis.push

import com.deniz.jarvis.BuildConfig
import com.deniz.jarvis.data.JarvisApi
import com.deniz.jarvis.data.Settings
import com.google.firebase.messaging.FirebaseMessaging
import kotlin.coroutines.resume
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withTimeoutOrNull

object FcmRegistrar {
    /**
     * FCM token'ını alır, değiştiyse PC'ye bildirir. Kullanıcıya gösterilecek durumu döndürür.
     * renew: PC kaydı silmiş (Google "bu token geçersiz" dedi). Eski token atılıp yenisi alınır; yoksa telefon
     * "zaten gönderdim" deyip bir daha kaydolmuyordu (22 Ara: 5 günde 25 okul bildirimi böyle kayboldu).
     */
    suspend fun sync(settings: Settings, api: JarvisApi, force: Boolean = false, renew: Boolean = false): String {
        if (!BuildConfig.HAS_FIREBASE) return "Firebase henüz eklenmedi (google-services.json yok)."
        if (settings.token == null) return "Bildirimler için önce eşleştir."
        if (renew) {
            settings.sentFcmToken = null
            withTimeoutOrNull(15_000) { dropToken() }
        }
        val result = withTimeoutOrNull(30_000) { fetchToken() }
            ?: return "FCM token'ı alınamadı: 30 sn içinde cevap gelmedi."
        val token = result.getOrElse { e ->
            return "FCM token'ı alınamadı: ${e.javaClass.simpleName}: ${e.message ?: e.cause?.message}"
        }
        if (force || token != settings.sentFcmToken) {
            api.registerFcm(token)
            settings.sentFcmToken = token
        }
        return "Bildirimler hazır."
    }

    private suspend fun dropToken(): Unit = suspendCancellableCoroutine { cont ->
        FirebaseMessaging.getInstance().deleteToken().addOnCompleteListener { cont.resume(Unit) }
    }

    private suspend fun fetchToken(): Result<String> = suspendCancellableCoroutine { cont ->
        FirebaseMessaging.getInstance().token
            .addOnSuccessListener { cont.resume(Result.success(it)) }
            .addOnFailureListener { cont.resume(Result.failure(it)) }
    }
}
