package com.deniz.jarvis.push

import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.content.ComponentName
import android.content.Context
import com.deniz.jarvis.JarvisApp
import com.deniz.jarvis.data.CalendarSync
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch

/**
 * Uygulama hiç açılmasa da birkaç saatte bir: PC'deki bildirim kaydı duruyor mu, takvim taze mi.
 * 22 Ara: kayıt PC'de düşmüştü ve Deniz uygulamayı açmadığı için 5 gün kimse fark etmedi.
 * Ek kütüphane yok (platformun JobScheduler'ı). PC kapalıysa sessizce geçer, bir sonraki turda dener.
 */
class SyncJob : JobService() {
    private var work: Job? = null

    override fun onStartJob(params: JobParameters): Boolean {
        val app = application as JarvisApp
        if (app.settings.token == null) return false
        work = CoroutineScope(Dispatchers.IO).launch {
            try {
                runCatching {
                    if (!app.api.health()) return@runCatching
                    if (app.api.status().push == false) FcmRegistrar.sync(app.settings, app.api, force = true, renew = true)
                    else FcmRegistrar.sync(app.settings, app.api)
                }
                runCatching { com.deniz.jarvis.ders.DersKutusu.gonder(app) }
                runCatching { CalendarSync.sync(this@SyncJob, app.settings, app.api) }
            } finally {
                jobFinished(params, false)
            }
        }
        return true
    }

    override fun onStopJob(params: JobParameters): Boolean {
        work?.cancel()
        return false
    }

    companion object {
        private const val ID = 1
        private const val PERIOD_MS = 4L * 60 * 60 * 1000

        fun schedule(context: Context) {
            val js = context.getSystemService(JobScheduler::class.java)
            if (js.getPendingJob(ID) != null) return // yeniden kurmak süreyi baştan başlatır
            js.schedule(
                JobInfo.Builder(ID, ComponentName(context, SyncJob::class.java))
                    .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                    .setPeriodic(PERIOD_MS)
                    .setPersisted(true) // telefon yeniden başlayınca da sürsün
                    .build()
            )
        }
    }
}
