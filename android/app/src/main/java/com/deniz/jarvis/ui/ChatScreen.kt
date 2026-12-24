package com.deniz.jarvis.ui

import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.lerp
import androidx.activity.result.PickVisualMediaRequest
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.ui.draw.scale
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.onClick
import androidx.compose.ui.semantics.semantics
import androidx.core.content.ContextCompat
import com.deniz.jarvis.R
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp

@Composable
fun ChatScreen(vm: MainViewModel, onOpenSettings: () -> Unit) {
    val listState = rememberLazyListState()
    val send: () -> Unit = { if (vm.send(vm.draft)) vm.draft = "" }

    LaunchedEffect(vm.items.size, vm.sending) {
        val count = vm.items.size + if (vm.sending) 1 else 0
        if (count > 0) listState.animateScrollToItem(count - 1)
    }

    Column(Modifier.fillMaxSize()) {
        if (!vm.paired) {
            Box(
                Modifier
                    .padding(16.dp)
                    .fillMaxWidth()
                    .cam(MaterialTheme.shapes.large, guc = 1.4f)
                    .clickable(onClick = onOpenSettings)
            ) {
                Text("PC ile henüz eşleşmedin. Eşleştirmek için dokun.", Modifier.padding(16.dp))
            }
        }
        LazyColumn(
            state = listState,
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth(),
            contentPadding = PaddingValues(12.dp, 26.dp, 12.dp, 12.dp), // üstte bağlantı noktasına yer
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            items(vm.items, key = { it.key }) { item ->
                Box(Modifier.animateItem()) { Bubble(item, speaking = vm.speakingKey == item.key, onSpeak = { vm.speak(item) }) }
            }
            if (vm.sending) item(key = "typing") { Box(Modifier.animateItem()) { Typing(vm.tema.ad) } }
        }
        vm.voiceHint?.let {
            Text(
                it,
                Modifier.padding(horizontal = 16.dp),
                color = MaterialTheme.colorScheme.error,
                style = MaterialTheme.typography.bodySmall,
            )
        }
        Row(
            Modifier
                .fillMaxWidth()
                .padding(horizontal = 8.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (vm.recording) {
                Text(
                    "Dinliyorum… bırakınca gönderilir",
                    Modifier
                        .weight(1f)
                        .padding(horizontal = 12.dp),
                    color = MaterialTheme.colorScheme.primary,
                )
            } else {
                OutlinedTextField(
                    value = vm.draft,
                    onValueChange = { vm.draft = it },
                    modifier = Modifier.weight(1f),
                    placeholder = { Text(if (vm.tema.ultron) "Ultron'a yaz…" else "Jarvis'e yaz…") },
                    shape = RoundedCornerShape(28.dp),
                    colors = OutlinedTextFieldDefaults.colors(
                        unfocusedContainerColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.07f),
                        focusedContainerColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.1f),
                        unfocusedBorderColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.25f),
                        focusedBorderColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.7f),
                    ),
                    maxLines = 4,
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Send),
                    keyboardActions = KeyboardActions(onSend = { send() }),
                )
            }
            if (!vm.recording) KameraDugmesi(vm)
            if (vm.draft.isNotBlank() && !vm.recording) {
                IconButton(onClick = { send() }, enabled = !vm.sending) {
                    Icon(Icons.AutoMirrored.Filled.Send, contentDescription = "Gönder")
                }
            } else {
                Spacer(Modifier.width(8.dp))
                MicButton(vm)
            }
        }
    }
}

/** Fotoğraf çek ya da galeriden seç; kutuda yazı varsa soru odur. */
@Composable
private fun KameraDugmesi(vm: MainViewModel) {
    var acik by remember { mutableStateOf(false) }
    val sec = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri -> if (uri != null) vm.fotoGeldi(uri) else vm.fotoVazgecildi() }
    Box {
        IconButton(onClick = { acik = true }, enabled = vm.paired && !vm.sending) {
            Icon(painterResource(R.drawable.ic_camera), contentDescription = "Fotoğraf göster")
        }
        DropdownMenu(expanded = acik, onDismissRequest = { acik = false }) {
            DropdownMenuItem(text = { Text("Fotoğraf çek") }, onClick = { acik = false; vm.cek(vm.draft); vm.draft = "" })
            DropdownMenuItem(text = { Text("Galeriden seç") }, onClick = {
                acik = false
                vm.fotoSorusu(vm.draft); vm.draft = ""
                sec.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
            })
        }
    }
}

/** Bas-konuş hareketi (mikrofon butonu ve HUD ekranı ortak kullanır). İzin yoksa önce izin ister. */
@Composable
fun Modifier.pushToTalk(vm: MainViewModel, enabled: Boolean): Modifier {
    val context = LocalContext.current
    val askMic = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { }
    // TalkBack basılı tutamaz: çift dokunuş kaydı başlatır, bir daha dokununca gönderir
    return semantics {
        onClick(label = if (vm.recording) "Kaydı bitir ve gönder" else "Konuşmaya başla") {
            if (vm.recording) vm.finishRecording() else if (enabled) vm.startRecording()
            true
        }
    }.pointerInput(enabled) {
        if (!enabled) return@pointerInput
        detectTapGestures(onPress = {
            val granted = ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) ==
                PackageManager.PERMISSION_GRANTED
            if (!granted) {
                askMic.launch(Manifest.permission.RECORD_AUDIO)
                return@detectTapGestures
            }
            // Kısa bekleme: yana kaydırma (sayfa geçişi) ya da dokunup bırakma kayıt başlatmasın.
            if (kotlinx.coroutines.withTimeoutOrNull(150) { tryAwaitRelease() } != null) return@detectTapGestures
            vm.startRecording()
            var released = false
            try {
                released = tryAwaitRelease()
            } finally { // ekran dönerse/sayfa kapanırsa hareket yarıda kesilir: mikrofon açık kalmasın
                vm.finishRecording(cancel = !released)
            }
        })
    }
}

/** Bas-konuş: basılı tutarken kaydeder, bırakınca gönderir. */
@Composable
private fun MicButton(vm: MainViewModel) {
    val enabled = vm.paired && !vm.sending
    val colors = MaterialTheme.colorScheme
    // Kayıt sırasında ses seviyesine göre büyür.
    val scale by animateFloatAsState(if (vm.recording) 1.15f + vm.micLevel * 0.5f else 1f, label = "mic")
    Box(
        Modifier
            .size(56.dp)
            .drawBehind { // çevresinde yumuşak ışık
                if (enabled || vm.recording) {
                    val r = size.minDimension * 0.85f
                    drawCircle(Brush.radialGradient(listOf((if (vm.recording) colors.error else colors.primary).copy(alpha = 0.45f), Color.Transparent), center, r), r)
                }
            }
            .scale(scale)
            .clip(CircleShape)
            .background(
                when {
                    vm.recording -> colors.error
                    enabled -> colors.primary
                    else -> colors.surfaceVariant
                }.let { Brush.verticalGradient(listOf(lerp(it, Color.White, 0.28f), it)) }
            )
            .pushToTalk(vm, enabled),
        contentAlignment = Alignment.Center,
    ) {
        Icon(
            painterResource(R.drawable.ic_mic),
            contentDescription = "Konuşmak için basılı tut",
            tint = if (vm.recording) colors.onError else if (enabled) colors.onPrimary else colors.onSurfaceVariant,
        )
    }
}

@Composable
private fun Bubble(item: ChatItem, speaking: Boolean, onSpeak: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    val fg = if (item.fromUser) colors.onPrimaryContainer else colors.onSurface
    // Konuşanın tarafındaki alt köşe sivri; Deniz'in balonu daha dolu cam
    val sekil = if (item.fromUser) RoundedCornerShape(22.dp, 22.dp, 6.dp, 22.dp) else RoundedCornerShape(22.dp, 22.dp, 22.dp, 6.dp)
    val cam = Modifier.cam(sekil, if (item.failed) colors.error else colors.primary, if (item.fromUser) 2.8f else if (item.failed) 1.6f else 1f)
    Row(
        Modifier.fillMaxWidth(),
        horizontalArrangement = if (item.fromUser) Arrangement.End else Arrangement.Start,
    ) {
        Column(
            Modifier
                .widthIn(max = 320.dp)
                .then(cam)
                .padding(horizontal = 16.dp, vertical = 11.dp)
        ) {
            item.photo?.let {
                Image(it, contentDescription = "Çektiğin fotoğraf", Modifier.padding(bottom = 6.dp).clip(RoundedCornerShape(10.dp)))
            }
            SelectionContainer {
                Text(boldMarkdown(item.text), color = fg, style = MaterialTheme.typography.bodyLarge)
            }
            if (!item.fromUser && item.source != null) {
                val label = when (item.source) {
                    "claude" -> "Claude"
                    "router" -> "Hızlı komut"
                    "telefon" -> "Telefon"
                    "gemma" -> "Telefondaki model"
                    else -> "Hata"
                }
                val voice = when (item.voice) {
                    null -> ""
                    "elevenlabs" -> " · ses: ElevenLabs"
                    else -> " · ses: yedek (${item.voice})"
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(label + voice, color = fg.copy(alpha = 0.6f), style = MaterialTheme.typography.labelSmall)
                    if (item.serverId != null && !item.failed) {
                        IconButton(onClick = onSpeak, modifier = Modifier.size(32.dp)) {
                            Icon(
                                painterResource(if (speaking) R.drawable.ic_stop else R.drawable.ic_volume),
                                contentDescription = if (speaking) "Durdur" else "Sesli oku",
                                tint = fg.copy(alpha = 0.8f),
                                modifier = Modifier.size(18.dp),
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun Typing(ad: String) {
    val nabiz = rememberInfiniteTransition(label = "nabiz")
    val t by nabiz.animateFloat(0f, 1f, infiniteRepeatable(tween(700), RepeatMode.Reverse), label = "nabiz")
    val renk = MaterialTheme.colorScheme.primary
    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.cam(CircleShape).padding(horizontal = 14.dp, vertical = 9.dp)) {
        Box(Modifier.size(12.dp).graphicsLayer { alpha = 0.4f + 0.6f * t; scaleX = 0.7f + 0.3f * t; scaleY = scaleX }.background(renk, CircleShape))
        Spacer(Modifier.width(10.dp))
        Text("$ad düşünüyor…", style = MaterialTheme.typography.bodyMedium)
    }
}

/** Claude'un display alanındaki **kalın** işaretlerini kalın yazıya çevirir. */
private fun boldMarkdown(text: String): AnnotatedString = buildAnnotatedString {
    text.split("**").forEachIndexed { i, part ->
        if (i % 2 == 1) withStyle(SpanStyle(fontWeight = FontWeight.Bold)) { append(part) } else append(part)
    }
}
