package com.deniz.jarvis

import android.Manifest
import android.content.Intent
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import com.deniz.jarvis.data.CalendarSync
import com.deniz.jarvis.ui.JarvisRoot
import com.deniz.jarvis.ui.JarvisTheme
import com.deniz.jarvis.ui.MainViewModel

class MainActivity : ComponentActivity() {
    private val vm: MainViewModel by viewModels()
    private val askPermissions =
        registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { granted ->
            if (granted[Manifest.permission.READ_CALENDAR] == true) vm.syncCalendar(force = true)
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val missing = buildList {
            if (Build.VERSION.SDK_INT >= 33 && !Notifications.canPost(this@MainActivity)) {
                add(Manifest.permission.POST_NOTIFICATIONS)
            }
            if (!CalendarSync.hasPermission(this@MainActivity)) add(Manifest.permission.READ_CALENDAR)
        }
        if (missing.isNotEmpty()) askPermissions.launch(missing.toTypedArray())
        if (savedInstanceState == null) handleAction(intent)
        setContent { JarvisTheme { JarvisRoot(vm) } }
    }

    override fun onResume() {
        super.onResume()
        vm.syncCalendar() // en fazla 5 dakikada bir
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        handleAction(intent)
    }

    /** Bildirimden gelen eylem: FCM, data alanlarını intent extra'sı olarak verir. */
    private fun handleAction(intent: Intent?) {
        when (intent?.getStringExtra("action")) {
            "obs_login" -> vm.requestObsLogin()
            "update" -> vm.startUpdate()
            "briefing" -> intent.getStringExtra("message_id")?.toLongOrNull()?.let { vm.playMessage(it) }
            "publish_cancel" -> {
                val nid = intent.getIntExtra("notif_id", -1)
                if (nid >= 0) androidx.core.app.NotificationManagerCompat.from(this).cancel(nid)
                vm.cancelPublish(intent.getStringExtra("publish_id"))
                intent.removeExtra("action") // ekran döndürülünce tekrar iptal etmesin
            }
            "agent_confirm" -> {
                val nid = intent.getIntExtra("notif_id", -1)
                if (nid >= 0) androidx.core.app.NotificationManagerCompat.from(this).cancel(nid)
                vm.agentConfirm(intent.getStringExtra("confirm_id"), intent.getBooleanExtra("answer", false))
                intent.removeExtra("action")
            }
        }
    }
}
