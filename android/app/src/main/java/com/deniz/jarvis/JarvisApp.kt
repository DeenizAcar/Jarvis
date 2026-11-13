package com.deniz.jarvis

import android.app.Application
import com.deniz.jarvis.data.JarvisApi
import com.deniz.jarvis.data.Settings

class JarvisApp : Application() {
    lateinit var settings: Settings
        private set
    lateinit var api: JarvisApi
        private set

    override fun onCreate() {
        super.onCreate()
        Notifications.createChannels(this)
        settings = Settings(this)
        api = JarvisApi(settings)
    }
}
