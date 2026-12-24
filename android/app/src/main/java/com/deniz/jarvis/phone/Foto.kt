package com.deniz.jarvis.phone

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Matrix
import android.media.ExifInterface
import android.net.Uri
import androidx.core.content.FileProvider
import java.io.ByteArrayOutputStream
import java.io.File
import kotlin.math.max

/** Kameranın yazdığı tek geçici dosya ve PC'ye gidecek küçültülmüş hâli. */
object Foto {
    private const val KENAR = 1568 // Claude bundan büyüğünü zaten küçültür

    private fun dosya(ctx: Context) = File(File(ctx.cacheDir, "foto").apply { mkdirs() }, "cekilen.jpg")

    fun uri(ctx: Context): Uri = FileProvider.getUriForFile(ctx, "${ctx.packageName}.dosya", dosya(ctx))

    fun sil(ctx: Context) { dosya(ctx).delete() }

    /** (JPEG, sohbetteki küçük resim) ya da okunamadıysa null. Konum gibi fotoğraf bilgileri kopyalanmaz. */
    fun hazirla(ctx: Context, uri: Uri): Pair<ByteArray, Bitmap>? = runCatching {
        val o = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        ctx.contentResolver.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, o) }
        val yon = ctx.contentResolver.openInputStream(uri)?.use { ExifInterface(it).getAttributeInt(ExifInterface.TAG_ORIENTATION, 1) } ?: 1
        val kat = generateSequence(1) { it * 2 }.first { max(o.outWidth, o.outHeight) / (it * 2) < KENAR }
        val ham = ctx.contentResolver.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, BitmapFactory.Options().apply { inSampleSize = kat }) } ?: return null
        fun olcekle(b: Bitmap, kenar: Int, derece: Float): Bitmap {
            val s = (kenar.toFloat() / max(b.width, b.height)).coerceAtMost(1f)
            return Bitmap.createBitmap(b, 0, 0, b.width, b.height, Matrix().apply { postScale(s, s); postRotate(derece) }, true)
        }
        val b = olcekle(ham, KENAR, when (yon) { 3 -> 180f; 6 -> 90f; 8 -> 270f; else -> 0f })
        var kalite = 85
        var jpeg: ByteArray
        do { jpeg = ByteArrayOutputStream().also { b.compress(Bitmap.CompressFormat.JPEG, kalite, it) }.toByteArray(); kalite -= 15 } while (jpeg.size > 1_400_000 && kalite > 20)
        jpeg to olcekle(b, 480, 0f)
    }.getOrNull()
}
