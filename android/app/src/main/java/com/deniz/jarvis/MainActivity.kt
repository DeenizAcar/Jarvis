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
import com.deniz.jarvis.ui.JarvisRoot
import com.deniz.jarvis.ui.JarvisTheme
import com.deniz.jarvis.ui.MainViewModel

class MainActivity : ComponentActivity() {
    private val vm: MainViewModel by viewModels()
    private val askNotifications =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        if (Build.VERSION.SDK_INT >= 33 && !Notifications.canPost(this)) {
            askNotifications.launch(Manifest.permission.POST_NOTIFICATIONS)
        }
        if (savedInstanceState == null) handleAction(intent)
        setContent { JarvisTheme { JarvisRoot(vm) } }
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
        }
    }
}
