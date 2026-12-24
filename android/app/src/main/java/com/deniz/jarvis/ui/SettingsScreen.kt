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

        Section("Pilot (telefonu Jarvis kullansın)") {
            Text(
                if (vm.pilotAcik) "Açık. Örnek: \"telefonda ayarlardan koyu modu aç\". Göndermeden, satın almadan, silmeden ya da aramadan önce sorar; " +
                    "banka, ödeme, şifre ve e-Devlet ekranlarına girmez. İş sırasında ekrandaki yazılar PC'ndeki Claude'a gider."
                else "Kapalı. Açmak için: Erişilebilirlik → Yüklü uygulamalar → Jarvis Pilot → Aç.\n\n\"Kısıtlı ayar\" derse: " +
                    "Ayarlar → Uygulamalar → Jarvis → sağ üst ⋮ → Kısıtlı ayarlara izin ver, sonra yeniden dene.\n\n" +
                    "Bazı banka uygulamaları bu izin açıkken uyarı verebilir ya da açılmayabilir; öyle olursa buradan kapat.",
            )
            OutlinedButton(onClick = {
                if (vm.pilotAcik) vm.pilotKapat() else context.startActivity(android.content.Intent(android.provider.Settings.ACTION_ACCESSIBILITY_SETTINGS))
            }) { Text(if (vm.pilotAcik) "Pilot'u kapat" else "Erişilebilirlik ayarını aç") }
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
