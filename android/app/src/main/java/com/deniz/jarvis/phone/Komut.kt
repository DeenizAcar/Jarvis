package com.deniz.jarvis.phone

/** Telefonun kendi yapacağı iş (PC'ye ve Claude'a gitmez). */
sealed interface Komut {
    data class Fener(val ac: Boolean) : Komut
    /** gunler: Calendar gün numaraları (tekrarlı alarm), boşsa bir kez. */
    data class Alarm(val saat: Int, val dakika: Int, val yarin: Boolean = false, val gunler: List<Int> = emptyList(), val etiket: String = "") : Komut
    data object AlarmlariGoster : Komut
    data class Zamanlayici(val saniye: Int, val etiket: String = "") : Komut
    data class Ses(val yuzde: Int) : Komut
    data class SesDegis(val yukari: Boolean) : Komut
    data class Zil(val sessiz: Boolean, val titresim: Boolean) : Komut
    data class Medya(val ne: String) : Komut // cal | dur | sonraki | onceki
    data class Cal(val ne: String) : Komut
    data object Pil : Komut
    data class NumaraAra(val numara: String) : Komut
    data class KisiAra(val ad: String) : Komut
    /** zorunlu: "telefonda" denmiş; bulunamazsa PC'ye gönderilmez, söylenir. */
    data class Uygulama(val ad: String, val zorunlu: Boolean) : Komut
    data class Ayar(val sayfa: String) : Komut
    data object KameraAc : Komut
    data class Bak(val soru: String) : Komut
    data class Pilot(val istek: String) : Komut
    /** WhatsApp mesajı: govde "Oğuzhan'a selam"; kişi rehberden bulunur. istek: rehberde yoksa Pilot'a verilecek cümle. */
    data class Mesaj(val govde: String, val acik: Boolean, val istek: String) : Komut
    data class MesajKisi(val ad: String, val no: String, val metin: String) : Komut
    data class DersKaydet(val ad: String) : Komut
    data object DersBitir : Komut
    /** Yapılamayan istek: nedenini söyle. */
    data class Olmaz(val neden: String) : Komut
}

/**
 * Türkçe cümle → [Komut]. Saf Kotlin (KomutTest PC'de sınar). Kalıplar dar: uymayan her şey null, yani PC'ye gider.
 *
 * Kural: fener, alarm, zamanlayıcı, pil, arama ve kamera her zaman telefonun işi. Ses, müzik ve uygulama açma PC'nin de
 * işi olduğundan yalnız "telefonda…" denince ya da PC'ye ulaşılamıyorken burada yapılır. WhatsApp mesajı ve [TEL_UYG] (WhatsApp,
 * Instagram…) "telefonda" denmese de telefonun işi: PC'de uygulamaları yok (24 Ara, Deniz: "WhatsApp'tan Oğuzhan'a selam yaz"). Fikir ve kapsam Open Ultron'un
 * telefon uygulamasından (Apache 2.0, android/UCUNCU-TARAF.md).
 */
object Komutlar {
    private const val TEL = "telefonda|telefonumda|telefondan|telefonumdan|telefonun|telefonumun|telefonu|telefonumu"
    private val TELEFON = Regex("(?:^| )(?:$TEL)(?= |$)")
    private val PC = Regex("(?:^| )(?:bilgisayar\\w*|pc\\w*|laptop\\w*|masaüst\\w*|monitör\\w*|ekranda|ekranımda)(?= |$)")
    private const val EK = "(?:nın|nin|nun|nün|yı|yi|yu|yü|nı|ni|nu|nü|ye|ya|ne|na|de|da|te|ta|den|dan|ten|tan|ı|i|u|ü|e|a)?"

    private val SAYI = mapOf(
        "sıfır" to 0, "bir" to 1, "iki" to 2, "üç" to 3, "dört" to 4, "dörd" to 4, "beş" to 5, "altı" to 6, "yedi" to 7, "sekiz" to 8,
        "dokuz" to 9, "on" to 10, "yirmi" to 20, "otuz" to 30, "kırk" to 40, "elli" to 50, "altmış" to 60, "yetmiş" to 70,
        "seksen" to 80, "doksan" to 90, "yüz" to 100,
    )
    private val KIBAR = listOf(
        "açar mısın" to "aç", "açabilir misin" to "aç", "açsana" to "aç", "yakar mısın" to "yak", "kapatır mısın" to "kapat",
        "kapatabilir misin" to "kapat", "kapatsana" to "kapat", "kurar mısın" to "kur", "kurabilir misin" to "kur", "kursana" to "kur",
        "ayarlar mısın" to "ayarla", "arar mısın" to "ara", "arayabilir misin" to "ara", "arasana" to "ara", "çalar mısın" to "çal",
        "durdurur musun" to "durdur", "çevirir misin" to "çevir", "okur musun" to "oku", "bakar mısın" to "bak",
        "uyandırır mısın" to "uyandır", "kısar mısın" to "kıs", "başlatır mısın" to "başlat", "hatırlatır mısın" to "hatırlat",
        "yazar mısın" to "yaz", "gönderir misin" to "gönder", "bulur musun" to "bul", "gösterir misin" to "göster", "yapar mısın" to "yap",
    )

    // PC'deki NAME ve hitap() ile aynı (server/jarvis/router/intents.py, modules/ultron.py)
    private const val JARVIS = "(?:(?:[jcçgy]|ch|dj)[aeı]r[vw][iı][sz]|jar vis|jav[iı]s|ciarvis|jarvas|jarves)"
    private const val ULTRON = "[uüoa]ltr[oa]n"
    private val SELAM = Regex("^(?:hey|hay|hi|tamam|peki|ya|hadi|selam|günaydın|iyi geceler) (?=(?:$JARVIS|$ULTRON)(?: |$))")
    private val AD_BAS = Regex("^(?:$JARVIS|$ULTRON) ")
    private val AD_SON = Regex(" (?:$JARVIS|$ULTRON)$")
    /** "ultron moduna geç", "ultronu aç", "jarvise dön": yalnız PC değiştirir, telefonda uygulama adı sanılmasın. */
    private val MOD = Regex("^(?:$JARVIS |$ULTRON )?(?:$ULTRON|$JARVIS)(?:[ıiueoa]|dan)?(?: mod\\w*)?(?: (?:geç|aç|başlat|ol|dön|geri dön|açıl|uyan|çık|kapat|kapan))?$")

    /** Cümle hangi adla BAŞLIYOR: "Ultron, …" true, "Jarvis, …" false, ad yoksa null. Mod buna göre değişir. */
    fun hitap(metin: String): Boolean? {
        val t = SELAM.replace(kucuk(metin).replace(Regex("[’'`´]"), "").replace(Regex("[^\\p{L}\\d]+"), " ").trim(), "")
        return when { Regex("^$ULTRON(?: |$)").containsMatchIn(t) -> true; Regex("^$JARVIS(?: |$)").containsMatchIn(t) -> false; else -> null }
    }

    fun kucuk(s: String) = s.replace('I', 'ı').replace("İ", "i").lowercase()

    /** Küçük harf, noktalama ve hitap yok, kibar biçim emir, kesme işareti ekiyle bitişik ("7'ye" → "7ye"). */
    fun sade(s: String): String {
        var t = kucuk(s).replace(Regex("[’'`´]"), "").replace(Regex("(?<=\\d)[.](?=\\d\\d\\b)"), ":")
            .replace(Regex("[?!.,;“”\"]"), " ").replace(Regex("\\s+"), " ").trim()
        t = AD_SON.replace(AD_BAS.replace(SELAM.replace(t, "").removePrefix("hey "), ""), "").replace(Regex("(^| )lütfen(?= |$)"), "").trim()
        for ((k, v) in KIBAR) if (t.endsWith(k)) t = t.removeSuffix(k) + v
        return t.replace(Regex("\\s+"), " ").trim()
    }

    private val SAYI_SOZ = Regex("^(${SAYI.keys.joinToString("|")})($EK)$")

    /** Sayı sözcükleri rakama: "on beşe" → "15e", "yüzde kırk" → "yüzde 40". */
    fun rakam(t: String): String {
        val out = ArrayList<String>()
        for (k in t.split(" ")) {
            val m = if (k == "yüzde" || k == "ona" || k == "onu" || k == "onun" || k == "onda") null else SAYI_SOZ.find(k)
            if (m == null) { out += k; continue }
            val n = SAYI.getValue(m.groupValues[1])
            val once = out.lastOrNull()?.toIntOrNull()
            if (once != null && n in 1..9 && once in 10..90 && once % 10 == 0) out[out.size - 1] = "${once + n}${m.groupValues[2]}"
            else out += "$n${m.groupValues[2]}"
        }
        return out.joinToString(" ")
    }

    private val SURE = Regex("(?:(\\d+) (buçuk )?|(yarım) |(çeyrek) )(saat|dakika|dk|saniye|sn)(?:lık|lik|luk|lük)?$EK(?= |$)")

    fun sure(t: String): Int? {
        var top = 0
        for (m in SURE.findAll(t)) {
            val birim = when (m.groupValues[5]) { "saat" -> 3600; "dakika", "dk" -> 60; else -> 1 }
            top += when {
                m.groupValues[3].isNotEmpty() -> birim / 2
                m.groupValues[4].isNotEmpty() -> birim / 4
                else -> (m.groupValues[1].toIntOrNull() ?: return null) * birim + if (m.groupValues[2].isNotEmpty()) birim / 2 else 0
            }
            if (top > 86_400) return null
        }
        return top.takeIf { it in 1..86_400 }
    }

    /** "7 buçuğa", "akşam 8de", "9a 20 kala", "07:30", "7 30a" → saat, dakika. */
    fun saat(t: String): Pair<Int, Int>? {
        var h: Int; var dk: Int
        fun al(r: String) = Regex("(?<![\\d:])$r(?= |$)").find(t)?.groupValues
        val tam = al("(\\d{1,2}):(\\d{2})$EK")
        val kala = al("(\\d{1,2})$EK (çeyrek|\\d{1,2}) (geçe|geçeye|geçede|kala|kalaya|var)")
        val bucuk = al("(\\d{1,2}) buçu(?:k|ğa|kta|ğu)")
        val iki = al("(\\d{1,2}) (\\d{2})$EK")
        val yalin = al("(\\d{1,2})$EK")
        when {
            tam != null -> { h = tam[1].toInt(); dk = tam[2].toInt() }
            kala != null -> {
                h = kala[1].toInt(); dk = if (kala[2] == "çeyrek") 15 else kala[2].toInt()
                if (!kala[3].startsWith("geç")) { h -= 1; dk = 60 - dk; if (h < 0) h = 23 }
            }
            bucuk != null -> { h = bucuk[1].toInt(); dk = 30 }
            iki != null -> { h = iki[1].toInt(); dk = iki[2].toInt() }
            yalin != null -> { h = yalin[1].toInt(); dk = 0 }
            else -> return null
        }
        fun var_(r: String) = Regex("(?:^| )(?:$r)(?= |$)").containsMatchIn(t)
        if (h in 1..11 && var_("akşam|akşama|akşamüstü|öğleden sonra|ikindi")) h += 12
        else if (h in 1..5 && var_("öğlen|öğle|öğleyin")) h += 12
        else if (h in 8..11 && var_("gece|geceleyin")) h += 12
        else if (h == 12 && var_("gece|gece yarısı")) h = 0
        if (h == 24) h = 0
        return if (h in 0..23 && dk in 0..59) h to dk else null
    }

    private val PILOT_FIIL = Regex(
        "(?:^| )(?:aç|yaz|gönder|at|yolla|ara|bul|göster|oku|kapat|ayarla|bak|gir|tıkla|bas|değiştir|ekle|kur|çal|oynat|paylaş|sil|beğen|" +
            "listele|et|söyle|yap|başlat|durdur|geç|kaydet|indir|çevir|kaldır|seç|kıs|artır|al)(?:$|[:,])",
    )
    private const val CALGI = "kapı|kapıyı|zil|zili|telefonu|telefonumu|korna|ıslık|gitar|piyano|alarm|alarmı|saat|saati|bunu|onu|şunu|beni|bir|bi"
    private val ARANMAZ = Regex("whats ?app|google|youtube|internet|^web|(?:^| )(?:da|de|ta|te|dan|den|tan|ten|bunu|şunu|onu|dosya|dosyayı|bir şey|beni|bizi|seni)$")

    private const val TEL_UYG = "whats ?app|[ıi]nstagram|[ıi]nsta|snapchat|snap|telegram|tiktok|twitter|threads|sms|galeri|yemeksepeti|trendyol"
    private val TEL_IS = Regex("^(?:\\S+ ){0,3}(?:$TEL_UYG)(?:[dt][ae]n?) \\S")
    private val TEL_AC = Regex("^(?:$TEL_UYG)$EK$")
    private val HITAP = Regex("^\\s*(?:(?:hey|tamam|peki|hadi|selam)[ ,]+)?(?:(?:$JARVIS|$ULTRON)[ ,.:!]+)?", RegexOption.IGNORE_CASE)

    fun coz(metin: String, pcVar: Boolean): Komut? {
        if (metin.length <= 1000) Mesaj.coz(metin)?.let { return it } // önce: mesajın içinde "alarm", "bilgisayar" geçebilir
        val ham = sade(metin)
        if (ham.isEmpty() || ham.length > 300 || PC.containsMatchIn(ham)) return null
        if (MOD.matches(kucuk(metin).replace(Regex("[’'`´]"), "").replace(Regex("[^\\p{L}\\d]+"), " ").trim())) return null
        val tel = TELEFON.containsMatchIn(ham)
        val yerel = tel || !pcVar
        val s = TELEFON.replace(ham, "").replace(Regex("\\s+"), " ").trim()

        // Numara (rakama çevirmeden önce: "0532 123 45 67'yi ara")
        Regex("^([+\\d][\\d ()-]{2,18}\\d)$EK (?:ara|telefon et)$").find(s)?.let { m ->
            val n = m.groupValues[1].filter { it.isDigit() || it == '+' }
            if (Regex("\\+?\\d{3,15}").matches(n)) return Komut.NumaraAra(n)
        }
        val t = rakam(s)
        fun tam(r: String) = Regex("^(?:$r)$").matches(t)

        if (tam("(?:el )?feneri?(?:ni)?(?: ışığı)? (?:aç|yak)|flaşı? (?:aç|yak)|(?:aç|yak) feneri")) return Komut.Fener(true)
        if (tam("(?:el )?feneri?(?:ni)? (?:kapat|söndür)|flaşı? (?:kapat|söndür)")) return Komut.Fener(false)

        if (tam("(?:pilim?|şarjım?|pil|şarj)(?:in|ın)?(?: durumu)?(?: şu an)?(?: yüzde)? (?:kaç|ne kadar|ne durumda|nasıl|var mı)(?: kaldı| var)?") ||
            tam("(?:pilim|şarjım|pil|şarj) yüzde kaç|kaç (?:şarjım|pilim) (?:var|kaldı)|ne kadar (?:şarjım|pilim) (?:var|kaldı)|(?:pil|şarj) (?:durumu|yüzdesi)") ||
            tel && tam("(?:pili|şarjı|pil|şarj)(?: durumu)?(?: yüzde)?(?: kaç| ne kadar| ne durumda)?(?: kaldı)?")
        ) return Komut.Pil

        Regex("^(?:şimdi )?(?:(?!(?:bu|şu|o|son|bugünkü|yarınki|ilk) )(.{2,30}?) )?ders(?:i|ini) (?:kaydet|kayda al|kaydetmeye başla)$|^(?:bu |şu )?dersi (?:kaydet|kayda al)$|^ders kayd(?:ını|ı) (?:başlat|aç)$")
            .find(s)?.let { m -> return Komut.DersKaydet(m.groupValues[1].replaceFirstChar { if (it == 'i') "İ" else it.uppercase() }) }
        if (tam("ders(?:i| kaydı| kaydını)? (?:bitir|bitti|durdur|kapat|sonlandır)|dersi kaydetmeyi (?:bitir|bırak|durdur)|kaydı (?:bitir|durdur)")) return Komut.DersBitir

        zaman(t, pcVar)?.let { return it }
        kamera(t)?.let { return it }

        if (tel && tam("(?:tamamen )?sessize (?:al|geçir)|sessiz moda (?:al|geç)|sustur")) return Komut.Zil(sessiz = true, titresim = false)
        if (tel && tam("titreşime (?:al|geçir)|titreşim moduna (?:al|geç)")) return Komut.Zil(sessiz = false, titresim = true)
        if (tel && tam("(?:sesini|sesli moda|sesliye|zil sesini) (?:aç|al|geç)|sessizden çıkar")) return Komut.Zil(sessiz = false, titresim = false)

        if (yerel) {
            Regex("^(?:medya )?(?:sesi?|sesini|müziğin sesini)?(?: ?yüzde)? ?(\\d{1,3})$EK?(?: yap| getir| olsun| ayarla| çıkar| indir| düşür)?$").find(t)?.let { m ->
                if ("ses" in t || "yüzde" in t) return m.groupValues[1].toInt().takeIf { it <= 100 }?.let { Komut.Ses(it) }
            }
            val ses = "(?:medya )?(?:ses|sesi|sesini|müziğin sesini)"
            if (tam("$ses(?: biraz| azıcık| daha)?(?: daha)? (?:yükselt|artır|arttır|aç)")) return Komut.SesDegis(true)
            if (tam("$ses(?: biraz| azıcık| daha)?(?: daha)? (?:kıs|azalt|düşür|alçalt)")) return Komut.SesDegis(false)
            if (tam("$ses (?:kapat|kes|sıfırla)")) return Komut.Ses(0)
            if (tam("$ses (?:sonuna kadar aç|fulle|tam aç|en yükseğe getir)")) return Komut.Ses(100)
            val m = "(?:müziği|müzik|şarkıyı|videoyu|çalanı)"
            if (tam("$m (?:durdur|duraklat|kapat)")) return Komut.Medya("dur")
            if (tam("$m (?:devam|devam et|devam ettir|başlat|oynat|aç|çal)|müzik")) return Komut.Medya("cal")
            if (tam("(?:sonraki|sıradaki) (?:şarkı|parça)(?:yı|ya)?(?: aç| çal| geç)?|şarkıyı (?:geç|değiştir)")) return Komut.Medya("sonraki")
            if (tam("(?:önceki) (?:şarkı|parça)(?:yı|ya)?(?: aç| çal| dön| geç)?")) return Komut.Medya("onceki")
            Regex("^(?:bana )?(.+?)(?: şarkısını| parçasını)? çal$").find(s)?.let { r ->
                val ne = r.groupValues[1]
                if (!Regex(CALGI).matches(ne.trim())) return Komut.Cal(ne)
            }
            ayar(t)?.let { return Komut.Ayar(it) }
        }

        Regex("^(.{2,40}?) (?:ara|telefon et|telefon aç|çaldır)$").find(s)?.let { m ->
            val ad = m.groupValues[1]
            if (!ARANMAZ.containsMatchIn(ad) && ad.count { it == ' ' } <= 2) return Komut.KisiAra(ad)
        }
        Regex("^(.{2,30}?)(?: uygulamasını| uygulaması)? (?:aç|başlat|çalıştır)$").find(s)?.let { m ->
            val ad = m.groupValues[1]
            if (!yerel && !TEL_AC.matches(ad)) return@let
            // "ayarlardan koyu modu aç" bir uygulama adı değil, bir iş: Pilot'a kalır
            if (ad.count { it == ' ' } <= 2 && !Regex("(?:dan|den|tan|ten|da|de|ta|te) ").containsMatchIn(ad)) return Komut.Uygulama(ad, tel)
        }
        // "telefonda WhatsApp'tan Ali'ye geliyorum yaz": adı geçen telefon başta, sonu emir. Ekranı Pilot kullanır.
        val p = Regex("^\\s*(?:(?:hey|tamam|peki|hadi|selam)[ ,]+)?(?:(?:$JARVIS|$ULTRON)[ ,]+)?(?:telefon(?:um)?(?:da|dan)|pilot)[ ,:]+(.+?)[.!?\\s]*$", RegexOption.IGNORE_CASE).find(metin.replace("İ", "i"))
        if (p != null && p.groupValues[1].contains(' ') && (PILOT_FIIL.containsMatchIn(ham) || PILOT_FIIL.containsMatchIn(kucuk(metin)))) return Komut.Pilot(p.groupValues[1])
        if (TEL_IS.containsMatchIn(s) && PILOT_FIIL.containsMatchIn(ham)) return Komut.Pilot(HITAP.replace(metin, "").trim(' ', '.', '!', '?'))
        return null
    }

    private fun zaman(t: String, pcVar: Boolean): Komut? {
        val alarm = Regex("(?:^| )alarm").containsMatchIn(t)
        if (Regex("^(?:bütün |tüm )?alarm(?:ı|ımı|lar|ları|larımı|larım)?(?: neler| ne)? ?(?:göster|kapat|iptal et|iptal|sil|kaldır|var mı|listele)?$").matches(t) && t != "alarm")
            return Komut.AlarmlariGoster
        val etiket = Regex("(?:^| )(\\S+(?: \\S+)?) için(?= |$)").find(t)?.groupValues?.get(1)
            ?.takeIf { !Regex(".*\\d.*").matches(it) && it !in setOf("benim", "yarın", "sabah", "akşam", "yarın sabah") } ?: ""
        val uyandir = Regex("(?:^| )uyandır$").containsMatchIn(t)
        val sayac = Regex("(?:^| )(?:zamanlayıcı|zamanlayıcıyı|sayaç|sayacı|geri sayım|süre tut)(?= |$)").containsMatchIn(t)
        val fiil = Regex("(?:^| )(?:kur|ayarla|başlat|koy|uyandır|tut|olsun|alarm|zamanlayıcı|sayaç)$").containsMatchIn(t)
        val sonra = Regex("(?:^| )sonra(?:ya|ki)?(?= |$)").containsMatchIn(t) && !t.contains("öğleden sonra")
        if (sayac && fiil) return sure(t)?.let { Komut.Zamanlayici(it, etiket) }
        if ((alarm || uyandir) && fiil) {
            if (sonra || Regex("(?:dakika|dk|saniye|saat)(?:lık|lik)(?= |$)").containsMatchIn(t)) return sure(t)?.let { Komut.Zamanlayici(it, etiket) }
            val temiz = if (etiket.isEmpty()) t else t.replace("$etiket için", "")
            val (h, dk) = saat(temiz) ?: return null
            val gunler = when {
                Regex("her (?:gün|sabah|akşam|gece)").containsMatchIn(t) -> (1..7).toList()
                Regex("hafta içi").containsMatchIn(t) -> (2..6).toList()
                Regex("hafta sonu").containsMatchIn(t) -> listOf(7, 1)
                else -> emptyList()
            }
            if (gunler.isEmpty() && Regex("(?:^| )(?:pazartesi|salı|çarşamba|perşembe|cuma|cumartesi|pazar|öbür gün|haftaya)\\w*(?= |$)").containsMatchIn(t))
                return Komut.Olmaz("Saat uygulaması ileri bir güne alarm almıyor. O gün için hatırlatma kurmamı istersen \"cuma 8'de hatırlat\" de.")
            return Komut.Alarm(h, dk, Regex("(?:^| )yarın").containsMatchIn(t), gunler, etiket)
        }
        // Hatırlatma normalde PC'nin işi (bildirim atar); PC yokken telefonun saatine düşer.
        val h = if (pcVar) null else Regex("^(.*?)(?: diye)? (?:hatırlat|haber ver|uyar)$").find(t)
        if (h != null) {
            val ne = h.groupValues[1].replace(SURE, "").replace(Regex("(?:^| )(?:sonra|bana|beni|saat|yarın|akşam|sabah|\\d\\S*)(?= |$)"), "").replace(Regex("\\s+"), " ").trim()
            if (sonra) return sure(t)?.let { Komut.Zamanlayici(it, ne) }
            return saat(t)?.let { Komut.Alarm(it.first, it.second, t.contains("yarın"), etiket = ne) }
        }
        return null
    }

    private fun kamera(t: String): Komut? = when {
        Regex("^kamera(?:yı|mı)? aç$").matches(t) -> Komut.KameraAc
        Regex("^(?:kameraya|kamerayla|kameradan|fotoğraf çekip|fotoğraf çek ve|fotoğrafla)(?: .+)?$").matches(t) -> {
            val soru = t.replace(Regex("^(?:kameraya|kamerayla|kameradan|fotoğraf çekip|fotoğraf çek ve|fotoğrafla) ?"), "").replace(Regex("^(?:bir )?bak ?"), "")
            Komut.Bak(soru.ifBlank { BAK })
        }
        Regex("^(?:şu |bu )?(?:menüyü|menüye|menü|tabelayı|tabelada|etiketi|etikette|broşürü|fişi|faturayı|kutuyu|ilanı)(?: .{0,30})? (?:çevir|oku|bak|açıkla|yazıyor|ne diyor)$").matches(t) -> Komut.Bak(t)
        Regex("^(?:şuna|buna)(?: bir| bi)? bak$|^(?:elimdeki|elimde|önümdeki|önümde|karşımdaki|karşımda)(?: ne| ne var| nedir| bu ne| şey ne)$").matches(t) -> Komut.Bak(if (t.startsWith("şuna") || t.startsWith("buna")) BAK else t)
        else -> null
    }

    const val BAK = "Fotoğrafta ne var, kısaca anlat. Yabancı dilde yazı varsa Türkçeye çevir."

    private fun ayar(t: String): String? {
        val m = Regex("^(.*?) ?ayarları(?:nı|mı)?(?: aç| göster)?$").find(t) ?: return null
        return when (m.groupValues[1].trim()) {
            "", "tüm" -> "genel"; "wifi", "wi-fi", "kablosuz", "internet" -> "wifi"; "bluetooth" -> "bluetooth"
            "ekran", "parlaklık" -> "ekran"; "ses" -> "ses"; "pil", "batarya" -> "pil"; "depolama", "hafıza" -> "depolama"
            "uygulama" -> "uygulama"; "konum" -> "konum"; "bildirim" -> "bildirim"; else -> null
        }
    }

    /** "annemi" → annemi, annem, anne; "instagramı" → instagram: rehber ve uygulama aramasında sırayla denenir. */
    fun adaylar(ad: String): List<String> {
        val a = ad.trim()
        val out = linkedSetOf(a)
        for (ek in listOf("nın", "nin", "nun", "nün", "yı", "yi", "yu", "yü", "nı", "ni", "nu", "nü", "ı", "i", "u", "ü"))
            if (a.endsWith(ek) && a.length - ek.length >= 2) out += a.removeSuffix(ek)
        out.toList().forEach { if (it.endsWith("m") && it.length >= 4) out += it.removeSuffix("m") }
        // ünsüz yumuşaması: "mehmedi" → "mehmet", "uçağı" → "uçak"
        out.toList().forEach { k -> mapOf('d' to 't', 'b' to 'p', 'c' to 'ç', 'ğ' to 'k')[k.last()]?.let { out += k.dropLast(1) + it } }
        return out.toList()
    }
}
