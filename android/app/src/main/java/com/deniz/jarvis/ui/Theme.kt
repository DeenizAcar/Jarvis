package com.deniz.jarvis.ui

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.compositeOver
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.deniz.jarvis.data.Tema

/** "111,208,255" → renk (PC'deki ve HUD'daki tabloyla aynı yazım). */
fun rgb(s: String): Color = s.split(",").map { it.trim().toInt().coerceIn(0, 255) }.let { (r, g, b) -> Color(r, g, b) }

private val ZEMIN_JARVIS = Color(0xFF0B131F) // hud/index.html'deki BG ile aynı: sayfa kenarı belli olmasın
private val ZEMIN_ULTRON = Color(0xFF13090B)

/** Hep koyu; vurgu rengi moda ve seçilen küre rengine göre yumuşakça değişir. */
@Composable
fun JarvisTheme(tema: Tema = Tema(), content: @Composable () -> Unit) {
    @Composable
    fun gec(hedef: Color) = animateColorAsState(hedef, tween(900), label = "tema").value
    val ana = gec(rgb(tema.renkler[0]))
    val bant = gec(rgb(tema.renkler[1]))
    val vurgu = gec(rgb(tema.renkler[2]))
    val zemin = gec(if (tema.ultron) ZEMIN_ULTRON else ZEMIN_JARVIS)
    // Kırmızı temada hata ve kayıt rengi kehribar: vurgudan ayrılsın
    val hata = gec(if (tema.renk == "kırmızı") Color(0xFFFFC04D) else Color(0xFFFF7A70))
    val yazi = Color(0xFFEAF1F8)
    val kart = lerp(zemin, ana, 0.09f)
    val scheme = darkColorScheme(
        primary = ana, onPrimary = Color(0xFF0A0D12),
        primaryContainer = bant.copy(alpha = 0.42f).compositeOver(zemin), onPrimaryContainer = Color.White,
        secondary = vurgu, onSecondary = Color(0xFF0A0D12),
        secondaryContainer = lerp(zemin, ana, 0.2f), onSecondaryContainer = yazi,
        tertiary = vurgu, onTertiary = Color(0xFF0A0D12),
        background = zemin, onBackground = yazi, surface = zemin, onSurface = yazi,
        surfaceVariant = kart, onSurfaceVariant = lerp(yazi, zemin, 0.25f),
        surfaceContainerLowest = zemin, surfaceContainerLow = kart, surfaceContainer = kart,
        surfaceContainerHigh = lerp(zemin, ana, 0.12f), surfaceContainerHighest = lerp(zemin, ana, 0.16f),
        outline = lerp(zemin, ana, 0.55f), outlineVariant = lerp(zemin, ana, 0.28f),
        error = hata, onError = Color(0xFF1A0C05), errorContainer = hata.copy(alpha = 0.2f).compositeOver(zemin), onErrorContainer = yazi,
    )
    val koseler = Shapes(small = RoundedCornerShape(12.dp), medium = RoundedCornerShape(18.dp), large = RoundedCornerShape(24.dp), extraLarge = RoundedCornerShape(28.dp))
    MaterialTheme(colorScheme = scheme, shapes = koseler) {
        CompositionLocalProvider(LocalContentColor provides yazi, content = content)
    }
}

/** Yarı saydam cam yüzey: üstten ışık alan ince kenar, hafif vurgu tonu. [guc] büyüdükçe daha dolu. */
@Composable
fun Modifier.cam(shape: Shape, ton: Color = MaterialTheme.colorScheme.primary, guc: Float = 1f): Modifier = this
    .clip(shape)
    .background(Brush.verticalGradient(listOf(lerp(ton, Color.White, 0.35f).copy(alpha = (0.13f * guc).coerceAtMost(1f)), ton.copy(alpha = (0.055f * guc).coerceAtMost(1f)))))
    .border(1.dp, Brush.verticalGradient(listOf(lerp(ton, Color.White, 0.5f).copy(alpha = 0.38f), ton.copy(alpha = 0.1f))), shape)

@Composable
fun CamKart(modifier: Modifier = Modifier, ara: Dp = 8.dp, content: @Composable ColumnScope.() -> Unit) {
    Column(modifier.fillMaxWidth().cam(RoundedCornerShape(24.dp)).padding(18.dp), verticalArrangement = Arrangement.spacedBy(ara), content = content)
}
