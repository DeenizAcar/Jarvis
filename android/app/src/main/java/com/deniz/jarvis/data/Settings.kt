package com.deniz.jarvis.data

import android.content.Context
import android.os.Build
import androidx.core.content.edit
import com.deniz.jarvis.BuildConfig

class Settings(context: Context) {
    private val prefs = context.getSharedPreferences("jarvis", Context.MODE_PRIVATE)

    var serverUrl: String
        get() = prefs.getString("server_url", null) ?: BuildConfig.DEFAULT_SERVER_URL
        set(value) = prefs.edit { putString("server_url", value.trim().trimEnd('/')) }

    /** Eşleştirme token'ı: Keystore ile şifreli saklanır, düz metin hiç yazılmaz. */
    var token: String?
        get() = prefs.getString("token_enc", null)?.let(SecureStore::decrypt)
        set(value) = prefs.edit {
            if (value == null) remove("token_enc") else putString("token_enc", SecureStore.encrypt(value))
        }

    /** PC'ye en son bildirilen FCM token'ı (değişince yeniden gönderilir). */
    var sentFcmToken: String?
        get() = prefs.getString("sent_fcm_token", null)
        set(value) = prefs.edit {
            if (value == null) remove("sent_fcm_token") else putString("sent_fcm_token", value)
        }

    val deviceName: String
        get() = "${Build.MANUFACTURER} ${Build.MODEL}".trim()
}
