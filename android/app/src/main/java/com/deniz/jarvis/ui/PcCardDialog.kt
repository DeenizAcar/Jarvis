package com.deniz.jarvis.ui

import android.graphics.BitmapFactory
import android.util.Base64
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.DialogProperties
import androidx.compose.ui.window.SecureFlagPolicy
import com.deniz.jarvis.data.JarvisApi
import com.deniz.jarvis.data.PcCard
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

/** Bildirimde içerik yok. Resim yalnız eşleşmiş bağlantıdan gelir, galeriye/geçmişe yazılmaz. */
@Composable
fun PcCardDialog(api: JarvisApi, id: Long, close: () -> Unit) {
    var card by remember { mutableStateOf<PcCard?>(null) }
    var error by remember { mutableStateOf(false) }
    var photo by remember { mutableStateOf<androidx.compose.ui.graphics.ImageBitmap?>(null) }
    val browser = LocalUriHandler.current
    LaunchedEffect(id) {
        try {
            val result = api.pcCard(id)
            if (result.image.isNotEmpty()) photo = withContext(Dispatchers.Default) {
                val bytes = Base64.decode(result.image, Base64.DEFAULT)
                BitmapFactory.decodeByteArray(bytes, 0, bytes.size)?.asImageBitmap()
            }
            card = result
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            error = true
        }
    }
    AlertDialog(
        onDismissRequest = close,
        properties = DialogProperties(securePolicy = SecureFlagPolicy.SecureOn),
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                photo?.let { Image(it, "PC’den gelen görüntü", Modifier.fillMaxWidth()) }
                Text(card?.title ?: if (error) "Kart alınamadı. PC bağlantısını kontrol et veya yeniden gönder." else "Kart alınıyor…",
                    style = MaterialTheme.typography.titleLarge)
                card?.summary?.takeIf { it.isNotBlank() }?.let { Text(it) }
            }
        },
        dismissButton = {
            card?.link?.takeIf { it.startsWith("https://") }?.let { link ->
                TextButton(onClick = { runCatching { browser.openUri(link) } }) { Text("Kaynağı aç") }
            }
        },
        confirmButton = { TextButton(onClick = close) { Text("Kapat") } }
    )
}
