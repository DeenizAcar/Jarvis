package com.deniz.jarvis

import android.app.Application
import com.deniz.jarvis.data.JarvisApi
import com.deniz.jarvis.data.Settings
import com.deniz.jarvis.push.SyncJob

class JarvisApp : Application() {
    lateinit var settings: Settings
        private set
    lateinit var api: JarvisApi
        private set

    val gemma by lazy { com.deniz.jarvis.phone.Gemma(this) }

    override fun onCreate() {
        super.onCreate()
        Notifications.createChannels(this)
        settings = Settings(this)
        api = JarvisApi(settings)
        runCatching { SyncJob.schedule(this) }
    }
}
