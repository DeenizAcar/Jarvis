package com.deniz.jarvis.pilot

/**
 * Pilot'un kuralları: içinde Android yok, PilotKurallariTest PC'de sınar.
 * Open Ultron'daki PilotRules.kt'den Türkçeye uyarlandı (Apache 2.0, android/UCUNCU-TARAF.md): Türkçe riskli sözcükler,
 * Türk bankaları, e-Devlet ve tarayıcı adresi eklendi; talimat PC'de (server/jarvis/modules/telefon.py).
 */
object PilotKurallari {
    /** Küçük harf + Türkçe harfsiz: "GÖNDER" ve "gönder" aynı; \b her yerde aynı çalışsın. */
    fun kat(s: String): String {
        val b = StringBuilder()
        for (c in s.replace("İ", "i").replace('I', 'i').lowercase()) b.append(
            when (c) { 'ı' -> 'i'; 'ş' -> 's'; 'ğ' -> 'g'; 'ü' -> 'u'; 'ö' -> 'o'; 'ç' -> 'c'; 'â' -> 'a'; 'î' -> 'i'; '\u0307' -> continue; '’' -> '\''; else -> c },
        )
        return b.toString()
    }

    private val SONUC = Regex("""(?:=|(?:sonuc|toplam|cevap):?)\s*(-?\d[\d.,]*)""")
    private val TUS = Regex("""^(#\d+ )?(button|switch) """)
    private fun sayi(t: String) = t.replace(",", "").replace(".", "")

    /** "5 + 4 = 9" deniyor ama ekranda 55 yazıyor: görünmeyen 9, yoksa null. Tuş takımındaki 9 sayılmaz. */
    fun kanitsiz(ozet: String, ekran: String): String? {
        val dedi = SONUC.findAll(kat(ozet)).lastOrNull()?.groupValues?.get(1)?.let(::sayi) ?: return null
        val gorunen = ekran.lines().filterNot { TUS.containsMatchIn(it.trim()) }.flatMap { l -> Regex("""-?\d[\d.,]*""").findAll(l).map { sayi(it.value) } }
        return dedi.takeIf { it !in gorunen }
    }

    data class Adim(val cmd: String, val id: Int? = null, val text: String = "")

    private val SATIR = Regex("""^(open|click|type|press|scroll|wait|done)\b\s*(.*)$""", setOf(RegexOption.IGNORE_CASE, RegexOption.DOT_MATCHES_ALL))
    private val ACIK_TYPE = Regex("""^\s*type\b[^"]*"(?:[^"\\]|\\.)*$""", setOf(RegexOption.IGNORE_CASE, RegexOption.DOT_MATCHES_ALL))
    private val TIRNAK = Regex(""""((?:[^"\\]|\\.)*)"""")
    private val NO = Regex("""#(\d{1,4})""")
    private val TUSLAR = setOf("back", "home", "enter", "notifications")

    /** Satır başına bir komut; yalnız type'ın metni birkaç satır sürebilir. */
    fun komutlar(cevap: String): List<String> {
        val out = ArrayList<String>()
        var elde = ""
        for (line in cevap.lines()) {
            elde += line
            if (ACIK_TYPE.matches(elde)) { elde += "\n"; continue }
            out.add(elde)
            elde = ""
        }
        if (elde.isNotEmpty()) out.add(elde)
        return out
    }

    /** Bir satır; tanınmayan null (yok sayılır). */
    fun oku(line: String): Adim? {
        val m = SATIR.find(line.trim().trim('`').trim()) ?: return null
        val cmd = m.groupValues[1].lowercase()
        val rest = m.groupValues[2].trim()
        val q = TIRNAK.find(rest)
        val text = q?.groupValues?.get(1)?.replace("\\\"", "\"") ?: ""
        val id = NO.find(if (q == null) rest else rest.substring(0, q.range.first))?.groupValues?.get(1)?.toInt()
        return when (cmd) {
            "click" -> if (id != null || text.isNotBlank()) Adim(cmd, id, text) else null
            "type" -> if (id != null && q != null) Adim(cmd, id, text) else null
            "press" -> rest.trim('"').lowercase().takeIf { it in TUSLAR }?.let { Adim(cmd, null, it) }
            "scroll" -> Adim(cmd, id, if (Regex("""\bup\b""").containsMatchIn(rest.lowercase())) "up" else "down")
            "wait" -> Adim(cmd, null, (Regex("""\d{1,6}""").find(rest)?.value?.toInt() ?: 500).coerceAtMost(3000).toString())
            else -> (if (q != null) text else rest).takeIf { it.isNotBlank() }?.let { Adim(cmd, null, it) }
        }
    }

    /** Tık hangi düğmeye: adla (model numarayı karıştırır). Listedeki yeri ya da modele söylenecek sorun. */
    fun sec(adlar: List<String>, id: Int?, ad: String): Pair<Int?, String> {
        val at = id?.minus(1)
        if (ad.isBlank()) return when {
            at == null || at !in adlar.indices -> null to "there is no #$id"
            adlar[at].isNotBlank() && adlar.count { it == adlar[at] } == 1 -> null to "use its name: click \"${adlar[at]}\""
            else -> at to ""
        }
        val ist = kat(ad.trim())
        val hits = adlar.indices.filter { kat(adlar[it].trim()) == ist }.ifEmpty { adlar.indices.filter { ist.length >= 4 && kat(adlar[it].trim()).startsWith(ist) } }
        return when {
            hits.isEmpty() -> null to "there is no \"$ad\" on this screen"
            hits.size == 1 -> hits[0] to ""
            at in hits -> at to ""
            else -> null to "${hits.size} are called that: ${hits.take(5).joinToString { "click #${it + 1} \"$ad\"" }}"
        }
    }

    /** Kendi adı olan düğme numarasız listelenir: model onu ancak adıyla isteyebilir. */
    fun liste(ekran: String): String {
        val b = Regex("""^#\d+ ((?:button|switch) "([^"]+)".*)$""")
        val n = ekran.lines().mapNotNull { b.find(it)?.groupValues?.get(2)?.lowercase() }.groupingBy { it }.eachCount()
        return ekran.lines().joinToString("\n") { l -> b.find(l)?.takeIf { n[it.groupValues[2].lowercase()] == 1 }?.groupValues?.get(1) ?: l }
    }

    /** Dokunuştan sonra model'in planladığı ekran duruyor mu: yazı değişebilir (toplam), düğmeler değişemez. */
    fun ayniDugmeler(once: List<String>, sonra: List<String>): Boolean = once.any { it.isNotEmpty() } && once == sonra

    private val RISKLI = Regex(
        """\b(sil|siliyor|silinsin|sileyim|kaldir|temizle|bosalt|bicimlendir|yukle|guncelle|gonder|yolla|paylas|yayinla|yanitla|cevapla|ilet|davet et|""" +
            """satin al|siparis\w*|ode|odeme\w*|sepeti onayla|abone ol|abonelik\w*|bagis\w*|rezervasyon\w*|bilet al|para \w+|""" +
            """onayla|kabul et|kabul ediyorum|izin ver|cagri\w*|sesli arama|goruntulu arama|telefonla ara|engelle|sikayet et|bildir|sifirla|""" +
            """oturumu kapat|cikis yap|takip et|takipten cik|devre disi birak|gucu kapat|yeniden baslat|gruptan cik|ayril|""" +
            """delete|remove|erase|clear all|format|uninstall|install|update|send|post|publish|submit|reply|share|tweet|forward|buy|pay|purchase|""" +
            """order|checkout|check out|subscribe|unsubscribe|donate|book|transfer|withdraw|deposit|confirm|accept|agree|allow|grant|""" +
            """approve|call|dial|block|report|reset|sign out|log ?out|turn off|disable|power off|restart|follow|unfollow)\b""",
    )
    private val ARAYICI = Regex("""dialer|contacts|incallui|telecom|whatsapp|telegram|orca""")
    private val YORUM = Regex("""\b(yorum|yorum yap|comment)\b""")

    /**
     * Önce Evet gerekir mi? etiket = düğmenin kendi sözü, modelin değil. Hiç sözü yoksa sor.
     * taslak: ekranda yazılmış bir metin var, yani "Yorum yap" kutuyu açmaz, yayınlar.
     */
    fun riskli(etiket: String, kod: String, taslak: Boolean = false, paket: String = ""): Boolean {
        val e = kat(etiket); val k = sozler(kod)
        return (e.isBlank() && k.isBlank()) || RISKLI.containsMatchIn(e) || RISKLI.containsMatchIn(k) ||
            (e.trim() == "ara" && ARAYICI.containsMatchIn(paket) && !k.contains("search")) || (taslak && YORUM.containsMatchIn("$e $k"))
    }

    private val ODEME = Regex(
        """\b(satin al(in|iyorum|ma)?|hemen al|simdi al|siparis(?!ler)\w*|ode|odeyin|odeme(?!ler)\w*|sepeti (onayla|tamamla)|alisverisi (tamamla|bitir)|""" +
            """para (gonder|yolla|yatir|aktar|transfer|cek|iste)\w*|havale\w*|eft|bagis\w*|bahis\w*|kupon\w* (oyna|yatir|onayla)|""" +
            """buy|purchase|pay|payment|checkout|check out|place order|order now|complete order|donate|send money|transfer money|withdraw|deposit)\b""",
    )
    private const val TUTAR = """((₺|\$|€|£) ?\d[\d.,]*|\d[\d.,]* ?(₺|\$|€|£|(tl|try|usd|eur|lira)\b))"""
    /** Mağazanın satın alma düğmesi çoğu kez yalnız fiyattır: "₺49,99". */
    private val YALNIZ_TUTAR = Regex("""^\W*$TUTAR(\W*(/ ?)?(ay|yil|ayda|yilda|month|year|mo|yr|al))?\W*$""")
    private val ODEME_EKRANI = Regex(
        TUTAR + """|\b(odeme\w*|odenecek|sepet\w*|satin al\w*|siparis\w*|toplam tutar|teslimat adresi|fatura adresi|(kredi|banka) karti\w*|kayitli kart\w*|""" +
            """checkout|cart|basket|payment|purchase|billing|order total)\b""",
    )
    private val PARA_EKRANI = Regex("""\b(para (gonder|yolla|aktar|transfer|iste)\w*|havale\w*|eft|iban|send money|transfer)\b""")
    private val ONAY = Regex(
        """\b(onay\w*|tamam|tamamla|devam\w*|evet|kabul\w*|bitir|ileri|sonraki|al|basla|baslat|dene|ucretsiz dene|abone ol|yukselt|yenile|uzat|rezerv\w*|bilet al|""" +
            """confirm|continue|proceed|ok|okay|yes|next|done|complete|finish|submit|place|agree|accept|start|try|subscribe|upgrade|renew|book|order)\b""",
    )
    private val GONDER = Regex("""\b(gonder|yolla|aktar|send)\b""")

    /**
     * Para çıkar mı? İki modda da sorulan tek şey bu; Ultron'da başka hiçbir şey sorulmaz (24 Ara, Deniz).
     * Düğmenin kendi sözü ödeme diyorsa her yerde; adsızsa ya da yalnız onaylıyorsa ("Devam") ekran ödeme, sepet ya da fiyat gösteriyorsa.
     */
    fun odemeRiski(etiket: String, kod: String, ekran: String): Boolean {
        val e = kat(etiket).trim(); val k = sozler(kod); val s = kat(ekran)
        return ODEME.containsMatchIn(e) || ODEME.containsMatchIn(k) || YALNIZ_TUTAR.matches(e) ||
            ((e.isBlank() || ONAY.containsMatchIn(e) || ONAY.containsMatchIn(k)) && (ODEME_EKRANI.containsMatchIn(s) || PARA_EKRANI.containsMatchIn(s))) ||
            ((GONDER.containsMatchIn(e) || GONDER.containsMatchIn(k)) && PARA_EKRANI.containsMatchIn(s))
    }

    /** Enter sohbette gönderir, arama kutusunda yalnız arar. */
    fun enterGuvenli(etiket: String, kod: String): Boolean =
        Regex("""\b(ara|arama|arayin|bul|adres|filtre\w*|search|find|address|url|filter)\b""").containsMatchIn("${kat(etiket)} ${sozler(kod)}")

    private fun sozler(kod: String) =
        kat(kod.substringAfterLast('/').replace(Regex("([a-z])([A-Z])"), "$1 $2").replace(Regex("[_.-]"), " "))

    private val YASAK = Regex(
        """bank|garanti|akbank|ziraat|yapikredi|yapi kredi|\bykb\b|\.ykb\b|iscep|pozitron|enpara|cepteteb|\bteb\b|\bing\b|kuveyt|albaraka|papara|ininal|tosla|paycell|""" +
            """param\b|midas|btcturk|btc turk|paribu|bitci|icrypex|iyzico|turkiye\.gov|e-?devlet|wallet|cuzdan|paypal|(^|[._ ])[gs]?pay\b|""" +
            """authenticator|password|sifre|1password|bitwarden|lastpass|keepass|dashlane|proton\.?pass|nordpass|coinbase|binance|metamask|crypto|kripto|""" +
            """robinhood|revolut|\bwise\b|transferwise|venmo|cash ?app|permissioncontroller|packageinstaller""",
    )

    /** Para, şifre, izin ve e-Devlet: Pilot okumaz, dokunmaz. */
    fun yasak(vararg adlar: String?): Boolean = adlar.any { it != null && YASAK.containsMatchIn(kat(it)) }

    private val ADRES = Regex("""(^|[/.])([\w-]*(bank|ziraat|garanti|yapikredi|papara|paypal|iyzico|paytr|binance|paribu|btcturk)[\w-]*|isbank|enpara|teb|ing|bkm|wise|stripe|passwords\.google)\.|turkiye\.gov\.tr""")

    /** Tarayıcının adres çubuğu: banka, ödeme, e-Devlet, şifre sayfası. */
    fun yasakAdres(adres: String): Boolean = ADRES.containsMatchIn(kat(adres).substringBefore('?').removePrefix("https://").removePrefix("http://").substringBefore('/'))

    private val KART_ALANI = Regex("""kart (numara|no\b|uzerindeki)|card ?number|\bcv[vc]2?\b|son kullanma|\biban\b|guvenlik kodu""")
    fun kartAlani(etiket: String): Boolean = KART_ALANI.containsMatchIn(kat(etiket))

    private val KART = Regex("""\b\d(?:[ -]?\d){12,18}\b""")
    private val GIZLI = Regex("""\b(otp|kod\w*|code|pin|passcode|password|sifre\w*|parola\w*|cvv|dogrulama|verification)\b""")

    /** Modelin görebileceği hâli: kart numarası ve tek kullanımlık kod yok. */
    fun ort(text: String): String {
        val t = text.replace(KART, "[gizli]")
        return if (GIZLI.containsMatchIn(kat(t))) t.replace(Regex("""\d(?:[ -]?\d){2,9}"""), "[gizli]") else t
    }

    fun yazilabilir(text: String): Boolean = !KART.containsMatchIn(text)
}
