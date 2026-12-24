package com.deniz.jarvis.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.deniz.jarvis.data.AttendanceDto
import java.time.Duration
import java.time.LocalDateTime

@Composable
fun PanelScreen(vm: MainViewModel) {
    LaunchedEffect(vm.paired) { vm.loadPanel() }
    val p = vm.panel

    LazyColumn(
        Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("Okul", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Light, modifier = Modifier.weight(1f))
                if (vm.panelLoading) CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp)
                OutlinedButton(onClick = { vm.loadPanel(refresh = true) }, enabled = vm.paired && !vm.panelLoading) {
                    Icon(Icons.Filled.Refresh, contentDescription = null)
                    Spacer(Modifier.width(6.dp))
                    Text("Şimdi kontrol et")
                }
            }
            vm.panelError?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
            if (!vm.paired) Text("Panel için önce Ayarlar'dan eşleştir.")
        }
        item {
            val suren by vm.dersSuren.collectAsStateWithLifecycle()
            val bekleyen by vm.dersBekleyen.collectAsStateWithLifecycle()
            val durum by vm.dersDurum.collectAsStateWithLifecycle()
            CamKart {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("Ders kaydı", style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                    OutlinedButton(onClick = { if (suren == null) vm.dersBasla() else vm.dersBitir() }) { Text(if (suren == null) "Dersi kaydet" else "Bitir") }
                }
                Text(
                    durum ?: "Ses PC'ne gider, orada yazıya dökülür. Özeti ve yapılacakları bildirimle gelir.",
                    style = MaterialTheme.typography.bodySmall,
                )
                if (bekleyen > 0) OutlinedButton(onClick = { vm.dersYolla() }) { Text("Bekleyen $bekleyen dersi şimdi gönder") }
            }
        }
        if (p == null) return@LazyColumn

        item {
            PanelCard("Takvim", p.calendar?.fetchedAt) {
                val c = p.calendar
                if (c == null) Text("Takvim henüz PC'ye gönderilmedi.")
                c?.days?.forEach { day ->
                    Text(day.label, fontWeight = FontWeight.SemiBold)
                    if (day.events.isEmpty()) Text("Boş", style = MaterialTheme.typography.bodySmall)
                    day.events.forEach { e ->
                        Row {
                            Text(e.time, Modifier.width(96.dp), style = MaterialTheme.typography.bodySmall)
                            Text(e.title + (if (e.location.isNotBlank()) " · ${e.location}" else ""),
                                 Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium)
                        }
                    }
                }
                vm.calendarStatus?.let { Text(it, style = MaterialTheme.typography.labelSmall) }
                TextButton(onClick = { vm.syncCalendar(force = true) }) { Text("Takvimi şimdi gönder") }
            }
        }

        item {
            val ok = p.obs.session == "ok"
            PanelCard("OBS oturumu", if (ok) p.obs.fetchedAt else null) {
                Text(if (ok) "✓ Açık. Notlar ve devamsızlık gün içinde kendiliğinden kontrol ediliyor."
                     else "Kapalı. Notları kontrol edebilmem için güvenlik kodunu gir.")
                if (!ok) Button(onClick = { vm.openObsLogin() }) { Text("Güvenlik kodunu gir") }
            }
        }

        item {
            val learn = p.learn
            PanelCard("Bekleyen ödev ve testler", learn?.fetchedAt) {
                when {
                    learn == null -> Text("IEULearn henüz kontrol edilmedi.")
                    learn.pending.isEmpty() -> Text("Bekleyen ödevin ya da açık testin yok.")
                    else -> learn.pending.forEach {
                        Column {
                            Text(it.title, fontWeight = FontWeight.SemiBold)
                            Text("${it.course} · ${it.kind}", style = MaterialTheme.typography.bodySmall)
                            Text("${it.dueText} · ${it.left}", style = MaterialTheme.typography.bodySmall,
                                 color = MaterialTheme.colorScheme.primary)
                        }
                    }
                }
            }
        }

        item {
            PanelCard("OBS notları", p.obs.fetchedAt) {
                val entered = p.obs.grades.filter { it.entered.isNotEmpty() || it.letter != null }
                if (p.obs.fetchedAt == null) Text("OBS henüz kontrol edilmedi.")
                else if (entered.isEmpty()) Text("Henüz not girilmemiş.")
                else entered.forEach { g ->
                    Text("${g.code} ${g.name}", fontWeight = FontWeight.SemiBold)
                    Text(g.entered.entries.joinToString("  ·  ") { "${it.key}: ${it.value}" } +
                         (g.letter?.let { "  ·  Harf: $it" } ?: ""), style = MaterialTheme.typography.bodySmall)
                }
            }
        }

        item {
            PanelCard("Son notlar (IEULearn)", p.learn?.fetchedAt) {
                val grades = p.learn?.recentGrades.orEmpty()
                if (grades.isEmpty()) Text("Not yok.")
                grades.forEach {
                    Row {
                        Text(it.title, Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium)
                        Text("${it.score}/${it.max ?: "?"}", fontWeight = FontWeight.SemiBold)
                    }
                }
            }
        }

        item {
            PanelCard("Devamsızlık (kullanılan / toplam hak)", p.obs.fetchedAt) {
                if (p.obs.attendance.isEmpty()) Text("OBS henüz kontrol edilmedi.")
                p.obs.attendance.forEach { AttendanceRow(it) }
            }
        }
    }

    if (vm.obsDialogOpen) ObsLoginDialog(vm)
}

/** Ders toplam hak üzerinden izlenir: teorik + uygulama birlikte (bazı hocalar toplu giriyor). */
@Composable
private fun AttendanceRow(a: AttendanceDto) {
    Column(Modifier.padding(vertical = 2.dp)) {
        Text("${a.code} ${a.name}", style = MaterialTheme.typography.bodyMedium)
        val used = a.totalAbsent ?: (a.theoryAbsent + a.practiceAbsent)
        val limit = a.totalLimit
        when {
            !a.required -> Text("Devam zorunluluğu yok", style = MaterialTheme.typography.bodySmall)
            limit == null || limit <= 0 -> Text("$used saat (sınır bilinmiyor)", style = MaterialTheme.typography.bodySmall)
            else -> {
                val ratio = used.toFloat() / limit
                val left = limit - used
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("$used/$limit saat", Modifier.width(90.dp), style = MaterialTheme.typography.bodySmall)
                    LinearProgressIndicator(
                        progress = { ratio.coerceIn(0f, 1f) },
                        modifier = Modifier.weight(1f).height(6.dp),
                        color = when {
                            ratio >= 0.8f -> MaterialTheme.colorScheme.error
                            ratio >= 0.5f -> Color(0xFFF9A825)
                            else -> MaterialTheme.colorScheme.primary
                        },
                    )
                }
                Text(
                    if (left < 0) "${-left} saat fazla" else "$left saat hakkın kaldı",
                    style = MaterialTheme.typography.labelSmall,
                    color = if (ratio >= 0.8f) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
    }
}

/** Her kartta son güncelleme zamanı görünür (brief §7). */
@Composable
private fun PanelCard(title: String, updatedAt: String?, content: @Composable ColumnScope.() -> Unit) {
    CamKart(ara = 6.dp) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(title, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
            Text("Son kontrol: ${ago(updatedAt)}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        content()
    }
}

@Composable
fun ObsLoginDialog(vm: MainViewModel) {
    var code by rememberSaveable { mutableStateOf("") }
    var askClose by rememberSaveable { mutableStateOf(false) }
    val close = { if (code.isNotBlank()) askClose = true else vm.closeObsLogin() }
    if (askClose) {
        AlertDialog(
            onDismissRequest = { askClose = false },
            title = { Text("Kaydetmeden çıkılsın mı?") },
            text = { Text("Yazdığın güvenlik kodu gönderilmedi; OBS girişi yapılmayacak.") },
            confirmButton = { TextButton(onClick = { askClose = false; vm.closeObsLogin() }) { Text("Çık") } },
            dismissButton = { TextButton(onClick = { askClose = false }) { Text("Vazgeç") } },
        )
        return
    }
    AlertDialog(
        onDismissRequest = { close() },
        title = { Text("OBS güvenlik kodu") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text("Resimdeki kodu (işlemse sonucunu) yaz.", style = MaterialTheme.typography.bodySmall)
                Box(Modifier.fillMaxWidth().height(70.dp), contentAlignment = Alignment.Center) {
                    val img = vm.obsCaptcha
                    if (img != null) Image(img, contentDescription = "Güvenlik kodu", modifier = Modifier.fillMaxSize())
                    else if (vm.obsBusy) CircularProgressIndicator(Modifier.size(24.dp))
                }
                OutlinedTextField(
                    value = code,
                    onValueChange = { code = it.take(10) },
                    label = { Text("Kod") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number, imeAction = ImeAction.Done),
                )
                vm.obsStatus?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
                TextButton(onClick = { code = ""; vm.newCaptcha() }, enabled = !vm.obsBusy) { Text("Yeni kod") }
            }
        },
        confirmButton = {
            Button(onClick = { vm.submitObs(code); code = "" }, enabled = code.isNotBlank() && !vm.obsBusy && vm.obsCaptcha != null) {
                Text("Giriş")
            }
        },
        dismissButton = { TextButton(onClick = { close() }) { Text("İptal") } },
    )
}

private fun ago(iso: String?): String {
    if (iso == null) return "hiç"
    val t = runCatching { LocalDateTime.parse(iso) }.getOrNull() ?: return iso
    val m = Duration.between(t, LocalDateTime.now()).toMinutes()
    return when {
        m < 1 -> "az önce"
        m < 60 -> "$m dk önce"
        m < 1440 -> "${m / 60} saat önce"
        else -> "${m / 1440} gün önce"
    }
}
