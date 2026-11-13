package com.deniz.jarvis.ui

import android.content.Intent
import android.net.Uri
import android.provider.Settings
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.Button
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.Surface
import androidx.compose.ui.platform.LocalContext
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.dp
import com.deniz.jarvis.R

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun JarvisRoot(vm: MainViewModel) {
    // 0 Sohbet · 1 Panel · 2 Ayarlar · 3 HUD (çubukta ilk sırada)
    var tab by rememberSaveable { mutableIntStateOf(if (vm.paired) 3 else 2) }
    LaunchedEffect(vm.requestedTab) {
        vm.requestedTab?.let { tab = it; vm.requestedTab = null }
    }
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Jarvis") },
                actions = {
                    ConnectionBadge(vm.online)
                    Spacer(Modifier.width(16.dp))
                },
            )
        },
        bottomBar = {
            NavigationBar {
                NavigationBarItem(
                    selected = tab == 3,
                    onClick = { tab = 3 },
                    icon = { Icon(painterResource(R.drawable.ic_mic), contentDescription = null) },
                    label = { Text("Jarvis") },
                )
                NavigationBarItem(
                    selected = tab == 0,
                    onClick = { tab = 0 },
                    icon = { Icon(Icons.AutoMirrored.Filled.Send, contentDescription = null) },
                    label = { Text("Sohbet") },
                )
                NavigationBarItem(
                    selected = tab == 1,
                    onClick = { tab = 1 },
                    icon = { Icon(Icons.Filled.Home, contentDescription = null) },
                    label = { Text("Panel") },
                )
                NavigationBarItem(
                    selected = tab == 2,
                    onClick = { tab = 2 },
                    icon = { Icon(Icons.Filled.Settings, contentDescription = null) },
                    label = { Text("Ayarlar") },
                )
            }
        },
    ) { padding ->
        Column(
            Modifier
                .fillMaxSize()
                .padding(padding)
                .consumeWindowInsets(padding)
                .imePadding()
        ) {
            UpdateBanner(vm)
            Box(Modifier.weight(1f)) {
                when (tab) {
                    0 -> ChatScreen(vm, onOpenSettings = { tab = 2 })
                    1 -> PanelScreen(vm)
                    3 -> HudScreen(vm)
                    else -> SettingsScreen(vm)
                }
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

/** PC bağlantı durumu her zaman görünür (brief §7). */
@Composable
private fun ConnectionBadge(online: Boolean?) {
    val (color, label) = when (online) {
        true -> Color(0xFF2E7D32) to "PC çevrimiçi"
        false -> Color(0xFFC62828) to "PC çevrimdışı"
        null -> Color.Gray to "Bakılıyor…"
    }
    Row(verticalAlignment = Alignment.CenterVertically) {
        Box(
            Modifier
                .size(10.dp)
                .clip(CircleShape)
                .background(color)
        )
        Spacer(Modifier.width(6.dp))
        Text(label, style = MaterialTheme.typography.labelLarge)
    }
}
