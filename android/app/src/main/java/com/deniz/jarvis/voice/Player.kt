package com.deniz.jarvis.voice

import android.content.Context
import android.media.AudioAttributes
import android.media.MediaPlayer
import java.io.File

/** Jarvis'in cevabını (PC'den gelen mp3) çalar. Aynı anda tek ses. */
class Player(private val context: Context) {
    private var player: MediaPlayer? = null

    fun play(audio: ByteArray, onDone: () -> Unit) {
        stop()
        val file = File(context.cacheDir, "cevap.mp3").apply { writeBytes(audio) }
        val p = MediaPlayer()
        player = p
        try {
            p.setAudioAttributes(
                AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_ASSISTANT)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                    .build()
            )
            p.setDataSource(file.absolutePath)
            p.setOnCompletionListener { release(it); onDone() }
            p.setOnErrorListener { mp, _, _ -> release(mp); onDone(); true }
            p.prepare()
            p.start()
        } catch (e: Exception) {
            release(p)
            onDone()
        }
    }

    fun stop() {
        player?.let { release(it) }
    }

    private fun release(p: MediaPlayer) {
        runCatching { p.release() }
        if (player === p) player = null
    }
}
