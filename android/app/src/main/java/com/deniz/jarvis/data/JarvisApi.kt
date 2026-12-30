package com.deniz.jarvis.data

import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.KSerializer
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody

@Serializable
data class PairRequest(val code: String, @SerialName("device_name") val deviceName: String)

@Serializable
data class PairResponse(val token: String)

@Serializable
data class PcCard(val title: String, val summary: String, val link: String, val image: String)

@Serializable
data class ChatRequest(val text: String)

/** Sadece yazıya çevirme (/api/stt). */
@Serializable
data class SttResponse(val text: String, val unsure: Boolean = false)

@Serializable
data class LookRequest(val question: String, val image: String)

@Serializable
data class PilotRequest(val request: String, val done: List<String>, val screen: String, val first: Boolean)

@Serializable
data class PilotResponse(val text: String)

@Serializable
data class ChatResponse(
    val id: Long,
    val ok: Boolean,
    val speak: String,
    val display: String,
    val source: String,
    val intent: String? = null,
    val error: String? = null,
    /** Sesli komutta Whisper'ın duyduğu metin. */
    val heard: String? = null,
    /** Claude cümleyi telefondaki bir uygulamanın işi saydı (WhatsApp, Instagram…): bunu telefon yapar. */
    @SerialName("phone_task") val phoneTask: String? = null,
)

@Serializable
data class Envelope(val fps: Int = 30, val levels: List<Float> = emptyList())

/** Seslendirilmiş cevap; engine: "elevenlabs" | "edge". */
class Speech(val audio: ByteArray, val engine: String?)

@Serializable
data class MessageDto(val id: Long, val role: String, val text: String, val source: String? = null)

@Serializable
data class FcmRequest(@SerialName("fcm_token") val fcmToken: String)

@Serializable
data class ObsLoginRequest(val code: String)

@Serializable
data class PublishCancelRequest(@SerialName("publish_id") val publishId: String? = null)

@Serializable
data class PublishCancelResponse(val cancelled: Boolean, val message: String)

@Serializable
data class AgentConfirmRequest(@SerialName("confirm_id") val confirmId: String? = null, val answer: Boolean)

@Serializable
data class AgentConfirmResponse(val message: String)

@Serializable
data class ApkInfo(
    @SerialName("version_code") val versionCode: Int,
    @SerialName("version_name") val versionName: String,
    val size: Long = 0,
)

@Serializable
data class WolDto(val mac: String, val broadcast: String)

@Serializable
data class StatusDto(
    val wol: WolDto? = null,
    /** PC'de bu telefonun bildirim (FCM) kaydı duruyor mu. false = yeniden kaydol (22 Ara: kayıt düşmüştü). */
    val push: Boolean? = null,
    /** "jarvis" | "ultron" (APK 0.7.0). Eski servis göndermezse Jarvis, mavi. */
    val mod: String = "jarvis",
    val renk: String = "mavi",
    /** "r,g,b": ana, bant, vurgu. */
    val renkler: List<String> = MAVI,
    val gorunum: String = "parcacik",
    @SerialName("is") val calisiyor: Boolean = false,
) {
    fun tema() = Tema(mod == "ultron", renk, renkler.takeIf { l -> l.size == 3 && l.all(RGB::matches) } ?: MAVI, gorunum, calisiyor)
}

private val MAVI = listOf("111,208,255", "86,160,235", "255,214,74")
private val RGB = Regex("""\d{1,3},\d{1,3},\d{1,3}""")

/** Mod ve renk: arayüzün tamamı ve HUD bunu kullanır. */
data class Tema(
    val ultron: Boolean = false,
    val renk: String = "mavi",
    val renkler: List<String> = MAVI,
    val gorunum: String = "parcacik",
    val calisiyor: Boolean = false,
) {
    val ad get() = if (ultron) "Ultron" else "Jarvis"

    /** 30 dk tazelenmeyen Ultron bilgisi Jarvis sayılır (PC de 30 dk kullanılmayınca Jarvis'e döner). */
    fun gecerli(yasMs: Long): Tema = if (ultron && yasMs > SURE_MS) Tema(gorunum = gorunum) else this

    companion object { const val SURE_MS = 30 * 60_000L }
}

@Serializable
data class PanelDto(
    val learn: LearnPanel? = null,
    val obs: ObsPanel,
    val calendar: CalendarPanel? = null,
    val errors: List<String> = emptyList(),
)

@Serializable
data class CalendarPanel(@SerialName("fetched_at") val fetchedAt: String, val days: List<CalendarDayDto> = emptyList())

@Serializable
data class CalendarDayDto(val label: String, val events: List<CalendarItemDto> = emptyList())

@Serializable
data class CalendarItemDto(val time: String, val title: String, val location: String = "")

@Serializable
data class LearnPanel(
    @SerialName("fetched_at") val fetchedAt: String,
    val pending: List<PendingDto> = emptyList(),
    @SerialName("recent_grades") val recentGrades: List<LearnGradeDto> = emptyList(),
)

@Serializable
data class PendingDto(
    val kind: String,
    val title: String,
    val course: String,
    @SerialName("due_text") val dueText: String,
    val left: String,
)

@Serializable
data class LearnGradeDto(
    val title: String,
    val course: String,
    val score: String? = null,
    val max: String? = null,
    val date: String? = null,
)

@Serializable
data class ObsPanel(
    val session: String,
    @SerialName("fetched_at") val fetchedAt: String? = null,
    val grades: List<ObsGradeDto> = emptyList(),
    val attendance: List<AttendanceDto> = emptyList(),
)

@Serializable
data class ObsGradeDto(
    val code: String,
    val name: String,
    val letter: String? = null,
    val entered: Map<String, String> = emptyMap(),
)

@Serializable
data class AttendanceDto(
    val code: String,
    val name: String,
    val entered: Boolean,
    @SerialName("theory_absent") val theoryAbsent: Int,
    @SerialName("practice_absent") val practiceAbsent: Int,
    @SerialName("theory_limit") val theoryLimit: Int? = null,
    @SerialName("practice_limit") val practiceLimit: Int? = null,
    // Teorik + uygulama toplamı (Deniz'in tercihi: ders toplam hak üzerinden izlenir)
    @SerialName("total_absent") val totalAbsent: Int? = null,
    @SerialName("total_limit") val totalLimit: Int? = null,
    val required: Boolean = true,
)

class ApiException(message: String, val status: Int = 0) : Exception(message)

private const val UNREACHABLE = "PC'ye ulaşılamıyor. PC açık mı, Tailscale bağlı mı?"

/** Ayarlar'da yazılan PC adresini denetler: (düzgün adres, null) ya da (null, hata). */
fun checkServerUrl(input: String): Pair<String?, String?> {
    val typed = input.trim().trimEnd('/')
    if (typed.isEmpty()) return null to "Adres boş olamaz."
    val url = (if ("://" in typed) typed else "http://$typed").toHttpUrlOrNull()
        ?: return null to "Bu adres geçerli değil. Örnek: http://100.119.168.10:8765"
    // Şifresiz http yalnız Tailscale adreslerine açık (res/xml/network_security_config.xml)
    if (!url.isHttps && url.host != "100.119.168.10" && url.host != "ts.net" && !url.host.endsWith(".ts.net")) {
        return null to "http yalnız PC'nin Tailscale adresiyle (100.119.168.10 ya da …ts.net) çalışır."
    }
    return url.toString().trimEnd('/') to null
}

/** PC servisiyle konuşur (Tailscale üzerinden). */
class JarvisApi(private val settings: Settings) {
    private val json = Json { ignoreUnknownKeys = true }
    private val jsonType = "application/json; charset=utf-8".toMediaType()
    private val client = OkHttpClient.Builder()
        .connectTimeout(5, TimeUnit.SECONDS)
        .writeTimeout(15, TimeUnit.SECONDS)
        .readTimeout(130, TimeUnit.SECONDS) // claude -p en fazla ~120 sn sürebilir
        .build()
    private val quick = client.newBuilder().readTimeout(5, TimeUnit.SECONDS).build()

    suspend fun health(): Boolean = withContext(Dispatchers.IO) {
        runCatching {
            quick.newCall(Request.Builder().url(settings.serverUrl + "/health").build())
                .execute()
                .use { it.isSuccessful }
        }.getOrDefault(false)
    }

    suspend fun pair(code: String): String {
        val body = json.encodeToString(PairRequest.serializer(), PairRequest(code, settings.deviceName))
        return call("/api/pair", body, PairResponse.serializer(), auth = false).token
    }

    suspend fun chat(text: String): ChatResponse =
        call("/api/chat", json.encodeToString(ChatRequest.serializer(), ChatRequest(text)), ChatResponse.serializer())

    suspend fun status(): StatusDto = decode(StatusDto.serializer(), raw("/api/status", null, true, quick).first)

    suspend fun messages(limit: Int = 100): List<MessageDto> =
        call("/api/messages?limit=$limit", null, ListSerializer(MessageDto.serializer()))

    suspend fun registerFcm(token: String) {
        call<Unit>("/api/devices/fcm", json.encodeToString(FcmRequest.serializer(), FcmRequest(token)), null)
    }

    // ── Güncelleme ──
    suspend fun latestApk(): ApkInfo = call("/apk/latest", null, ApkInfo.serializer(), auth = false)

    /** APK'yı dosyaya indirir; progress 0..1 */
    suspend fun downloadApk(target: java.io.File, progress: (Float) -> Unit) = withContext(Dispatchers.IO) {
        val response = try {
            client.newCall(builder("/apk").build()).execute()
        } catch (e: IOException) {
            throw ApiException(UNREACHABLE)
        }
        response.use {
            if (!it.isSuccessful) throw ApiException("APK indirilemedi: HTTP ${it.code}", it.code)
            val body = it.body ?: throw ApiException("APK boş geldi.")
            val expected = body.contentLength()
            val total = expected.coerceAtLeast(1)
            var done = 0L
            body.byteStream().use { input ->
                target.outputStream().use { out ->
                    val buf = ByteArray(64 * 1024)
                    while (true) {
                        val n = input.read(buf)
                        if (n < 0) break
                        out.write(buf, 0, n)
                        done += n
                        progress((done.toFloat() / total).coerceAtMost(1f))
                    }
                }
            }
            if (expected > 0 && done != expected) throw ApiException("APK yarım indi, tekrar dene.")
        }
    }

    // ── Takvim + özet (Aşama 4) ──
    suspend fun calendarSync(body: CalendarSyncRequest) {
        call<Unit>("/api/calendar/sync", json.encodeToString(CalendarSyncRequest.serializer(), body), null)
    }

    /** Günaydın özetinin arka plan müziği (mp3). PC'de müzik dosyası yoksa ApiException(404). */
    suspend fun music(): ByteArray = raw("/api/music/briefing", null, true).first

    /** Tek bir Jarvis mesajı (sabah özeti bildirimi bunu açar). */
    suspend fun pcCard(id: Long): PcCard = call("/api/haber/telefon/$id", null, PcCard.serializer())

    suspend fun message(id: Long): ChatResponse = call("/api/messages/$id", null, ChatResponse.serializer())

    // ── Okul (Aşama 2) ──
    suspend fun panel(): PanelDto = call("/api/panel", null, PanelDto.serializer())

    suspend fun schoolRefresh(): PanelDto = call("/api/school/refresh", "{}", PanelDto.serializer())

    /** OBS güvenlik kodu resmi (yeni bir giriş başlatır). */
    suspend fun obsCaptcha(): ByteArray = send("/api/obs/captcha", null, auth = true)

    suspend fun obsLogin(code: String) {
        call<Unit>("/api/obs/login", json.encodeToString(ObsLoginRequest.serializer(), ObsLoginRequest(code)), null)
    }

    suspend fun publishCancel(id: String?): PublishCancelResponse = call(
        "/api/publish/cancel",
        json.encodeToString(PublishCancelRequest.serializer(), PublishCancelRequest(id)),
        PublishCancelResponse.serializer(),
    )

    suspend fun agentConfirm(id: String?, answer: Boolean): AgentConfirmResponse = call(
        "/api/agent/confirm",
        json.encodeToString(AgentConfirmRequest.serializer(), AgentConfirmRequest(id, answer)),
        AgentConfirmResponse.serializer(),
    )

    private suspend fun <T> call(
        path: String,
        body: String?,
        serializer: KSerializer<T>?,
        auth: Boolean = true,
    ): T {
        val bytes = send(path, body, auth)
        @Suppress("UNCHECKED_CAST")
        return if (serializer == null) Unit as T else decode(serializer, bytes)
    }

    /** Beklenmeyen cevap (sürüm farkı, yarım gövde) uygulamayı çökertmez (16 Ara test raporu, hata 17). */
    private fun <T> decode(serializer: KSerializer<T>, bytes: ByteArray): T = try {
        json.decodeFromString(serializer, bytes.decodeToString())
    } catch (e: kotlinx.serialization.SerializationException) {
        throw ApiException("PC'den beklenmeyen bir cevap geldi. Uygulama ya da servis güncel olmayabilir.")
    } catch (e: IllegalArgumentException) {
        throw ApiException("PC'den beklenmeyen bir cevap geldi. Uygulama ya da servis güncel olmayabilir.")
    }

    // ── Ses (Aşama 3) ──
    /** Kaydedilen sesi yazıya çevirir. Komutu çalıştırmaz: telefonun kendi komutu olabilir. */
    suspend fun stt(audio: java.io.File): SttResponse {
        val body = withContext(Dispatchers.IO) { audio.readBytes() }.toRequestBody("audio/mp4".toMediaType())
        return decode(SttResponse.serializer(), raw("/api/stt", body, true).first)
    }

    /** Fotoğraf + soru → PC'deki Claude. */
    suspend fun look(question: String, jpeg: ByteArray): ChatResponse {
        val image = android.util.Base64.encodeToString(jpeg, android.util.Base64.NO_WRAP)
        return call("/api/look", json.encodeToString(LookRequest.serializer(), LookRequest(question, image)), ChatResponse.serializer())
    }

    /** Ders sesini PC'ye yollar, dersin PC'deki adını döner. Dosya belleğe alınmaz. */
    suspend fun ders(id: String, ad: String, baslangic: Long, saniye: Int, ses: java.io.File): String = withContext(Dispatchers.IO) {
        val istek = builder("/api/ders").post(ses.asRequestBody("audio/aac".toMediaType()))
            .header("Authorization", "Bearer ${settings.token ?: throw ApiException("Önce Ayarlar'dan PC ile eşleştir.", 401)}")
            .header("X-Ders-Id", id).header("X-Ders-Ad", android.net.Uri.encode(ad)).header("X-Ders-Baslangic", "$baslangic").header("X-Ders-Sn", "$saniye")
        try {
            client.newCall(istek.build()).execute().use {
                val govde = it.body?.string().orEmpty()
                if (!it.isSuccessful) throw ApiException(detail(govde) ?: "Hata: HTTP ${it.code}", it.code)
                runCatching { json.parseToJsonElement(govde).jsonObject["ad"]?.jsonPrimitive?.content }.getOrNull() ?: ad.ifBlank { "Ders" }
            }
        } catch (e: IOException) {
            throw ApiException(UNREACHABLE)
        }
    }

    /** Pilot'un bir adımı: ekranın yazılı özeti → komut satırları. */
    suspend fun pilot(request: String, done: List<String>, screen: String, first: Boolean): String =
        call("/api/pilot", json.encodeToString(PilotRequest.serializer(), PilotRequest(request, done, screen, first)), PilotResponse.serializer()).text

    suspend fun pilotStop() { call<Unit>("/api/pilot/stop", "{}", null) }

    /** Bir cevabın sesli hali (mp3). */
    suspend fun tts(messageId: Long): Speech {
        val (bytes, engine) = raw("/api/tts/$messageId", null, true)
        return Speech(bytes, engine)
    }

    /** Cevap gecikince çalınan kısa dolgu sesi ("Bir bakayım."). */
    suspend fun filler(n: Int): ByteArray = raw("/api/tts/phrase/$n", null, true).first

    /** Cevap sesinin kare başına yüksekliği (HUD konuşma animasyonu). */
    suspend fun ttsEnvelope(messageId: Long): Envelope =
        call("/api/tts/$messageId/envelope", null, Envelope.serializer())

    private suspend fun send(path: String, body: String?, auth: Boolean): ByteArray =
        raw(path, body?.toRequestBody(jsonType), auth).first

    /** Cevap gövdesi + X-Jarvis-TTS başlığı. */
    private suspend fun raw(path: String, body: okhttp3.RequestBody?, auth: Boolean, http: OkHttpClient = client): Pair<ByteArray, String?> = withContext(Dispatchers.IO) {
        val request = builder(path)
        if (body != null) request.post(body)
        if (auth) {
            val token = settings.token ?: throw ApiException("Önce Ayarlar'dan PC ile eşleştir.", 401)
            request.header("Authorization", "Bearer $token")
        }
        // Gövde okunurken de kopabilir (Wi-Fi ↔ mobil geçişi): IOException uygulamayı çökertmesin.
        try {
            http.newCall(request.build()).execute().use {
                val bytes = it.body?.bytes() ?: ByteArray(0)
                if (!it.isSuccessful) {
                    throw ApiException(detail(bytes.decodeToString()) ?: "Hata: HTTP ${it.code}", it.code)
                }
                bytes to it.header("X-Jarvis-TTS")
            }
        } catch (e: IOException) {
            throw ApiException(UNREACHABLE)
        }
    }

    /** Kayıtlı adres bozuksa (eski sürümde yazılmış olabilir) çökmek yerine söyler. */
    private fun builder(path: String): Request.Builder = try {
        Request.Builder().url(settings.serverUrl + path)
    } catch (e: IllegalArgumentException) {
        throw ApiException("PC adresi geçersiz. Ayarlar → PC adresi'nden düzelt.")
    }

    private fun detail(text: String): String? = runCatching {
        json.parseToJsonElement(text).jsonObject["detail"]?.jsonPrimitive?.content
    }.getOrNull()
}
