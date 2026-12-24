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

    /** Takvimin PC'ye en son gönderildiği an (epoch ms). */
    var lastCalendarSync: Long
        get() = prefs.getLong("last_calendar_sync", 0L)
        set(value) = prefs.edit { putLong("last_calendar_sync", value) }

    /** PC'nin Ethernet MAC'i ve ev ağının yayın adresi (PC açıkken /api/status'tan; gizli değil). */
    var wolMac: String?
        get() = prefs.getString("wol_mac", null)
        set(value) = prefs.edit { putString("wol_mac", value) }

    var wolBroadcast: String?
        get() = prefs.getString("wol_broadcast", null)
        set(value) = prefs.edit { putString("wol_broadcast", value) }

    /** "Ali" iki kişiyse Deniz'in seçtiği hatırlanır: bir daha sorulmaz (aynı adaylar için). */
    fun mesajKisisi(adaylar: List<String>): String? = prefs.getString("mesaj:" + adaylar.sorted().joinToString("|"), null)?.takeIf { it in adaylar }
    fun mesajKisisi(adaylar: List<String>, secilen: String) = prefs.edit { putString("mesaj:" + adaylar.sorted().joinToString("|"), secilen) }

    /** Rehber izni bir kez sorulur ("annemi ara"); reddedilirse her aramada yeniden sorulmaz. */
    var rehberSoruldu: Boolean
        get() = prefs.getBoolean("rehber_soruldu", false)
        set(value) = prefs.edit { putBoolean("rehber_soruldu", value) }

    /** Kamera açıkken bekleyen soru. */
    var fotoSoru: String
        get() = prefs.getString("foto_soru", null) ?: ""
        set(value) = prefs.edit { putString("foto_soru", value) }

    val deviceName: String
        get() = "${Build.MANUFACTURER} ${Build.MODEL}".trim()
}
