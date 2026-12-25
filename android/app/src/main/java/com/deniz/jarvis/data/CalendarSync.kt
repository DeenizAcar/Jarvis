package com.deniz.jarvis.data

import android.Manifest
import android.content.ContentUris
import android.content.Context
import android.content.pm.PackageManager
import android.provider.CalendarContract
import androidx.core.content.ContextCompat
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class CalendarEventDto(
    val title: String?,
    val begin: Long,
    val end: Long?,
    @SerialName("all_day") val allDay: Boolean,
    val location: String?,
    val calendar: String?,
    val id: Long = 0,
    val repeats: Boolean = false,
)

@Serializable
data class CalendarSyncRequest(
    val events: List<CalendarEventDto>,
    @SerialName("range_start") val rangeStart: Long,
    @SerialName("range_end") val rangeEnd: Long,
)

/**
 * Telefondaki TÜM takvimleri (Samsung + Google, filtre yok; brief §5.3) okuyup PC'ye gönderir.
 * Pencere: dünden 15 gün sonrasına. Tekrarlayan etkinlikler Instances tablosundan açılmış gelir.
 * İptal edilen ve davetine "hayır" denen etkinlikler atlanır.
 */
object CalendarSync {
    private const val DAY = 24L * 60 * 60 * 1000
    private const val MIN_INTERVAL = 5L * 60 * 1000

    fun hasPermission(context: Context) =
        ContextCompat.checkSelfPermission(context, Manifest.permission.READ_CALENDAR) == PackageManager.PERMISSION_GRANTED

    fun read(context: Context, now: Long = System.currentTimeMillis()): CalendarSyncRequest? {
        val start = now - DAY
        val end = now + 15 * DAY
        val uri = CalendarContract.Instances.CONTENT_URI.buildUpon().also {
            ContentUris.appendId(it, start)
            ContentUris.appendId(it, end)
        }.build()
        val cols = arrayOf(
            CalendarContract.Instances.TITLE,
            CalendarContract.Instances.BEGIN,
            CalendarContract.Instances.END,
            CalendarContract.Instances.ALL_DAY,
            CalendarContract.Instances.EVENT_LOCATION,
            CalendarContract.Instances.CALENDAR_DISPLAY_NAME,
            CalendarContract.Instances.STATUS,
            CalendarContract.Instances.SELF_ATTENDEE_STATUS,
            CalendarContract.Instances.EVENT_ID,
            CalendarContract.Instances.RRULE,
            CalendarContract.Instances.RDATE,
        )
        val events = mutableListOf<CalendarEventDto>()
        val cursor = runCatching {
            context.contentResolver.query(uri, cols, null, null, "${CalendarContract.Instances.BEGIN} ASC")
        }.getOrNull() ?: return null // okunamadı ≠ takvim boş
        cursor.use { c ->
            while (c.moveToNext() && events.size < 2000) {
                if (c.getInt(6) == CalendarContract.Events.STATUS_CANCELED) continue
                if (c.getInt(7) == CalendarContract.Attendees.ATTENDEE_STATUS_DECLINED) continue
                events += CalendarEventDto(
                    title = c.getString(0),
                    begin = c.getLong(1),
                    end = if (c.isNull(2)) null else c.getLong(2),
                    allDay = c.getInt(3) == 1,
                    location = c.getString(4)?.takeIf { it.isNotBlank() },
                    calendar = c.getString(5),
                    id = c.getLong(8),
                    repeats = !c.getString(9).isNullOrBlank() || !c.getString(10).isNullOrBlank(),
                )
            }
        }
        return CalendarSyncRequest(events, start, end)
    }

    /** İzin ve eşleşme varsa gönderir. Gönderilen etkinlik sayısını döndürür; atlandıysa null. */
    suspend fun sync(context: Context, settings: Settings, api: JarvisApi, force: Boolean = false): Int? {
        if (!hasPermission(context) || settings.token == null) return null
        val now = System.currentTimeMillis()
        if (!force && now - settings.lastCalendarSync < MIN_INTERVAL) return null
        val body = withContext(Dispatchers.IO) { read(context, now) } ?: throw ApiException("takvim okunamadı.")
        api.calendarSync(body)
        settings.lastCalendarSync = now
        return body.events.size
    }
}
