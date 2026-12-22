package com.deniz.jarvis.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.deniz.jarvis.BuildConfig

@Composable
fun SettingsScreen(vm: MainViewModel) {
    val context = LocalContext.current
    var code by rememberSaveable { mutableStateOf("") }

    Column(
        Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Section("Eşleştirme") {
            if (vm.paired) {
                Text("✓ Bu telefon PC ile eşleşti. Token Android Keystore ile şifreli saklanıyor.")
                var askUnpair by rememberSaveable { mutableStateOf(false) }
                OutlinedButton(onClick = { askUnpair = true }) { Text("Eşleştirmeyi kaldır") }
                if (askUnpair) {
                    AlertDialog(
                        onDismissRequest = { askUnpair = false },
                        title = { Text("Eşleştirme kaldırılsın mı?") },
                        text = {
                            Text("Bu telefonun PC'ye giriş anahtarı silinecek ve sohbet listesi temizlenecek. " +
                                "Yeniden eşleşmek için PC'de jarvis-pair kodu gerekir.")
                        },
                        confirmButton = {
                            TextButton(onClick = { askUnpair = false; vm.unpair() }) { Text("Sil") }
                        },
                        dismissButton = { TextButton(onClick = { askUnpair = false }) { Text("Vazgeç") } },
                    )
                }
            } else {
                Text("PC'de şu komutu çalıştır ve çıkan 6 haneli kodu gir:")
                Text("cd C:\\GitHub\\Jarvis\\server\nuv run jarvis-pair", fontFamily = FontFamily.Monospace)
                OutlinedTextField(
                    value = code,
                    onValueChange = { code = it.filter(Char::isDigit).take(6) },
                    label = { Text("Kod") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                )
                Button(onClick = { vm.pair(code); code = "" }, enabled = code.length == 6) {
                    Text("Eşleştir")
                }
            }
            vm.pairStatus?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
        }

        Section("Bildirimler") {
            Text(
                if (vm.canNotify) "Bildirim izni: verildi"
                else "Bildirim izni: verilmedi. İzin olmadan ödev, not ve hatırlatma bildirimleri görünmez."
            )
            if (!vm.canNotify) {
                Button(onClick = {
                    context.startActivity(
                        android.content.Intent(android.provider.Settings.ACTION_APP_NOTIFICATION_SETTINGS)
                            .putExtra(android.provider.Settings.EXTRA_APP_PACKAGE, context.packageName)
                    )
                }) { Text("Bildirim iznini aç") }
            }
            Text(vm.pushStatus)
            if (vm.paired) {
                OutlinedButton(onClick = { vm.syncPush(force = true, renew = true) }) { Text("Bildirim kaydını yenile") }
            }
        }

        Section("Önemli mesajlar (Güzin acil)") {
            val granted = androidx.core.app.NotificationManagerCompat.getEnabledListenerPackages(context)
                .contains(context.packageName)
            Text(
                if (granted) "Bildirim erişimi: verildi. WhatsApp'ta ${vm.watchNames} yazınca haber veririm."
                else "WhatsApp'ta Güzin yazınca haber verebilmem için bildirim erişimi gerekiyor. " +
                    "Sadece gönderenin adına bakarım; mesajı okumam, kaydetmem."
            )
            if (!granted) {
                Button(onClick = {
                    context.startActivity(android.content.Intent(android.provider.Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS))
                }) { Text("Bildirim erişimini aç") }
            }
        }

        Section("PC adresi") {
            OutlinedTextField(
                value = vm.urlDraft,
                onValueChange = { vm.urlDraft = it },
                singleLine = true,
                isError = vm.urlError != null,
                supportingText = vm.urlError?.let { { Text(it) } },
                modifier = Modifier.fillMaxWidth(),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
            )
            Text(
                "Tailscale adresi. Varsayılan: ${BuildConfig.DEFAULT_SERVER_URL}",
                style = MaterialTheme.typography.bodySmall,
            )
            Button(
                onClick = { vm.saveServerUrl() },
                enabled = vm.urlDirty,
            ) { Text("Kaydet") }
        }

        Section("Uygulama") {
            Text("Sürüm ${BuildConfig.VERSION_NAME}")
            OutlinedButton(onClick = { vm.checkUpdate(announce = true) }) { Text("Güncellemeleri denetle") }
            vm.updateStatus?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
        }

        Text("Jarvis ${BuildConfig.VERSION_NAME}", style = MaterialTheme.typography.labelSmall)
    }
}

@Composable
private fun Section(title: String, content: @Composable ColumnScope.() -> Unit) {
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(title, style = MaterialTheme.typography.titleMedium)
            content()
        }
    }
}
