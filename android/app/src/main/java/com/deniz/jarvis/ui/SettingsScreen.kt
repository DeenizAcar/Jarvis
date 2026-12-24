package com.deniz.jarvis.ui

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.ui.Alignment
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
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
import androidx.compose.material3.LinearProgressIndicator
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.deniz.jarvis.BuildConfig
import com.deniz.jarvis.phone.Gemma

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
        Text("Ayarlar", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Light)
        ModVeRenk(vm)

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
                if (vm.pilotAcik) "Açık. Örnek: \"telefonda ayarlardan koyu modu aç\". Jarvis modunda göndermeden, satın almadan, silmeden ya da aramadan önce, Ultron modunda yalnız ödemeden önce sorar; " +
                    "banka, ödeme, şifre ve e-Devlet ekranlarına girmez. İş sırasında ekrandaki yazılar PC'ndeki Claude'a gider."
                else "Kapalı. Açmak için: Erişilebilirlik → Yüklü uygulamalar → Jarvis Pilot → Aç.\n\n\"Kısıtlı ayar\" derse: " +
                    "Ayarlar → Uygulamalar → Jarvis → sağ üst ⋮ → Kısıtlı ayarlara izin ver, sonra yeniden dene.\n\n" +
                    "Bazı banka uygulamaları bu izin açıkken uyarı verebilir ya da açılmayabilir; öyle olursa buradan kapat.",
            )
            OutlinedButton(onClick = {
                if (vm.pilotAcik) vm.pilotKapat() else context.startActivity(android.content.Intent(android.provider.Settings.ACTION_ACCESSIBILITY_SETTINGS))
            }) { Text(if (vm.pilotAcik) "Pilot'u kapat" else "Erişilebilirlik ayarını aç") }
        }

        InternetsizZeka(vm)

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

/** Gemma'nın tek seferlik indirmesi: PC'ye ulaşılamıyorken soruları telefon kendi cevaplar. */
@Composable
private fun InternetsizZeka(vm: MainViewModel) = Section("İnternetsiz yapay zekâ") {
    val d by vm.gemma.durum.collectAsStateWithLifecycle()
    var silSor by rememberSaveable { mutableStateOf(false) }
    var birakSor by rememberSaveable { mutableStateOf(false) }
    when (val x = d) {
        Gemma.Durum.Hazir -> {
            Text("Hazır. PC'ye ulaşılamayınca soruları telefon kendi cevaplar; yazdıkların telefondan çıkmaz. Haber, hava, ödev gibi güncel bilgileri göremez.")
            OutlinedButton(onClick = { silSor = true }) { Text("Modeli sil") }
        }
        is Gemma.Durum.Iniyor -> {
            Text(if (x.bekliyor) "Wi-Fi bekleniyor…" else "İniyor: yüzde ${(x.oran * 100).toInt()}. Uygulamayı kapatabilirsin, indirme sürer.")
            LinearProgressIndicator(progress = { x.oran }, modifier = Modifier.fillMaxWidth())
            OutlinedButton(onClick = { birakSor = true }) { Text("İndirmeyi durdur") }
        }
        Gemma.Durum.Denetleniyor -> Text("İnen dosya denetleniyor, bir dakika sürebilir…")
        else -> {
            Text("PC kapalıyken ya da internet yokken de soru sorabilmen için Google'ın Gemma modeli telefona iner. Bir kez, 2,5 GB, yalnız Wi-Fi'da. Cevapları PC'deki Claude kadar iyi değildir.")
            if (vm.gemma.azBellek) Text("Bu telefonun belleği az, yavaş çalışabilir.", color = MaterialTheme.colorScheme.error)
            if (x is Gemma.Durum.Hata) Text(x.neden, color = MaterialTheme.colorScheme.error)
            Button(onClick = { vm.gemma.indir() }) { Text("İndir (2,5 GB)") }
        }
    }
    if (silSor) AlertDialog(
        onDismissRequest = { silSor = false },
        title = { Text("İnternetsiz model silinsin mi?") },
        text = { Text("2,5 GB'lık Gemma dosyası telefondan silinecek. Yeniden istersen baştan inmesi gerekir.") },
        confirmButton = { TextButton(onClick = { silSor = false; vm.gemmaSil() }) { Text("Sil") } },
        dismissButton = { TextButton(onClick = { silSor = false }) { Text("Vazgeç") } },
    )
    if (birakSor) AlertDialog(
        onDismissRequest = { birakSor = false },
        title = { Text("İndirme durdurulsun mu?") },
        text = { Text("Şimdiye kadar inen kısım silinecek.") },
        confirmButton = { TextButton(onClick = { birakSor = false; vm.gemma.vazgec() }) { Text("Sil") } },
        dismissButton = { TextButton(onClick = { birakSor = false }) { Text("Vazgeç") } },
    )
}

// PC'deki modules/ultron.py RENKLER ile aynı adlar ve ana renkler
private val KURE_RENKLERI = listOf(
    "mavi" to "111,208,255", "kırmızı" to "255,84,66", "yeşil" to "96,240,170", "mor" to "190,140,255",
    "turuncu" to "255,170,80", "pembe" to "255,140,200", "beyaz" to "225,238,250",
)

/** Mod anahtarı ve küre rengi. İkisi de PC'de tutulur: HUD, masaüstü küresi ve telefon birlikte değişir. */
@Composable
private fun ModVeRenk(vm: MainViewModel) = Section("Mod ve renk") {
    val t = vm.tema
    val acik = vm.paired && !vm.modBekliyor
    val renkler = MaterialTheme.colorScheme
    Row(Modifier.fillMaxWidth().height(52.dp).cam(CircleShape).padding(5.dp), horizontalArrangement = Arrangement.spacedBy(5.dp)) {
        for (ultron in listOf(false, true)) {
            val secili = t.ultron == ultron
            val dolgu by animateColorAsState(if (secili) renkler.primary else Color.Transparent, tween(500), label = "mod")
            Box(
                Modifier.weight(1f).fillMaxHeight().clip(CircleShape).background(dolgu)
                    .selectable(secili, enabled = acik, role = Role.RadioButton) { vm.modSec(ultron) },
                contentAlignment = Alignment.Center,
            ) { Text(if (ultron) "Ultron" else "Jarvis", fontWeight = FontWeight.SemiBold, color = if (secili) renkler.onPrimary else renkler.onSurface) }
        }
    }
    Text(
        if (t.ultron) "Ultron yalnız ödemeden önce sorar. 30 dakika konuşmazsan Jarvis geri döner."
        else "Jarvis riskli işlerden önce sorar. Cümleye \"Ultron\" ya da \"Jarvis\" diye başlaman da modu değiştirir.",
        style = MaterialTheme.typography.bodySmall, color = renkler.onSurfaceVariant,
    )
    Row(Modifier.fillMaxWidth()) {
        KURE_RENKLERI.forEach { (ad, kod) ->
            val secili = t.renk == ad
            val renk = rgb(kod)
            val boy by animateDpAsState(if (secili) 30.dp else 24.dp, label = "renk")
            Box(
                Modifier.weight(1f).height(48.dp).clip(CircleShape)
                    .selectable(secili, enabled = acik, role = Role.RadioButton) { vm.renkSec(ad) }
                    .semantics { contentDescription = "Küre rengi: $ad" },
                contentAlignment = Alignment.Center,
            ) {
                if (secili) Box(Modifier.size(40.dp).border(2.dp, renk, CircleShape))
                Box(Modifier.size(boy).background(Brush.radialGradient(listOf(lerp(renk, Color.White, 0.5f), renk)), CircleShape))
            }
        }
    }
    if (t.ultron) Text("Ultron hep kırmızı; seçtiğin renk Jarvis'e dönünce görünür.", style = MaterialTheme.typography.bodySmall, color = renkler.onSurfaceVariant)
    val durum = if (!vm.paired) "Değiştirmek için önce PC ile eşleştir." else if (vm.modBekliyor) "Değişiyor…" else vm.modDurum
    durum?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
}

@Composable
private fun Section(title: String, content: @Composable ColumnScope.() -> Unit) {
    CamKart {
        Text(title, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.SemiBold)
        content()
    }
}
