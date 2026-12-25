package com.deniz.jarvis.data

import android.Manifest
import android.content.ContentUris
import android.content.ContentValues
import android.content.Context
import android.content.pm.PackageManager
import android.provider.CalendarContract.Calendars
import android.provider.CalendarContract.Events
import android.provider.CalendarContract.Reminders
import androidx.core.content.ContextCompat
import org.json.JSONArray
import org.json.JSONObject

/**
 * "Takvimden … sil" (25 Ara): PC hangi etkinliğin silineceğini kimliğiyle söyler, telefon siler ve silineni saklar;
 * "takvimi geri al" son silinenleri yeniden ekler. Tekrarlayan ve salt okunur takvimdeki etkinliklere dokunmaz.
 */
object TakvimSil {
    private const val DOSYA = "takvim_silinen"
    private val METIN = arrayOf(
        Events.TITLE, Events.DESCRIPTION, Events.EVENT_LOCATION, Events.EVENT_TIMEZONE, Events.EVENT_END_TIMEZONE,
    )
    private val SAYI = arrayOf(
        Events.CALENDAR_ID, Events.DTSTART, Events.DTEND, Events.ALL_DAY, Events.EVENT_COLOR_KEY, Events.AVAILABILITY,
        Events.ACCESS_LEVEL, Events.HAS_ALARM,
    )

    fun izinli(c: Context) =
        ContextCompat.checkSelfPermission(c, Manifest.permission.WRITE_CALENDAR) == PackageManager.PERMISSION_GRANTED

    fun sil(c: Context, ids: List<Long>): Int {
        if (!izinli(c) || ids.isEmpty()) return 0
        val silinen = JSONArray()
        val kutu = c.getSharedPreferences(DOSYA, Context.MODE_PRIVATE)
        for (id in ids.distinct().take(50)) {
            val e = oku(c, id) ?: continue
            val yeni = JSONArray(silinen.toString()).put(e)
            // Önce sakla, sonra sil: arada uygulama ölürse geri alma yine çalışsın
            if (!kutu.edit().putString("son", yeni.toString()).commit()) break
            if (c.contentResolver.delete(ContentUris.withAppendedId(Events.CONTENT_URI, id), null, null) > 0) silinen.put(e)
        }
        kutu.edit().putString("son", silinen.toString()).commit()
        return silinen.length()
    }

    private fun oku(c: Context, id: Long): JSONObject? {
        val cols = METIN + SAYI + arrayOf(Events.RRULE, Events.RDATE, Calendars.CALENDAR_ACCESS_LEVEL)
        return c.contentResolver.query(ContentUris.withAppendedId(Events.CONTENT_URI, id), cols, null, null, null)?.use { k ->
            if (!k.moveToFirst()) return null
            val i = METIN.size + SAYI.size
            if (!k.getString(i).isNullOrBlank() || !k.getString(i + 1).isNullOrBlank()) return null
            if (k.getInt(i + 2) < Calendars.CAL_ACCESS_CONTRIBUTOR) return null
            JSONObject().apply {
                METIN.forEachIndexed { n, ad -> if (!k.isNull(n)) put(ad, k.getString(n)) }
                SAYI.forEachIndexed { n, ad -> if (!k.isNull(METIN.size + n)) put(ad, k.getString(METIN.size + n)) }
                put("hatirlatma", hatirlatmalar(c, id))
            }
        }
    }

    private fun hatirlatmalar(c: Context, id: Long): JSONArray {
        val out = JSONArray()
        c.contentResolver.query(
            Reminders.CONTENT_URI, arrayOf(Reminders.MINUTES, Reminders.METHOD), "${Reminders.EVENT_ID}=?", arrayOf("$id"), null,
        )?.use { while (it.moveToNext()) out.put(JSONArray().put(it.getInt(0)).put(it.getInt(1))) }
        return out
    }

    fun geri(c: Context): Int {
        if (!izinli(c)) return 0
        val kutu = c.getSharedPreferences(DOSYA, Context.MODE_PRIVATE)
        val hepsi = JSONArray(kutu.getString("son", "[]"))
        val kalan = JSONArray()
        var n = 0
        for (i in 0 until hepsi.length()) {
            val e = hepsi.getJSONObject(i)
            val v = ContentValues().apply { (METIN + SAYI).forEach { if (e.has(it)) put(it, e.getString(it)) } }
            val yeni = runCatching { c.contentResolver.insert(Events.CONTENT_URI, v) }.getOrNull()
            if (yeni == null) { kalan.put(e); continue }
            n++
            val h = e.optJSONArray("hatirlatma") ?: continue
            for (j in 0 until h.length()) runCatching {
                c.contentResolver.insert(Reminders.CONTENT_URI, ContentValues().apply {
                    put(Reminders.EVENT_ID, ContentUris.parseId(yeni))
                    put(Reminders.MINUTES, h.getJSONArray(j).getInt(0))
                    put(Reminders.METHOD, h.getJSONArray(j).getInt(1))
                })
            }
        }
        kutu.edit().putString("son", kalan.toString()).commit()
        return n
    }
}
