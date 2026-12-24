package com.deniz.jarvis.pilot

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.annotation.SuppressLint
import android.app.KeyguardManager
import android.content.Intent
import android.graphics.Color
import android.graphics.Path
import android.graphics.PixelFormat
import android.graphics.Rect
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.PowerManager
import android.os.SystemClock
import android.view.Gravity
import android.view.KeyEvent
import android.view.WindowManager
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import android.view.accessibility.AccessibilityWindowInfo
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import com.deniz.jarvis.data.ApiException
import com.deniz.jarvis.phone.Telefon
import java.util.concurrent.SynchronousQueue
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.async
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking

/** Bir ekran → sıradaki komutlar (PC'deki Claude). ilk = yeni görev. */
typealias PilotBeyni = suspend (istek: String, yapilan: List<String>, ekran: String, ilk: Boolean) -> String

/**
 * Telefonda Pilot: ekranı numaralı liste olarak okur, sıradaki adımı PC'deki Claude'a sorar, yapar.
 * Android bunu ancak Deniz Erişilebilirlik ayarından açınca başlatır; uygulama iş vermedikçe hiçbir şey okumaz.
 * Jarvis modunda gönderme, silme, arama gibi dokunuşlar üstteki şeritte Evet bekler; Ultron modunda yalnız ödeme sorulur. Durdurmak: DUR ya da iki kez ses kısma.
 *
 * Open Ultron'daki PilotService.kt'den uyarlandı (Apache 2.0); o da OpenPhoneUse'dan (MIT, (c) 2026 joungminsung).
 * Ayrıntı: android/UCUNCU-TARAF.md. Değişenler: Türkçe, beyin PC'de, şifre/kart alanı ve banka sayfası olan ekran hiç okunmaz.
 */
class PilotService : AccessibilityService() {
    private class Oge(val node: AccessibilityNodeInfo, val etiket: String, val pkg: String)
    private class Ekran(val pkg: String, val text: String, val items: List<Oge>, /** kısaltılmamış: ödeme sözü en altta olabilir */ val tam: String)
    private class Durdu(why: String) : Exception(why)

    private val main = Handler(Looper.getMainLooper())
    private val ag = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    @Volatile private var sonOlay = 0L
    @Volatile private var durdu = ""
    @Volatile var calisiyor = false
        private set
    private var sesTusu = 0L
    private var gezilecek = 0
    private var serit: LinearLayout? = null
    private val cevaplar = SynchronousQueue<Boolean>()
    /** Şu an Ultron modu mu: her riskli dokunuşta PC'ye yeniden sorulur, cevap yoksa false. */
    @Volatile private var ultron: () -> Boolean = { false }
    @Volatile private var ad = "Jarvis"
    @Volatile private var renk = Color.parseColor("#FF5CC8FF")

    override fun onServiceConnected() { acik = this }
    override fun onUnbind(intent: Intent?): Boolean { acik = null; durdur("Pilot kapatıldı."); return super.onUnbind(intent) }
    override fun onInterrupt() = durdur("Android beni durdurdu.")
    override fun onAccessibilityEvent(event: AccessibilityEvent?) { sonOlay = SystemClock.uptimeMillis() }

    override fun onKeyEvent(event: KeyEvent): Boolean {
        if (calisiyor && event.action == KeyEvent.ACTION_DOWN && event.keyCode == KeyEvent.KEYCODE_VOLUME_DOWN && event.repeatCount == 0) {
            if (event.eventTime - sesTusu < 700) durdur("İki kez ses kısmaya bastın, durdum.")
            sesTusu = event.eventTime
        }
        return false // ses yine değişir
    }

    fun durdur(neden: String) {
        if (!calisiyor) return
        durdu = neden
        cevaplar.offer(false)
    }

    /** İşi yapar (ana iş parçacığı dışında çağır) ve Deniz'e ne söyleneceğini döndürür. */
    fun uc(istek: String, ad: String, renk: Int, ultron: () -> Boolean, beyin: PilotBeyni): String = calis(ad, renk, ultron) { sur(istek, beyin) }

    /** WhatsApp mesajı: Claude'suz ve PC'siz. Sohbeti yazı hazır açar, kutuda tam bu metin varken Gönder'e basar. */
    fun whatsapp(kisi: String, no: String, metin: String, ad: String, renk: Int, ultron: () -> Boolean): String = calis(ad, renk, ultron) {
        if (!PilotKurallari.yazilabilir(metin)) throw Durdu("Mesajda kart numarasına benzeyen bir şey var, sen yaz.")
        goster("$kisi için WhatsApp açılıyor", listOf("DUR"))
        bak()
        try { startActivity(Telefon.whatsapp(no, metin).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) } catch (_: Exception) { throw Durdu("WhatsApp'ı açamadım.") }
        gonderDugmesi(metin, 12_000) ?: throw Durdu("WhatsApp'ı açtım ama $kisi sohbetinde gönder düğmesini bulamadım. Mesaj yazılıysa sen gönder.")
        if (!ultron() && !evet("$kisi: \"${metin.take(120)}\" göndereyim mi?")) throw Durdu("Tamam, göndermedim.")
        // Beklerken sohbet değişmiş olabilir: yeniden bul
        val dugme = gonderDugmesi(metin, 2_000) ?: throw Durdu("Ekran değişti, göndermedim.")
        if (!bas(dugme) && !dokun(dugme)) throw Durdu("Gönder düğmesine basamadım. Mesaj yazılı, sen gönder.")
        val t = SystemClock.uptimeMillis()
        while (SystemClock.uptimeMillis() - t < 4_000) {
            SystemClock.sleep(200)
            if (kutu()?.let { yazi(it) != metin.trim() } == true) return@calis "$kisi kişisine \"${metin.take(80)}\" yazdım."
        }
        "Gönder'e bastım ama mesaj hâlâ kutuda duruyor, bir bak."
    }

    private fun kok() = rootInActiveWindow?.takeIf { it.packageName == WP } ?: windows.firstNotNullOfOrNull { w -> w.root?.takeIf { it.packageName == WP } }
    private fun kutu() = kok()?.findAccessibilityNodeInfosByViewId("$WP:id/entry")?.firstOrNull { it.isVisibleToUser }
    private fun yazi(n: AccessibilityNodeInfo) = if (n.isShowingHintText) "" else n.text?.toString()?.trim() ?: ""

    private fun gonderDugmesi(metin: String, sure: Long): AccessibilityNodeInfo? {
        val t = SystemClock.uptimeMillis()
        while (SystemClock.uptimeMillis() - t < sure) {
            bak()
            if (kutu()?.let(::yazi) == metin.trim()) kok()?.let { k ->
                val n = k.findAccessibilityNodeInfosByViewId("$WP:id/send").ifEmpty { listOf("Gönder", "Send").flatMap { s -> k.findAccessibilityNodeInfosByText(s).filter { it.contentDescription?.toString() == s } } }
                n.firstOrNull { it.isVisibleToUser && it.isEnabled }?.let { return it }
            }
            SystemClock.sleep(200)
        }
        return null
    }

    private fun calis(ad: String, renk: Int, ultron: () -> Boolean, ne: () -> String): String {
        synchronized(this) {
            if (calisiyor) return "Zaten telefonu kullanıyorum. Önce DUR'a bas."
            calisiyor = true
            durdu = ""
            this.ad = ad; this.renk = renk; this.ultron = ultron
        }
        val said = try { ne() } catch (e: Durdu) { e.message!! } catch (e: ApiException) { e.message ?: "PC cevap vermedi." }
            catch (_: Exception) { "Pilot bir sorunla karşılaştı, durdum." }
        calisiyor = false
        goster(said, null)
        main.postDelayed({ if (!calisiyor) gizle() }, 8000)
        return said
    }

    private fun sur(istek: String, beyin: PilotBeyni): String {
        val did = ArrayList<String>()
        var last = ""
        var same = 0
        var suphe = false
        repeat(TUR) { tur ->
            goster("Bakıyorum", listOf("DUR"))
            var ekran = oku()
            if (ekran.items.isEmpty() && ekran.pkg != packageName) // oku() 5 sn boyunca baktı
                return if (did.isEmpty() && ekran.pkg.isEmpty()) "Android ekranı bana göstermiyor. Erişilebilirlik ayarında Jarvis Pilot'u kapatıp yeniden aç."
                else "Bu ekranı göremiyorum, Android gizli tutuyor. Bu kısmı sen yap."
            val cevap = sor(beyin, istek, did.takeLast(12), ekran.text, tur == 0)
            var acted = false
            for (line in PilotKurallari.komutlar(cevap)) {
                val step = PilotKurallari.oku(line) ?: continue
                bak()
                if (step.cmd == "done") {
                    if (acted) break // bir şey yaptıktan hemen sonra "bitti" deme: önce sonuca bak
                    val yok = PilotKurallari.kanitsiz(step.text, ekran.text) ?: return step.text
                    if (suphe) return "${step.text.trimEnd('.')}. Ama ekranda $yok göremiyorum, sen de bir bak."
                    suphe = true
                    did.add("done -> NOT accepted: the screen doesn't show $yok. Read what it shows, and do it again if it's wrong")
                    acted = true
                    break
                }
                same = if (line.trim() + ekran.text == last) same + 1 else 1
                last = line.trim() + ekran.text
                if (same >= 3) return "Aynı adımı üç kez denedim, ekran değişmedi; durdum."
                goster(anlat(step), listOf("DUR"))
                val sonuc = yap(step, ekran)
                did.add("${line.trim().take(120)} -> $sonuc")
                acted = true
                durul()
                if (step.cmd == "type" || step.cmd == "wait") continue
                // Tuş takımı düğmelerini korur, sıradaki dokunuş hâlâ aynı yeri gösterir. Değilse: yeni ekran, yeni numaralar.
                val simdi = if (step.cmd == "click") oku() else break
                if (simdi.pkg != ekran.pkg || !PilotKurallari.ayniDugmeler(ekran.items.map { it.etiket }, simdi.items.map { it.etiket })) break
                ekran = simdi
            }
            if (!acted) return "Sonraki adımı bulamadım, durdum."
        }
        return "$TUR ekran sonra durdum. Yarım kaldıysa kaldığı yerden devam etmemi söyle."
    }

    private fun anlat(a: PilotKurallari.Adim) = when (a.cmd) {
        "open" -> "${a.text} açılıyor"; "click" -> "Dokunuyorum: ${a.text.ifEmpty { "#${a.id}" }}"; "type" -> "Yazıyorum: ${a.text}"
        "scroll" -> "Kaydırıyorum"; "wait" -> "Bekliyorum"
        else -> when (a.text) { "back" -> "Geri"; "home" -> "Ana ekran"; "enter" -> "Enter"; else -> "Bildirimler" }
    }.take(60)

    private fun bak() {
        if (durdu.isNotEmpty()) throw Durdu(durdu)
        if (!getSystemService(PowerManager::class.java).isInteractive || getSystemService(KeyguardManager::class.java).isKeyguardLocked)
            throw Durdu("Telefon kilitlendi, durdum.")
    }

    // ── Okuma ──
    /** Geçiş animasyonunda ekran boş görünebilir: önce yeniden bak. */
    private fun oku(): Ekran {
        repeat(7) { birKezOku().let { if (it.items.isNotEmpty()) return it }; SystemClock.sleep(700) }
        return birKezOku()
    }

    private fun birKezOku(): Ekran {
        bak()
        val items = ArrayList<Oge>()
        val out = StringBuilder()
        var on = ""
        gezilecek = 1500
        val seen = HashSet<String>()
        for (w in windows) { // en üstteki pencere önce gelir
            if (w.type == AccessibilityWindowInfo.TYPE_INPUT_METHOD || w.type == AccessibilityWindowInfo.TYPE_ACCESSIBILITY_OVERLAY) continue
            val root = w.root ?: continue
            val pkg = root.packageName?.toString() ?: continue
            if (w.type != AccessibilityWindowInfo.TYPE_APPLICATION && !w.isActive) continue // durum ve gezinme çubuğu
            kapi(pkg)
            if (on.isEmpty() || w.isActive) on = pkg
            if (pkg == packageName) { out.append("(Jarvis itself is in front: open the app you need)\n"); continue }
            out.append("App: ${ad(pkg)}\n")
            gez(root, pkg, items, out, seen)
        }
        if (out.isEmpty()) out.append("(this screen shows me no buttons or text)")
        return Ekran(on, PilotKurallari.liste(out.toString()).take(9000), items, out.toString())
    }

    private fun gez(n: AccessibilityNodeInfo, pkg: String, items: MutableList<Oge>, out: StringBuilder, seen: MutableSet<String>) {
        if (items.size >= 120 || --gezilecek < 0) return
        if (!n.isVisibleToUser) {
            // Compose'un gömülü görünümleri (Messages'ın yazma kutusu) "görünmez" bir kapsayıcının içinde durur
            for (i in 0 until n.childCount.coerceAtMost(12)) n.getChild(i)?.let { gez(it, pkg, items, out, seen) }
            return
        }
        // PC'deki ajanla aynı kural (23 Ara, Deniz): şifre ya da kart alanı olan ekrandan hiçbir şey gönderilmez
        if (n.isPassword) throw Durdu("Bu ekranda şifre alanı var, bakmıyorum. O kısmı sen yap.")
        if (n.isEditable && PilotKurallari.kartAlani("${kendi(n)} ${n.hintText ?: ""}")) throw Durdu("Bu ekran kart bilgisi istiyor, bakmıyorum. O kısmı sen yap.")
        if (kod(n) in ADRES && PilotKurallari.yasakAdres(n.text?.toString() ?: "")) throw Durdu(UZAK)
        val own = kendi(n)
        val use = n.isClickable || n.isEditable || n.isCheckable
        if (use || n.isScrollable) {
            val etiket = own.ifEmpty { if (use) ici(n) else "" }
            val kind = when { n.isEditable -> "field"; n.isCheckable -> "switch"; n.isClickable -> "button"; else -> "scroll area" }
            items.add(Oge(n, etiket, pkg))
            out.append("#${items.size} $kind \"${PilotKurallari.ort(etiket.ifEmpty { kod(n) })}\"")
            if (n.isEditable && !n.text.isNullOrEmpty() && !n.isShowingHintText) out.append(" = \"${PilotKurallari.ort(n.text.toString().take(200))}\"")
            if (n.isCheckable) out.append(if (n.isChecked) " on" else " off")
            if (n.isSelected) out.append(" selected")
            if (!n.isEnabled) out.append(" greyed out")
            out.append('\n')
            seen.add(etiket)
        } else if (own.isNotEmpty() && seen.none { own in it }) {
            out.append("text \"${PilotKurallari.ort(own)}\"\n")
        }
        for (i in 0 until n.childCount) n.getChild(i)?.let { gez(it, pkg, items, out, seen) }
    }

    private fun kendi(n: AccessibilityNodeInfo): String {
        val words = if (n.isEditable) n.contentDescription ?: n.hintText ?: n.text?.takeIf { n.isShowingHintText } else n.contentDescription?.takeIf { it.isNotBlank() } ?: n.text
        return words?.toString()?.replace(Regex("\\s+"), " ")?.trim()?.take(120) ?: ""
    }

    /** Bir satırın sözleri çocuklarındadır. */
    private fun ici(n: AccessibilityNodeInfo, derin: Int = 0): String {
        if (derin > 4) return ""
        val parts = ArrayList<String>()
        for (i in 0 until n.childCount) {
            val c = n.getChild(i) ?: continue
            if (c.isVisibleToUser && !c.isPassword) (kendi(c).ifEmpty { ici(c, derin + 1) }).takeIf { it.isNotEmpty() }?.let { parts.add(it) }
        }
        return parts.joinToString(", ").take(160)
    }

    private fun kod(n: AccessibilityNodeInfo) = n.viewIdResourceName?.substringAfterLast('/') ?: ""

    private fun ad(pkg: String) = try { packageManager.getApplicationLabel(packageManager.getApplicationInfo(pkg, 0)).toString() } catch (_: Exception) { pkg }

    private fun kapi(pkg: String) { if (PilotKurallari.yasak(pkg, ad(pkg))) throw Durdu(UZAK) }

    // ── Yapma ──
    private fun yap(s: PilotKurallari.Adim, ekran: Ekran): String {
        val item = if (s.cmd == "click") {
            val (at, sorun) = PilotKurallari.sec(ekran.items.map { PilotKurallari.ort(it.etiket.ifEmpty { kod(it.node) }) }, s.id, s.text)
            ekran.items[at ?: return sorun]
        } else s.id?.let { ekran.items.getOrNull(it - 1) ?: return "there is no #$it" }
        if (item != null && (!item.node.refresh() || !item.node.isVisibleToUser)) return "#${s.id} is gone, look again"
        if (item != null) kapi(item.pkg)
        return when (s.cmd) {
            "open" -> ac(s.text)
            "click" -> {
                val n = item!!.node
                if (n.isPassword) return "that is a password box: only the user may touch it"
                val etiket = kendi(n).ifEmpty { ici(n) } // önceki hâli değil, şu anki
                val taslak = ekran.items.any { it.node.isEditable && it.node.refresh() && !it.node.isShowingHintText && !it.node.text.isNullOrBlank() && !PilotKurallari.enterGuvenli(it.etiket, kod(it.node)) }
                if (!n.isEditable && sorulsun(etiket, kod(n)) { PilotKurallari.riskli(etiket, kod(n), taslak, item.pkg) } && !evet("${ad(item.pkg)}: \"${etiket.ifEmpty { "adsız düğme" }}\" düğmesine basayım mı?"))
                    throw Durdu("Tamam, yapmadım.")
                if (n.refresh() && (bas(n) || dokun(n))) "tapped \"${PilotKurallari.ort(etiket)}\"" else "the tap didn't work"
            }
            "type" -> {
                val n = item!!.node
                if (n.isPassword) throw Durdu("Burası şifre alanı, sen doldur.")
                if (!PilotKurallari.yazilabilir(s.text)) throw Durdu("Bu bir kart numarasına benziyor, sen yaz.")
                if (!n.isEditable) return "#${s.id} is not a field"
                n.performAction(AccessibilityNodeInfo.ACTION_FOCUS)
                if (n.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, Bundle().apply { putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, s.text) })) "ok" else "typing didn't work"
            }
            "press" -> when (s.text) {
                "enter" -> enter()
                else -> if (performGlobalAction(when (s.text) { "back" -> GLOBAL_ACTION_BACK; "home" -> GLOBAL_ACTION_HOME; else -> GLOBAL_ACTION_NOTIFICATIONS })) "ok" else "that didn't work"
            }
            "scroll" -> {
                val hedef = item?.node ?: ekran.items.map { it.node }.filter { it.isScrollable }.maxByOrNull { val r = Rect(); it.getBoundsInScreen(r); r.width() * r.height() }
                    ?: return "nothing scrolls here"
                val yon = if (s.text == "up") AccessibilityNodeInfo.ACTION_SCROLL_BACKWARD else AccessibilityNodeInfo.ACTION_SCROLL_FORWARD
                if (!hedef.performAction(yon)) return "it doesn't scroll further"
                // Liste bir sayfa kayar, web sayfası yalnız beşte biri kadar
                if (hedef.className?.contains("WebView") == true) repeat(2) { SystemClock.sleep(150); hedef.performAction(yon) }
                "ok"
            }
            else -> { SystemClock.sleep(s.text.toLong()); "ok" }
        }
    }

    /** Ödeme iki modda da sorulur; öteki riskli işler yalnız Jarvis'te. Ekrana yeniden bakılır: beklerken ödeme sayfası açılmış olabilir. */
    private fun sorulsun(etiket: String, kod: String, riskli: () -> Boolean): Boolean {
        if (PilotKurallari.odemeRiski(etiket, kod, birKezOku().tam)) return true
        return riskli() && !ultron().also { bak() }
    }

    private fun enter(): String {
        val f = findFocus(AccessibilityNodeInfo.FOCUS_INPUT) ?: return "no field is selected"
        kapi(f.packageName?.toString() ?: "")
        if (f.isPassword) throw Durdu("Burası şifre alanı, sen bitir.")
        if (Build.VERSION.SDK_INT < 30) return "Enter isn't available on this phone: tap the button instead"
        if (!PilotKurallari.enterGuvenli(kendi(f), kod(f)) && sorulsun("", kod(f)) { true } && !evet("${ad(f.packageName.toString())}: Enter'a basayım mı? Yazılanı gönderebilir."))
            throw Durdu("Tamam, göndermedim.")
        return if (f.refresh() && f.performAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_IME_ENTER.id)) "ok" else "Enter didn't work"
    }

    private fun bas(n: AccessibilityNodeInfo): Boolean = n.isClickable && n.performAction(AccessibilityNodeInfo.ACTION_CLICK)

    private fun dokun(n: AccessibilityNodeInfo): Boolean {
        val r = Rect()
        n.getBoundsInScreen(r)
        if (r.isEmpty) return false
        val done = SynchronousQueue<Boolean>()
        val g = GestureDescription.Builder().addStroke(GestureDescription.StrokeDescription(Path().apply { moveTo(r.exactCenterX(), r.exactCenterY()) }, 0, 60)).build()
        return dispatchGesture(g, object : GestureResultCallback() {
            override fun onCompleted(d: GestureDescription?) { done.offer(true, 1, TimeUnit.SECONDS) }
            override fun onCancelled(d: GestureDescription?) { done.offer(false, 1, TimeUnit.SECONDS) }
        }, null) && done.poll(2, TimeUnit.SECONDS) == true
    }

    private fun ac(name: String): String {
        val site = Regex("""^(https?://)?([\w-]+(\.[\w-]+)+(/\S*)?)$""").find(name.trim())
        val intent = if (site != null) {
            if (PilotKurallari.yasakAdres(site.groupValues[2])) throw Durdu(UZAK)
            Intent(Intent.ACTION_VIEW, Uri.parse("https://" + site.groupValues[2]))
        } else {
            val apps = packageManager.queryIntentActivities(Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER), 0).map { it.loadLabel(packageManager).toString() to it.activityInfo.packageName }
            val ist = PilotKurallari.kat(name.trim())
            val (label, pkg) = apps.firstOrNull { PilotKurallari.kat(it.first) == ist } ?: apps.filter { ist in PilotKurallari.kat(it.first) || PilotKurallari.kat(it.first) in ist }.maxByOrNull { it.first.length }
                ?: return "no app called \"$name\" on this phone"
            if (PilotKurallari.yasak(pkg, label)) throw Durdu(UZAK)
            packageManager.getLaunchIntentForPackage(pkg)?.addFlags(Intent.FLAG_ACTIVITY_CLEAR_TASK) ?: return "$label can't be opened"
        }
        val before = SystemClock.uptimeMillis()
        try { startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) } catch (_: Exception) { return "it didn't open" }
        while (sonOlay < before && SystemClock.uptimeMillis() - before < 4000) SystemClock.sleep(50)
        SystemClock.sleep(600)
        return "ok"
    }

    /** Ekran bir an sessiz kalana kadar bekler, en çok 3 sn. */
    private fun durul() {
        val t = SystemClock.uptimeMillis()
        SystemClock.sleep(250)
        while (SystemClock.uptimeMillis() - sonOlay < 350 && SystemClock.uptimeMillis() - t < 3000) SystemClock.sleep(50)
        bak()
    }

    // ── Sorma ──
    /** PC'yi beklerken de DUR ve kilit anında geçerli: gelen geç cevap atılır. */
    private fun sor(beyin: PilotBeyni, istek: String, did: List<String>, ekran: String, ilk: Boolean): String = runBlocking {
        val c = ag.async { beyin(istek, did, ekran, ilk) }
        while (!c.isCompleted) { delay(80); try { bak() } catch (e: Durdu) { c.cancel(); throw e } }
        c.await()
    }

    /** Deniz'in Evet'i, Jarvis'in kendi şeridinde. 30 saniye cevap yoksa hayır. */
    private fun evet(soru: String): Boolean {
        goster(soru, listOf("Hayır", "Evet"))
        val ok = cevaplar.poll(30, TimeUnit.SECONDS) == true
        bak()
        return ok
    }

    // ── Şerit ──
    @SuppressLint("SetTextI18n")
    private fun goster(text: String, buttons: List<String>?) = main.post {
        val d = resources.displayMetrics.density
        fun px(v: Int) = (v * d).toInt()
        val manager = getSystemService(WindowManager::class.java)
        val box = serit ?: LinearLayout(this).apply {
            gravity = Gravity.CENTER_VERTICAL
            setPadding(px(16), px(8), px(8), px(8))
            background = GradientDrawable().apply { setColor(Color.parseColor("#F00B1F3A")); cornerRadius = 24 * d; setStroke(px(1), renk) }
            filterTouchesWhenObscured = true // başka uygulama sorunun üstünü örtemesin
            val p = WindowManager.LayoutParams(resources.displayMetrics.widthPixels - px(24), WindowManager.LayoutParams.WRAP_CONTENT, WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN, PixelFormat.TRANSLUCENT)
            p.gravity = Gravity.TOP
            p.y = px(40)
            try { manager.addView(this, p) } catch (_: Exception) { return@post }
            serit = this
        }
        box.removeAllViews()
        (box.background as? GradientDrawable)?.setStroke(px(1), renk)
        box.addView(TextView(this).apply { this.text = "$ad: $text"; setTextColor(Color.WHITE); textSize = 14f; maxLines = 4 }, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
        for (b in buttons ?: emptyList()) box.addView(Button(this).apply {
            this.text = b
            isAllCaps = false
            filterTouchesWhenObscured = true
            setOnClickListener { if (b == "DUR") durdur("DUR'a bastın, durdum.") else cevaplar.offer(b == "Evet") }
        })
    }

    private fun gizle() {
        serit?.let { try { getSystemService(WindowManager::class.java).removeView(it) } catch (_: Exception) {} }
        serit = null
    }

    companion object {
        const val TUR = 25 // bir istekte bakılan ekran
        private const val WP = "com.whatsapp"
        private const val UZAK = "Banka, ödeme, şifre, izin ve e-Devlet ekranlarına girmiyorum. O kısmı sen yap."
        private val ADRES = setOf("url_bar", "location_bar_edit_text", "url_field", "mozac_browser_toolbar_url_view", "address_bar", "omnibarTextInput")
        /** Android ayarından açıksa servis, değilse null. */
        @Volatile var acik: PilotService? = null
    }
}
