package com.deniz.jarvis.ui

import android.Manifest
import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import android.provider.Settings
import androidx.activity.compose.BackHandler
import androidx.activity.compose.LocalActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.ime
import androidx.compose.foundation.pager.PagerState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.compose.runtime.produceState
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.deniz.jarvis.phone.Foto
import kotlinx.coroutines.delay
import kotlin.math.abs
import kotlinx.coroutines.launch

// Sayfalar soldan sağa: Sohbet · Jarvis (HUD, ortada, açılış) · Panel · Ayarlar. Yana kaydırarak geçilir.
private const val PAGE_CHAT = 0
private const val PAGE_HUD = 1
private const val PAGE_PANEL = 2
private const val PAGE_SETTINGS = 3

/** vm.requestedTab eski sekme numaralarını kullanır (0 Sohbet, 1 Panel, 2 Ayarlar, 3 HUD). */
private fun tabToPage(tab: Int) = when (tab) {
    0 -> PAGE_CHAT
    1 -> PAGE_PANEL
    3 -> PAGE_HUD
    else -> PAGE_SETTINGS
}

@Composable
fun JarvisRoot(vm: MainViewModel) {
    val pager = rememberPagerState(initialPage = if (vm.paired) PAGE_HUD else PAGE_SETTINGS) { 4 }
    val scope = rememberCoroutineScope()
    LaunchedEffect(vm.requestedTab) {
        vm.requestedTab?.let { pager.animateScrollToPage(tabToPage(it)); vm.requestedTab = null }
    }
    // Kamera ve rehber izni: hangi sayfada olursak olalım buradan açılır
    val ctx = LocalContext.current
    val foto = rememberLauncherForActivityResult(ActivityResultContracts.TakePicture()) { ok -> if (ok) vm.fotoGeldi(Foto.uri(ctx)) else { Foto.sil(ctx); vm.fotoVazgecildi() } }
    LaunchedEffect(vm.kameraIste) {
        if (vm.kameraIste) {
            vm.kameraIste = false
            try { foto.launch(Foto.uri(ctx)) } catch (_: ActivityNotFoundException) {}
        }
    }
    val rehber = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { vm.rehberCevaplandi() }
    LaunchedEffect(vm.rehberSor) { if (vm.rehberSor) rehber.launch(Manifest.permission.READ_CONTACTS) }

    // Geri tuşu: önce Jarvis ekranına dön, oradaysan çıkış onayı sor
    var askExit by rememberSaveable { mutableStateOf(false) }
    val activity = LocalActivity.current
    BackHandler {
        if (pager.currentPage != PAGE_HUD && vm.paired) scope.launch { pager.animateScrollToPage(PAGE_HUD) } else askExit = true
    }
    if (askExit) {
        val unsaved = vm.unsaved
        AlertDialog(
            onDismissRequest = { askExit = false },
            title = { Text(if (unsaved != null) "Kaydetmeden çıkılsın mı?" else "Programdan çıkmak istiyor musunuz?") },
            text = unsaved?.let { { Text("$it Programdan çıkmak istiyor musunuz?") } },
            confirmButton = { TextButton(onClick = { askExit = false; activity?.finish() }) { Text("Çık") } },
            dismissButton = { TextButton(onClick = { askExit = false }) { Text("Vazgeç") } },
        )
    }
    val renkler = MaterialTheme.colorScheme
    val klavye = WindowInsets.ime.getBottom(LocalDensity.current) > 0
    Column(
        Modifier
            .fillMaxSize()
            .background(renkler.background)
            .drawBehind {
                // Kürenin sayfasından uzaklaştıkça arkadan süzülen ışık; kürenin kendi sayfası düz zemin (HUD ile aynı)
                val uzak = abs(pager.currentPage + pager.currentPageOffsetFraction - PAGE_HUD).coerceIn(0f, 1f)
                fun isik(renk: Color, guc: Float, x: Float, y: Float, r: Float) = Offset(size.width * x, size.height * y).let { m ->
                    drawRect(Brush.radialGradient(listOf(renk.copy(alpha = guc * uzak), Color.Transparent), m, size.width * r))
                }
                isik(renkler.primary, 0.26f, 0.95f, 0.02f, 1.05f)
                isik(renkler.primary, 0.15f, 0f, 0.62f, 0.9f)
                isik(renkler.secondary, 0.07f, 0.9f, 1f, 0.8f)
            }
            .systemBarsPadding()
            .imePadding()
    ) {
        UpdateBanner(vm)
        WakeBanner(vm)
        DersSeridi(vm)
        Box(Modifier.weight(1f).clipToBounds()) { // WebView şeritlerin üstüne taşmasın
            HorizontalPager(
                state = pager,
                beyondViewportPageCount = 1,
                modifier = Modifier.fillMaxSize(),
            ) { page ->
                // Sayfalar geçerken hafifçe küçülüp solar; HUD'un WebView'i olduğu gibi kalır
                val gecis = if (page == PAGE_HUD) Modifier else Modifier.graphicsLayer {
                    val u = abs(pager.currentPage - page + pager.currentPageOffsetFraction).coerceIn(0f, 1f)
                    alpha = 1f - 0.6f * u; scaleX = 1f - 0.06f * u; scaleY = scaleX
                }
                Box(gecis.fillMaxSize()) { when (page) {
                    PAGE_CHAT -> ChatScreen(vm, onOpenSettings = { scope.launch { pager.animateScrollToPage(PAGE_SETTINGS) } })
                    PAGE_HUD -> HudScreen(vm)
                    PAGE_PANEL -> PanelScreen(vm)
                    else -> SettingsScreen(vm)
                } }
            }
            // PC bağlantı durumu her zaman görünür (brief §7): köşede küçük nokta.
            ConnectionDot(vm.online, Modifier.align(Alignment.TopEnd).padding(10.dp))
        }
        if (!klavye) SayfaSecici(pager, vm.tema.ad) { scope.launch { pager.animateScrollToPage(it) } }
    }
}

/** Alttaki cam şerit: ışıklı parça parmakla birlikte kayar, ada dokununca o sayfaya gidilir. */
@Composable
private fun SayfaSecici(pager: PagerState, ad: String, git: (Int) -> Unit) {
    val renkler = MaterialTheme.colorScheme
    val adlar = listOf("Sohbet", ad, "Panel", "Ayarlar")
    Row(
        Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 6.dp).height(48.dp).cam(CircleShape)
            .drawBehind {
                val w = size.width / adlar.size
                val p = 5.dp.toPx()
                val x = (pager.currentPage + pager.currentPageOffsetFraction).coerceIn(0f, adlar.size - 1f) * w
                val yer = Offset(x + p, p); val boy = Size(w - 2 * p, size.height - 2 * p); val kose = CornerRadius(boy.height / 2)
                drawRoundRect(Brush.verticalGradient(listOf(renkler.primary.copy(alpha = 0.42f), renkler.primary.copy(alpha = 0.18f))), yer, boy, kose)
                drawRoundRect(renkler.primary, Offset(x + w / 2 - 9.dp.toPx(), size.height - p - 3.dp.toPx()), Size(18.dp.toPx(), 2.dp.toPx()), CornerRadius(9f))
            },
        verticalAlignment = Alignment.CenterVertically,
    ) {
        adlar.forEachIndexed { i, yazi ->
            val secili = pager.currentPage == i
            Box(
                Modifier.weight(1f).height(48.dp).clip(CircleShape).selectable(secili, role = Role.Tab) { git(i) },
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    yazi, maxLines = 1, style = MaterialTheme.typography.labelLarge,
                    fontWeight = if (secili) FontWeight.SemiBold else FontWeight.Normal,
                    color = if (secili) lerp(renkler.primary, Color.White, 0.55f) else renkler.onSurfaceVariant,
                )
            }
        }
    }
}

/** Yeni sürüm varsa üstte görünen şerit; indirme sırasında ilerleme gösterir. */
@Composable
private fun UpdateBanner(vm: MainViewModel) {
    val context = LocalContext.current
    LaunchedEffect(vm.needsInstallPermission) {
        if (vm.needsInstallPermission) {
            vm.needsInstallPermission = false
            context.startActivity(
                Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:${context.packageName}"))
            )
        }
    }
    val info = vm.update
    if (info == null && vm.updateProgress == null) return
    Box(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 4.dp).cam(MaterialTheme.shapes.medium, guc = 1.6f)) {
        Column(Modifier.padding(horizontal = 16.dp, vertical = 8.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    vm.updateStatus ?: "Jarvis ${info?.versionName} hazır.",
                    Modifier.weight(1f),
                    style = MaterialTheme.typography.bodyMedium,
                )
                if (vm.updateProgress == null) {
                    Button(onClick = { vm.startUpdate() }) { Text("Güncelle") }
                }
            }
            vm.updateProgress?.let {
                LinearProgressIndicator(progress = { it }, modifier = Modifier.fillMaxWidth().padding(top = 4.dp))
            }
        }
    }
}

/** PC'ye ulaşılamıyorsa (uyuyor/kapalı) üstte "PC'yi uyandır" şeridi (Wake-on-LAN, ev ağında). */
@Composable
private fun WakeBanner(vm: MainViewModel) {
    if (vm.online == false && !vm.vpnUp) {
        // Tailscale kapalıyken PC'ye hiç ulaşılamaz; "uyuyor" demek yanıltıyordu (16 Ara test raporu, hata 18)
        Box(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 4.dp).cam(MaterialTheme.shapes.medium, MaterialTheme.colorScheme.error, 1.6f)) {
            Text(
                "Tailscale bağlı değil: telefonda Tailscale'i aç (PC'ye sadece onunla ulaşılır).",
                Modifier.padding(horizontal = 16.dp, vertical = 10.dp),
                style = MaterialTheme.typography.bodyMedium,
            )
        }
        return
    }
    if (vm.online != false || !vm.canWake) return
    Box(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 4.dp).cam(MaterialTheme.shapes.medium)) {
        Row(Modifier.padding(horizontal = 16.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(
                vm.wakeStatus ?: "PC'ye ulaşılamıyor (uyuyor ya da kapalı).",
                Modifier.weight(1f),
                style = MaterialTheme.typography.bodyMedium,
            )
            Button(onClick = { vm.wakePc() }) { Text("PC'yi uyandır") }
        }
    }
}

/** Ders kaydı sürerken her sayfada görünür. */
@Composable
private fun DersSeridi(vm: MainViewModel) {
    val d by vm.dersSuren.collectAsStateWithLifecycle()
    val k = d ?: return
    val gecen by produceState(0L, k.id) { while (true) { value = (System.currentTimeMillis() - k.baslangic) / 1000; delay(1000) } }
    Box(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 4.dp).cam(MaterialTheme.shapes.medium, MaterialTheme.colorScheme.error, 1.6f)) {
        Row(Modifier.padding(horizontal = 16.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(
                "${k.ad.ifBlank { "Ders" }} kaydediliyor  %02d:%02d:%02d".format(gecen / 3600, gecen / 60 % 60, gecen % 60),
                Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium,
            )
            Button(onClick = { vm.dersBitir() }) { Text("Bitir") }
        }
    }
}

/** PC bağlantı durumu: yeşil çevrimiçi, kırmızı çevrimdışı, gri bakılıyor. */
@Composable
private fun ConnectionDot(online: Boolean?, modifier: Modifier = Modifier) {
    val color = when (online) {
        true -> Color(0xFF4ADE80)
        false -> Color(0xFFFF5A4F)
        null -> Color.Gray
    }
    val label = when (online) {
        true -> "PC bağlı"
        false -> "PC bağlı değil"
        null -> "PC bağlantısına bakılıyor"
    }
    Box(
        modifier
            .semantics { contentDescription = label }
            .size(10.dp)
            .clip(CircleShape)
            .background(color)
    )
}
