package com.deniz.jarvis.voice

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.media.MediaPlayer
import android.os.Handler
import android.os.Looper
import java.io.File

/** Jarvis'in cevabını (PC'den gelen mp3) çalar. Aynı anda tek ses. */
class Player(private val context: Context) {
    private var player: MediaPlayer? = null
    private val audio = context.getSystemService(Context.AUDIO_SERVICE) as AudioManager

    // Medya akışı: telefonun normal ses tuşlarıyla (medya sesi) kontrol edilir. USAGE_ASSISTANT bazı
    // telefonlarda ayrı (ve kısık olabilen) bir asistan ses seviyesine gidiyor.
    private val attrs = AudioAttributes.Builder()
        .setUsage(AudioAttributes.USAGE_MEDIA)
        .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
        .build()
    private val focus = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK)
        .setAudioAttributes(attrs)
        .setOnAudioFocusChangeListener { change ->
            if (change == AudioManager.AUDIOFOCUS_LOSS || change == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT) {
                stop()
                onInterrupted?.invoke()
            }
        }
        .build()

    /** Arama gelince ya da başka uygulama sesi alınca (konuşma zaten durdurulmuştur). */
    var onInterrupted: (() -> Unit)? = null

    /** Medya sesi tamamen kısıksa true (kullanıcıya söylemek için). */
    fun isMuted(): Boolean = audio.getStreamVolume(AudioManager.STREAM_MUSIC) == 0

    /** onDone: bittiğinde ya da çalınamadığında çağrılır; hata varsa açıklaması verilir. */
    fun play(bytes: ByteArray, onDone: (error: String?) -> Unit) {
        player?.let { release(it) } // sadece önceki konuşma; arka plan müziği sürer
        val p = MediaPlayer()
        player = p
        try {
            val file = File(context.cacheDir, "cevap.mp3").apply { writeBytes(bytes) }
            p.setAudioAttributes(attrs)
            p.setDataSource(file.absolutePath)
            p.setOnCompletionListener { release(it); onDone(null) }
            p.setOnErrorListener { mp, what, extra -> release(mp); onDone("oynatıcı hatası $what/$extra"); true }
            p.prepare()
            audio.requestAudioFocus(focus)
            p.start()
        } catch (e: Exception) {
            release(p)
            onDone(e.message ?: e.javaClass.simpleName)
        }
    }

    /** Çalınan sesin o anki konumu (ms); çalmıyorsa -1. HUD seviyesini eşlemek için. */
    fun positionMs(): Int = runCatching { player?.takeIf { it.isPlaying }?.currentPosition ?: -1 }.getOrDefault(-1)

    fun stop() {
        player?.let { release(it) }
        stopMusic()
    }

    // ── Günaydın özetinin altındaki müzik (kısık, döngüde; konuşma bitince yavaşça kısılır) ──
    private var music: MediaPlayer? = null
    private val main = Handler(Looper.getMainLooper())
    private val musicAttrs = AudioAttributes.Builder()
        .setUsage(AudioAttributes.USAGE_MEDIA)
        .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
        .build()

    fun startMusic(bytes: ByteArray, volume: Float = 0.18f) {
        stopMusic()
        val m = MediaPlayer()
        try {
            val file = File(context.cacheDir, "muzik.mp3").apply { writeBytes(bytes) }
            m.setAudioAttributes(musicAttrs)
            m.setDataSource(file.absolutePath)
            m.isLooping = true
            m.prepare()
            m.setVolume(0f, 0f)
            m.start()
            music = m
            fade(m, 0f, volume, 1200)
        } catch (e: Exception) {
            runCatching { m.release() }
        }
    }

    fun fadeOutMusic(ms: Long = 2500) {
        val m = music ?: return
        fade(m, 0.18f, 0f, ms) { if (music === m) stopMusic() }
    }

    private fun stopMusic() {
        main.removeCallbacksAndMessages(null)
        music?.let { runCatching { it.release() } }
        music = null
    }

    private fun fade(m: MediaPlayer, from: Float, to: Float, ms: Long, done: (() -> Unit)? = null) {
        val steps = 20
        for (i in 1..steps) {
            main.postDelayed({
                if (music !== m) return@postDelayed
                val v = from + (to - from) * i / steps
                runCatching { m.setVolume(v, v) }
                if (i == steps) done?.invoke()
            }, ms * i / steps)
        }
    }

    private fun release(p: MediaPlayer) {
        runCatching { p.release() }
        if (player === p) {
            player = null
            runCatching { audio.abandonAudioFocusRequest(focus) }
        }
    }
}
