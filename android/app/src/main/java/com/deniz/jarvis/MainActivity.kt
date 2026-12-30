package com.deniz.jarvis

import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import android.Manifest
import android.content.Intent
import android.graphics.Color
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import com.deniz.jarvis.data.CalendarSync
import com.deniz.jarvis.data.TakvimSil
import com.deniz.jarvis.ui.JarvisRoot
import com.deniz.jarvis.ui.JarvisTheme
import com.deniz.jarvis.ui.MainViewModel

class MainActivity : ComponentActivity() {
    private var cardId by androidx.compose.runtime.mutableStateOf<Long?>(null)
    private val vm: MainViewModel by viewModels()
    private val askPermissions =
        registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { granted ->
            if (granted[Manifest.permission.READ_CALENDAR] == true) vm.syncCalendar(force = true)
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(SystemBarStyle.dark(Color.TRANSPARENT), SystemBarStyle.dark(Color.TRANSPARENT)) // arayüz hep koyu
        val missing = buildList {
            if (Build.VERSION.SDK_INT >= 33 && !Notifications.canPost(this@MainActivity)) {
                add(Manifest.permission.POST_NOTIFICATIONS)
            }
            if (!CalendarSync.hasPermission(this@MainActivity)) add(Manifest.permission.READ_CALENDAR)
            // Silme ("takvimden … sil"). Okuma izni verilmişse Android bunu sormadan verir (aynı izin grubu)
            if (!TakvimSil.izinli(this@MainActivity)) add(Manifest.permission.WRITE_CALENDAR)
        }
        if (missing.isNotEmpty()) askPermissions.launch(missing.toTypedArray())
        if (savedInstanceState == null) handleAction(intent)
        setContent { JarvisTheme(vm.tema) {
            JarvisRoot(vm)
            cardId?.let { id ->
                androidx.compose.runtime.key(id) {
                    com.deniz.jarvis.ui.PcCardDialog((application as JarvisApp).api, id) { cardId = null }
                }
            }
        } }
    }

    override fun onStart() {
        super.onStart()
        vm.setForeground(true)
    }

    override fun onStop() {
        // Ekrandan çıkınca mikrofon açık kalmasın, PC 5 sn'de bir yoklanmasın
        vm.setForeground(false)
        super.onStop()
    }

    override fun onResume() {
        super.onResume()
        vm.syncCalendar() // en fazla 5 dakikada bir
        vm.refreshPermissions()
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        handleAction(intent)
    }

    /** Bildirimden gelen eylem: FCM, data alanlarını intent extra'sı olarak verir. */
    private fun handleAction(intent: Intent?) {
        // Son uygulamalar listesinden dönünce Android eski intent'i yeniden verir: özet ikinci kez okunmasın
        if (intent == null || intent.flags and Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY != 0) return
        when (intent.getStringExtra("action")) {
            "obs_login" -> vm.requestObsLogin()
            "update" -> vm.startUpdate()
            "pc_card" -> cardId = intent.getStringExtra("message_id")?.toLongOrNull()?.takeIf { it > 0 }
            "briefing" -> intent.getStringExtra("message_id")?.toLongOrNull()?.let { vm.playMessage(it) }
            // "publish_cancel" ve "agent_confirm" burada BİLEREK yok: bu Activity dışa açık, başka bir uygulama
            // aynı intent'i yollayabilir. Düğmeler dışa kapalı NotificationActionReceiver'a gider.
        }
    }
}
