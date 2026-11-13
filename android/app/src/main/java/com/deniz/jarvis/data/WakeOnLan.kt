package com.deniz.jarvis.data

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext

/**
 * PC'yi uyandırır (Wake-on-LAN): ev ağına UDP yayınıyla "sihirli paket" yollar.
 * Sadece telefon PC ile aynı Wi-Fi'deyken işe yarar (dışarıdan uyandırma: röle modu, Aşama 8).
 * MAC ve yayın adresi PC açıkken /api/status'tan alınıp saklanır.
 */
object WakeOnLan {
    /** Gönderildiyse null, yoksa hata metni. */
    suspend fun send(context: Context, mac: String, broadcast: String): String? = withContext(Dispatchers.IO) {
        val bytes = runCatching { mac.split(":", "-").map { it.toInt(16).toByte() } }.getOrNull()
        if (bytes == null || bytes.size != 6) return@withContext "PC'nin ağ kartı adresi geçersiz."
        val cm = context.getSystemService(ConnectivityManager::class.java)
        // Tailscale VPN açıkken paket yanlış arayüze gitmesin: soketi Wi-Fi ağına bağla.
        val wifi = cm.allNetworks.firstOrNull {
            val caps = cm.getNetworkCapabilities(it)
            caps != null && caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) &&
                !caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN)
        } ?: return@withContext "Telefon Wi-Fi'ye bağlı değil; PC'yi sadece ev ağından uyandırabilirim."
        val payload = ByteArray(6) { 0xFF.toByte() } + ByteArray(16 * 6) { bytes[it % 6] }
        try {
            DatagramSocket().use { socket ->
                wifi.bindSocket(socket)
                socket.broadcast = true
                repeat(3) {
                    for (host in listOf(broadcast, "255.255.255.255")) {
                        socket.send(DatagramPacket(payload, payload.size, InetAddress.getByName(host), 9))
                    }
                    delay(150)
                }
            }
            null
        } catch (e: Exception) {
            "Paket gönderilemedi: ${e.message}"
        }
    }
}
