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
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody

@Serializable
data class PairRequest(val code: String, @SerialName("device_name") val deviceName: String)

@Serializable
data class PairResponse(val token: String)

@Serializable
data class ChatRequest(val text: String)

@Serializable
data class ChatResponse(
    val id: Long,
    val ok: Boolean,
    val speak: String,
    val display: String,
    val source: String,
    val intent: String? = null,
    val error: String? = null,
)

@Serializable
data class MessageDto(val id: Long, val role: String, val text: String, val source: String? = null)

@Serializable
data class FcmRequest(@SerialName("fcm_token") val fcmToken: String)

class ApiException(message: String, val status: Int = 0) : Exception(message)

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

    suspend fun messages(limit: Int = 100): List<MessageDto> =
        call("/api/messages?limit=$limit", null, ListSerializer(MessageDto.serializer()))

    suspend fun registerFcm(token: String) {
        call<Unit>("/api/devices/fcm", json.encodeToString(FcmRequest.serializer(), FcmRequest(token)), null)
    }

    private suspend fun <T> call(
        path: String,
        body: String?,
        serializer: KSerializer<T>?,
        auth: Boolean = true,
    ): T = withContext(Dispatchers.IO) {
        val request = Request.Builder().url(settings.serverUrl + path)
        if (body != null) request.post(body.toRequestBody(jsonType))
        if (auth) {
            val token = settings.token ?: throw ApiException("Önce Ayarlar'dan PC ile eşleştir.", 401)
            request.header("Authorization", "Bearer $token")
        }
        val response = try {
            client.newCall(request.build()).execute()
        } catch (e: IOException) {
            throw ApiException("PC'ye ulaşılamıyor. PC açık mı, Tailscale bağlı mı?")
        }
        response.use {
            val text = it.body?.string().orEmpty()
            if (!it.isSuccessful) throw ApiException(detail(text) ?: "Hata: HTTP ${it.code}", it.code)
            @Suppress("UNCHECKED_CAST")
            if (serializer == null) Unit as T else json.decodeFromString(serializer, text)
        }
    }

    private fun detail(text: String): String? = runCatching {
        json.parseToJsonElement(text).jsonObject["detail"]?.jsonPrimitive?.content
    }.getOrNull()
}
