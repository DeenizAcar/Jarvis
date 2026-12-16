package com.deniz.jarvis.ui

import android.content.Intent
import android.net.Uri
import android.provider.Settings
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Button
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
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
    Column(
        Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background)
            .systemBarsPadding()
            .imePadding()
    ) {
        UpdateBanner(vm)
        WakeBanner(vm)
        Box(Modifier.weight(1f)) {
            HorizontalPager(
                state = pager,
                beyondViewportPageCount = 1,
                modifier = Modifier.fillMaxSize(),
            ) { page ->
                when (page) {
                    PAGE_CHAT -> ChatScreen(vm, onOpenSettings = { scope.launch { pager.animateScrollToPage(PAGE_SETTINGS) } })
                    PAGE_HUD -> HudScreen(vm)
                    PAGE_PANEL -> PanelScreen(vm)
                    else -> SettingsScreen(vm)
                }
            }
            // PC bağlantı durumu her zaman görünür (brief §7): köşede küçük nokta.
            ConnectionDot(vm.online, Modifier.align(Alignment.TopEnd).padding(10.dp))
        }
        PageDots(pager.currentPage, 4)
    }
}

@Composable
private fun PageDots(current: Int, count: Int) {
    Row(
        Modifier.fillMaxWidth().padding(vertical = 6.dp),
        horizontalArrangement = Arrangement.Center,
    ) {
        repeat(count) { i ->
            Box(
                Modifier
                    .padding(horizontal = 4.dp)
                    .size(if (i == current) 8.dp else 6.dp)
                    .clip(CircleShape)
                    .background(if (i == current) MaterialTheme.colorScheme.primary else Color.Gray.copy(alpha = 0.5f))
            )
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
    Surface(color = MaterialTheme.colorScheme.secondaryContainer, modifier = Modifier.fillMaxWidth()) {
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
        Surface(color = MaterialTheme.colorScheme.errorContainer, modifier = Modifier.fillMaxWidth()) {
            Text(
                "Tailscale bağlı değil: telefonda Tailscale'i aç (PC'ye sadece onunla ulaşılır).",
                Modifier.padding(horizontal = 16.dp, vertical = 10.dp),
                style = MaterialTheme.typography.bodyMedium,
            )
        }
        return
    }
    if (vm.online != false || !vm.canWake) return
    Surface(color = MaterialTheme.colorScheme.surfaceVariant, modifier = Modifier.fillMaxWidth()) {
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

/** PC bağlantı durumu: yeşil çevrimiçi, kırmızı çevrimdışı, gri bakılıyor. */
@Composable
private fun ConnectionDot(online: Boolean?, modifier: Modifier = Modifier) {
    val color = when (online) {
        true -> Color(0xFF2E7D32)
        false -> Color(0xFFC62828)
        null -> Color.Gray
    }
    Box(
        modifier
            .size(10.dp)
            .clip(CircleShape)
            .background(color)
    )
}
