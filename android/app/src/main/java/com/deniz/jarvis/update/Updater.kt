package com.deniz.jarvis.update

import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageInstaller
import android.os.Build
import com.deniz.jarvis.Notifications
import java.io.File
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

/**
 * Uygulamanın kendini güncellemesi: APK PC servisinden (/apk, Tailscale) iner ve
 * PackageInstaller ile kurulur. İlk seferde Android "bilinmeyen uygulama" izni ve onay ister;
 * Android 12+ sonrasında kendi kurduğumuz güncellemeler için onay istememesini talep ederiz.
 */
object Updater {
    /** Bu uygulamanın APK kurma izni var mı (Ayarlar → Bilinmeyen uygulamaları yükle). */
    fun canInstall(context: Context): Boolean = context.packageManager.canRequestPackageInstalls()

    suspend fun install(context: Context, apk: File) = withContext(Dispatchers.IO) {
        val installer = context.packageManager.packageInstaller
        val params = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL).apply {
            setAppPackageName(context.packageName)
            if (Build.VERSION.SDK_INT >= 31) {
                setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_NOT_REQUIRED)
            }
        }
        val sessionId = installer.createSession(params)
        installer.openSession(sessionId).use { session ->
            session.openWrite("jarvis.apk", 0, apk.length()).use { out ->
                apk.inputStream().use { it.copyTo(out) }
                session.fsync(out)
            }
            val callback = PendingIntent.getBroadcast(
                context,
                sessionId,
                Intent(context, UpdateReceiver::class.java),
                // PackageInstaller sonucu extra olarak eklediği için MUTABLE olmalı
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_MUTABLE,
            )
            session.commit(callback.intentSender)
        }
    }
}

/** Kurulum sonucu: onay gerekiyorsa sistem penceresini açar, hata varsa bildirir. */
class UpdateReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        when (intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE)) {
            PackageInstaller.STATUS_PENDING_USER_ACTION -> {
                val confirm = if (Build.VERSION.SDK_INT >= 33) {
                    intent.getParcelableExtra(Intent.EXTRA_INTENT, Intent::class.java)
                } else {
                    @Suppress("DEPRECATION") intent.getParcelableExtra(Intent.EXTRA_INTENT)
                }
                confirm?.let { context.startActivity(it.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
            }
            PackageInstaller.STATUS_SUCCESS -> Unit // uygulama yeni sürümle yeniden açılır
            else -> Notifications.show(
                context, "sistem", "Güncelleme kurulamadı",
                intent.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE) ?: "Bilinmeyen hata",
            )
        }
    }
}
