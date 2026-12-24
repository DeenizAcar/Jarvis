package com.deniz.jarvis.phone

import com.deniz.jarvis.pilot.PilotKurallari.kat

/**
 * "WhatsApp'tan Oğuzhan'a selam yaz" → kime + ne. Saf Kotlin (MesajTest). Mesaj Deniz'in söylediği gibi gider, Claude'a uğramaz;
 * kişi adının nerede bittiğine telefon rehberi karar verir ("Emre Can'a geldim mi yaz"). Belirsizse soru sorulur, tahmin yok.
 */
object Mesaj {
    private const val WP = "(?:whats?[ -]?app?|wh?at?sapp?|vh?ats?[ae]pp?|whats?up|wotsap|wp)"
    private val I = RegexOption.IGNORE_CASE
    private val AD = Regex("^(?:(?:hey|tamam|peki|hadi|selam)[ ,]+)?(?:(?:[jcçg][aeı]r[vw][iı][sz]|[uüoa]ltr[oa]n)[ ,.:!]+)?(?:(?:şimdi|lütfen|benim için)[ ,]+)?(?:telefon(?:um)?(?:da|dan)[ ,]+)?", I)
    private val UYGULAMA = Regex("(?<![\\p{L}\\d])$WP(?:'?[dt][ae]n?)?(?: üzerinden)?(?![\\p{L}\\d'])[ ,]*", I)
    private const val YAZ = "(?:yaz(?:ar mısın|abilir misin|sana|ıver)?|gönder(?:ir misin|ebilir misin|sene)?|at(?:ar mısın|abilir misin|sana|ıver)?|yolla(?:r mısın|yabilir misin|sana)?|ilet(?:ir misin)?)"
    private val SON = Regex("[ ,]+(?:diye[ ,]+)?(?:bir[ ]+)?(mesaj(?:ı|ını)?[ ]+)?$YAZ$", I)
    private val SON_MESAJ = Regex("[ ,]+(?:diye[ ,]+)?(?:bir[ ]+)?mesaj(?:ı|ını)?[ ]+$YAZ$", I)
    private val ORTA = Regex("^((?:[^ ,:]+[ ]+){0,3}?[^ ,:]+)[ ]+(?:bir[ ]+)?(?:mesaj[ ]+)?$YAZ(?:[ ]*[:,][ ]*|[ ]+)(.+)$", I)
    /** "geç kalacağımı yaz": olduğu gibi gönderilmez, cümleyi Claude kurar (Pilot). */
    private val DOLAYLI = Regex("(?:[ae]ca[gğ]|[dt][ıiuü][gğ])(?:ım|im|um|üm|ımız|imiz|umuz|ümüz)?(?:ı|i|u|ü|ını|ini|unu|ünü)$", I)
    /** "konumumu at", "fotoğrafı gönder", "100 lira gönder": metin değil, bir şey. Yazıyla gönderilirse saçma olur. */
    private val NESNE = Regex("(?<![\\p{L}])(?:konum|foto|resim|resm|video|dosya|pdf|link|belge|para|lira|tl|ses kayd|ekran görüntü|ekran resm|sticker|çıkartma|numara|kişi|bunu|şunu|onu|gif)\\p{L}*(?:'\\p{L}+)?$", I)
    private val YAZ_FIIL = Regex(" (?:diye .*|mesaj\\p{L}* .*|yaz\\p{L}*(?: mısın| misin)?)$", I)
    private val DEGIL = setOf("bana", "buna", "suna", "ona", "bize", "size", "sana", "neye", "nereye", "oraya", "buraya", "suraya", "deftere", "nota", "listeye", "takvime", "googlea", "worde", "excele")

    /** govde: "Oğuzhan'a selam". acik: WhatsApp ya da "mesaj" dendi; denmediyse kişi rehberde yoksa cümle PC'ye gider. */
    fun coz(metin: String): Komut? {
        val duz = metin.replace(Regex("[’`´‘]"), "'").replace("İ", "i").let { if (it.startsWith("I")) "ı" + it.drop(1) else it }
            .replace(Regex("\\s+"), " ").trim().replace(Regex("[ .!]+$"), "")
            .let { s -> s.trimEnd('?', ' ').let { if (SON.containsMatchIn(it)) it else s } } // "… yazar mısın?".replace(Regex("[ ,]+lütfen$", I), "")
        val t = AD.replace(duz, "")
        if (Regex("^(?:bilgisayar|pc|laptop|ekran)", I).containsMatchIn(t) || Regex("(?<!\\p{L})(?:sms|telegram|instagram|insta|mail|e-?posta|discord)", I).containsMatchIn(t.split(" ").take(3).joinToString(" "))) return null
        val u = UYGULAMA.find(t)?.takeIf { t.substring(0, it.range.first).count { c -> c == ' ' } <= 4 }
        val g = (if (u == null) t else t.removeRange(u.range)).trim()
        val son = SON.find(g)
        val mesajDendi = SON_MESAJ.containsMatchIn(g) || Regex("^\\S+(?: \\S+){0,3} mesaj $YAZ[ :,]", I).containsMatchIn(g)
        val acik = u != null || mesajDendi
        val govde = when {
            acik && ORTA.find(g)?.let { ':' in g || son == null } == true -> ORTA.find(g)!!.let { it.groupValues[1] + " " + it.groupValues[2] }
            son != null -> g.substring(0, son.range.first)
            else -> return null
        }.trim(' ', ',', ':')
        val ilk = kat(govde.substringBefore(' ')).replace("'", "")
        if (govde.isEmpty() || ilk in DEGIL) return null
        if (!acik && !(' ' in govde && Regex("[ae]$").containsMatchIn(kat(govde.split(" ").take(3).firstOrNull { Regex("[ae]$").containsMatchIn(kat(it)) } ?: "")))) return null
        val nesne = son != null && !YAZ_FIIL.containsMatchIn(g)
        if (nesne && !acik) return null
        if (nesne && NESNE.containsMatchIn(govde)) return Komut.Pilot(t)
        if (DOLAYLI.containsMatchIn(govde) || ilk == "kendime") return if (acik) Komut.Pilot(if (u != null) t else "WhatsApp'tan $t") else null
        return Komut.Mesaj(govde, acik, if (u != null) t else "WhatsApp'tan $t")
    }

    private val AKRABA = setOf("anne", "baba", "abi", "abla", "kardes", "dede", "babaanne", "anneanne", "teyze", "hala", "amca", "dayi", "kuzen", "hoca", "yenge", "enise")
    private fun duz(s: String) = kat(s).replace("'", "").replace(Regex("[^\\p{L}\\d]+"), " ").trim()

    /** "Oğuzhan'a" → oğuzhan; "Ayşe'ye" → ayse; "Mehmede" → mehmed, mehmet; "anneme" → annem, anne. */
    private fun kokler(sozcuk: String): List<String> {
        val k = kat(sozcuk)
        val out = linkedSetOf<String>()
        if ("'" in k) { if (!Regex("'(?:y?[ae]|n[ae])$").containsMatchIn(k)) return emptyList(); out += k.substringBeforeLast("'") }
        else {
            if (!Regex("[ae]$").containsMatchIn(k) || k.length < 3) return emptyList()
            if (Regex("[aeiou]y[ae]$").containsMatchIn(k)) out += k.dropLast(2)
            out += k.dropLast(1)
        }
        out.toList().forEach { s ->
            mapOf('d' to 't', 'b' to 'p', 'g' to 'k')[s.last()]?.let { out += s.dropLast(1) + it }
            if (s.endsWith("m") && s.dropLast(1) in AKRABA) out += s.dropLast(1)
            if (s.endsWith("im") && s.dropLast(2) in AKRABA) out += s.dropLast(2) // kardeşim
        }
        return out.filter { it.length >= 2 }
    }

    /** Rehberde eşleşen adlar + mesajın kendisi. Adı en uzun tutan okuma kazanır; hiç yoksa boş liste. */
    fun bul(govde: String, adlar: List<String>): Pair<List<String>, String> {
        val s = govde.split(" ")
        val rehber = adlar.distinct().map { it to duz(it) }.filter { it.second.isNotEmpty() }
        for (n in minOf(4, s.size) downTo 1) for (kok in kokler(s[n - 1].trim(',', ':'))) {
            val ad = duz((s.subList(0, n - 1) + kok).joinToString(" "))
            val es = rehber.filter { it.second == ad }.ifEmpty { rehber.filter { it.second.startsWith("$ad ") } }.ifEmpty { rehber.filter { it.second.endsWith(" $ad") } }
            if (es.isNotEmpty()) return es.map { it.first } to s.drop(n).joinToString(" ").trim(' ', ',', ':')
        }
        return emptyList<String>() to ""
    }

    /** "Hangisi?" cevabı: "ikincisi", "Yılmaz olan". Tek kişiye inmiyorsa null. */
    fun sec(cevap: String, adlar: List<String>): String? {
        val c = duz(Komutlar.sade(cevap))
        val sira = listOf("ilk|birinci|1", "ikinci|2", "ucuncu|3", "dorduncu|4").indexOfFirst { Regex("^(?:$it)(?:si|i|sini|sine|ye|ne)?$").matches(c) }
        if (sira >= 0) return adlar.getOrNull(sira)
        val soz = c.split(" ").filter { it !in setOf("olan", "olana", "yaz", "gonder", "kisi", "olani") }
        if (soz.isEmpty()) return null
        fun uyar(a: String, k: String) = duz(a).split(" ").any { p -> p == k || k in setOf("${p}a", "${p}e", "${p}ya", "${p}ye") }
        return adlar.filter { duz(it) == soz.joinToString(" ") }.ifEmpty { adlar.filter { a -> soz.all { uyar(a, it) } } }.singleOrNull()
    }

    /** Rehberdeki yazılış → uluslararası rakamlar (0532… → 90532…). Anlaşılmazsa null. */
    fun numara(ham: String): String? {
        val r = ham.filter { it.isDigit() }
        val n = when {
            ham.trim().startsWith("+") -> r; r.startsWith("00") -> r.drop(2); r.length == 11 && r.startsWith("0") -> "9$r"
            r.length == 10 && r.startsWith("5") -> "90$r"; r.length == 12 && r.startsWith("90") -> r; else -> return null
        }
        return n.takeIf { it.length in 8..15 }
    }
}
