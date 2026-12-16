package com.deniz.jarvis

import android.Manifest
import android.annotation.SuppressLint
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat

/** Bildirim kanalları (brief §7). PC tarafındaki jarvis/notify/fcm.py CHANNELS ile aynı olmalı. */
object Notifications {
    val CHANNELS = linkedMapOf(
        "okul" to "Okul",
        "takvim" to "Takvim",
        "sosyal" to "Sosyal medya",
        "sistem" to "Sistem",
    )

    fun createChannels(context: Context) {
        val nm = context.getSystemService(NotificationManager::class.java)
        for ((id, name) in CHANNELS) {
            val importance = if (id == "sistem") NotificationManager.IMPORTANCE_DEFAULT
            else NotificationManager.IMPORTANCE_HIGH
            nm.createNotificationChannel(NotificationChannel(id, name, importance))
        }
    }

    fun canPost(context: Context): Boolean =
        Build.VERSION.SDK_INT < 33 ||
            ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) ==
            PackageManager.PERMISSION_GRANTED

    @SuppressLint("MissingPermission")
    fun show(
        context: Context,
        channel: String?,
        title: String,
        body: String,
        action: String? = null,
        extras: Map<String, String> = emptyMap(),
    ) {
        if (!canPost(context)) return
        val ch = if (channel != null && channel in CHANNELS) channel else "sistem"
        val notifId = (System.currentTimeMillis() % 100_000).toInt()
        val intent = Intent(context, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP)
        // "publish_cancel" (V5): bildirime dokunmak sadece uygulamayı açar; iptal yalnız "İptal" düğmesiyle
        // "agent_confirm" (bilgisayar ajanı): cevap yalnız Evet/Hayır düğmesiyle; dokunmak sadece uygulamayı açar
        if (action != null && action != "publish_cancel" && action != "agent_confirm") intent.putExtra("action", action)
        extras.forEach { (k, v) -> intent.putExtra(k, v) }  // ör. "message_id": sabah özeti
        val open = PendingIntent.getActivity(
            context,
            (action to extras).hashCode(),
            intent,
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        val builder = NotificationCompat.Builder(context, ch)
            .setSmallIcon(R.drawable.ic_notification)
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setContentIntent(open)
            .setAutoCancel(true)
        if (action == "publish_cancel") {
            val cancel = Intent(context, MainActivity::class.java)
                .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP)
                .putExtra("action", "publish_cancel")
                .putExtra("publish_id", extras["publish_id"])
                .putExtra("notif_id", notifId)
            val pi = PendingIntent.getActivity(
                context, notifId + 1, cancel,
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
            )
            builder.addAction(0, "İptal", pi)
        }
        if (action == "agent_confirm") {
            for ((label, yes) in listOf("Evet, yap" to true, "Hayır" to false)) {
                val answer = Intent(context, MainActivity::class.java)
                    .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP)
                    .putExtra("action", "agent_confirm")
                    .putExtra("confirm_id", extras["confirm_id"])
                    .putExtra("answer", yes)
                    .putExtra("notif_id", notifId)
                val pi = PendingIntent.getActivity(
                    context, notifId + if (yes) 2 else 3, answer,
                    PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
                )
                builder.addAction(0, label, pi)
            }
            builder.setPriority(NotificationCompat.PRIORITY_HIGH)
        }
        NotificationManagerCompat.from(context).notify(notifId, builder.build())
    }
}
