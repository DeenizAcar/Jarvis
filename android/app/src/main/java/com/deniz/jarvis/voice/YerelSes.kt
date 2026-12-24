package com.deniz.jarvis.voice

import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import java.util.Locale

/** Telefonun kendi sesi ve kulağı: anında komutların cevabı ve PC kapalıyken bas-konuş. Ana iş parçacığında kullanılır. */
class YerelSes(private val ctx: Context) {
    private var tts: TextToSpeech? = null
    private var hazir = false
    private var bekleyen: Pair<String, () -> Unit>? = null

    /** Ultron: kalın ve ağır. */
    var kalin = false

    fun soyle(metin: String, bitti: () -> Unit) {
        val t = tts
        if (t == null) {
            bekleyen = metin to bitti
            tts = TextToSpeech(ctx) { durum ->
                hazir = durum == TextToSpeech.SUCCESS && (tts?.setLanguage(Locale("tr", "TR")) ?: -2) >= TextToSpeech.LANG_AVAILABLE
                val b = bekleyen; bekleyen = null
                if (b != null) if (hazir) soyle(b.first, b.second) else b.second()
            }
            return
        }
        if (!hazir) return bitti()
        t.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
            override fun onStart(id: String?) {}
            override fun onDone(id: String?) = bitti()
            @Deprecated("eski imza") override fun onError(id: String?) = bitti()
            override fun onStop(id: String?, kesildi: Boolean) = bitti()
        })
        t.setPitch(if (kalin) 0.6f else 1f); t.setSpeechRate(if (kalin) 0.92f else 1f)
        if (t.speak(metin, TextToSpeech.QUEUE_FLUSH, null, "jarvis") != TextToSpeech.SUCCESS) bitti()
    }

    fun sus() { bekleyen = null; tts?.stop() }

    private var kulak: SpeechRecognizer? = null
    var seviye = 0f
        private set

    fun duyabilir() = SpeechRecognizer.isRecognitionAvailable(ctx)

    /** Telefonun ses tanıması (Google/Samsung). sonuc(null) = anlaşılmadı. */
    fun dinle(sonuc: (String?) -> Unit) {
        kapat()
        var verildi = false
        fun ver(s: String?) { if (!verildi) { verildi = true; kapat(); sonuc(s) } }
        kulak = SpeechRecognizer.createSpeechRecognizer(ctx).apply {
            setRecognitionListener(object : RecognitionListener {
                override fun onResults(b: Bundle?) = ver(b?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull()?.takeIf { it.isNotBlank() })
                override fun onError(kod: Int) = ver(null)
                override fun onRmsChanged(db: Float) { seviye = ((db + 2) / 12).coerceIn(0f, 1f) }
                override fun onReadyForSpeech(p: Bundle?) {}
                override fun onBeginningOfSpeech() {}
                override fun onBufferReceived(b: ByteArray?) {}
                override fun onEndOfSpeech() {}
                override fun onPartialResults(b: Bundle?) {}
                override fun onEvent(t: Int, b: Bundle?) {}
            })
            startListening(
                Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                    .putExtra(RecognizerIntent.EXTRA_LANGUAGE, "tr-TR").putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true),
            )
        }
    }

    fun birak() { kulak?.stopListening() }

    fun kapat() { kulak?.destroy(); kulak = null; seviye = 0f }

    fun bitir() { kapat(); tts?.shutdown(); tts = null }
}
