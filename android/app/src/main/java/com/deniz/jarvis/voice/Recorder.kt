package com.deniz.jarvis.voice

import android.content.Context
import android.media.MediaRecorder
import android.os.Build
import android.os.SystemClock
import java.io.File

/** Bas-konuş kaydı: AAC/m4a, 16 kHz mono (Whisper için yeterli, dosya küçük). */
class Recorder(private val context: Context) {
    private var recorder: MediaRecorder? = null
    private var startedAt = 0L
    private val file get() = File(context.cacheDir, "komut.m4a")

    val isRecording get() = recorder != null

    /** Mikrofon açılamazsa false. */
    fun start(): Boolean {
        if (recorder != null) return true
        @Suppress("DEPRECATION")
        val r = if (Build.VERSION.SDK_INT >= 31) MediaRecorder(context) else MediaRecorder()
        return try {
            r.setAudioSource(MediaRecorder.AudioSource.MIC)
            r.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4)
            r.setAudioEncoder(MediaRecorder.AudioEncoder.AAC)
            r.setAudioSamplingRate(16_000)
            r.setAudioChannels(1)
            r.setAudioEncodingBitRate(48_000)
            r.setOutputFile(file.absolutePath)
            r.prepare()
            r.start()
            recorder = r
            startedAt = SystemClock.elapsedRealtime()
            true
        } catch (e: Exception) {
            runCatching { r.release() }
            false
        }
    }

    /** Kaydı bitirir. Çok kısaysa (yanlışlıkla dokunma) ya da bozuksa null. */
    fun stop(): File? {
        val r = recorder ?: return null
        recorder = null
        val duration = SystemClock.elapsedRealtime() - startedAt
        val ok = runCatching { r.stop() }.isSuccess
        runCatching { r.release() }
        return if (ok && duration >= MIN_MS && file.length() > 0) file else null
    }

    /** 0..1 arası anlık ses seviyesi (kayıt göstergesi için). */
    fun level(): Float = runCatching { (recorder?.maxAmplitude ?: 0) / 32767f }.getOrDefault(0f)

    companion object {
        const val MIN_MS = 500L
    }
}
