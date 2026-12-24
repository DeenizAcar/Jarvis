package com.deniz.jarvis

import com.deniz.jarvis.phone.Komut
import com.deniz.jarvis.phone.Komutlar
import org.junit.Assert.assertEquals
import org.junit.Test

class KomutTest {
    private fun e(c: String, k: Komut?, pc: Boolean = true) = assertEquals("$c (pc=$pc)", k, Komutlar.coz(c, pc))

    @Test fun fenerPil() {
        e("Feneri aç", Komut.Fener(true)); e("el fenerini yakar mısın?", Komut.Fener(true)); e("Jarvis, feneri kapat.", Komut.Fener(false))
        e("şarjım ne kadar", Komut.Pil); e("Pilim yüzde kaç?", Komut.Pil); e("telefonun şarjı kaç", Komut.Pil); e("bilgisayarın pili kaç", null)
        e("fener kapatılmış mı", null)
    }

    @Test fun alarm() {
        e("7 buçuğa alarm kur", Komut.Alarm(7, 30)); e("yarın sabah yediye alarm kur", Komut.Alarm(7, 0, true))
        e("Akşam 8'e alarm kur.", Komut.Alarm(20, 0)); e("07:45'e alarm kur", Komut.Alarm(7, 45)); e("beni 6.30'da uyandır", Komut.Alarm(6, 30))
        e("dokuza yirmi kala alarm kur", Komut.Alarm(8, 40)); e("yediyi çeyrek geçeye alarm kur", Komut.Alarm(7, 15))
        e("on bire alarm kur", Komut.Alarm(11, 0)); e("saat yirmi iki otuza alarm kur", Komut.Alarm(22, 30))
        e("hafta içi 7'ye alarm kur", Komut.Alarm(7, 0, gunler = listOf(2, 3, 4, 5, 6))); e("ilaç için 9'a alarm kur", Komut.Alarm(9, 0, etiket = "ilaç"))
        e("alarmları göster", Komut.AlarmlariGoster); e("alarmı kapat", Komut.AlarmlariGoster); e("alarm kurma", null); e("8'de alarm çaldı mı", null)
        assertEquals(true, Komutlar.coz("cuma 8'e alarm kur", true) is Komut.Olmaz)
    }

    @Test fun zamanlayici() {
        e("10 dakika zamanlayıcı kur", Komut.Zamanlayici(600)); e("on beş dakikalık sayaç başlat", Komut.Zamanlayici(900))
        e("yarım saat sonra beni uyandır", Komut.Zamanlayici(1800)); e("1 saat 20 dakika sonraya alarm kur", Komut.Zamanlayici(4800))
        e("makarna için 8 dakika zamanlayıcı kur", Komut.Zamanlayici(480, "makarna")); e("bir buçuk saat zamanlayıcı kur", Komut.Zamanlayici(5400))
        e("10 dakika sonra çayı hatırlat", null); e("10 dakika sonra çayı hatırlat", Komut.Zamanlayici(600, "çayı"), false)
        e("akşam 8'de ödevi hatırlat", Komut.Alarm(20, 0, etiket = "ödevi"), false)
    }

    @Test fun sesMuzik() {
        e("sesi aç", null); e("sesi aç", Komut.SesDegis(true), false); e("telefonun sesini kıs", Komut.SesDegis(false))
        e("telefonun sesini yüzde 40 yap", Komut.Ses(40)); e("telefonda sesi kapat", Komut.Ses(0)); e("telefonu sessize al", Komut.Zil(true, false))
        e("telefonu titreşime al", Komut.Zil(false, true)); e("müziği durdur", null); e("telefonda müziği durdur", Komut.Medya("dur"))
        e("sonraki şarkı", Komut.Medya("sonraki"), false); e("telefonda Duman çal", Komut.Cal("duman")); e("telefonu çal", null, false)
        e("ışığı yüzde 40 yap", null, false)
    }

    @Test fun aramaUygulama() {
        e("0532 123 45 67'yi ara", Komut.NumaraAra("05321234567")); e("annemi ara", Komut.KisiAra("annemi")); e("Ahmet'i arar mısın", Komut.KisiAra("ahmeti"))
        e("Google'da kedi ara", null); e("youtube'da ara", null); e("internette ara", null)
        e("Spotify'ı aç", null); e("telefonda Instagram'ı aç", Komut.Uygulama("ınstagramı", true)); e("Spotify'ı aç", Komut.Uygulama("spotifyı", false), false)
        e("telefonun wifi ayarlarını aç", Komut.Ayar("wifi")); e("bilgisayarda spotify aç", null, false)
        assertEquals(listOf("annemi", "annem", "anne"), Komutlar.adaylar("annemi").take(3))
        assertEquals(true, "mehmet" in Komutlar.adaylar("mehmedi"))
    }

    @Test fun hitapVeMod() {
        e("Ultron, feneri aç", Komut.Fener(true)); e("Hey Ultron feneri kapat", Komut.Fener(false)); e("Tamam Jarvis, feneri aç.", Komut.Fener(true))
        e("Ultron, telefonda WhatsApp'tan Ali'ye geliyorum yaz", Komut.Pilot("WhatsApp'tan Ali'ye geliyorum yaz")); e("feneri aç Ultron", Komut.Fener(true))
        for (c in listOf("Ultron moduna geç", "ultron modunu aç", "Jarvis'e dön", "Ultron'u aç", "Jarvis, ultron moduna geç", "Ultron", "ultrondan çık")) e(c, null, false)
        for (c in listOf("Ultron, feneri aç", "hey ultron", "Altron ışığı aç", "selam Ultron ne var")) assertEquals(c, true, Komutlar.hitap(c))
        for (c in listOf("Jarvis, saat kaç", "Hey Carvis feneri aç", "JARVİS")) assertEquals(c, false, Komutlar.hitap(c))
        for (c in listOf("feneri aç", "bana ultronu anlat", "tamam", "")) assertEquals(c, null, Komutlar.hitap(c))
    }

    @Test fun modBilgisi() {
        val u = com.deniz.jarvis.data.StatusDto(mod = "ultron", renk = "kırmızı", renkler = listOf("255,84,66", "205,40,40", "255,170,70")).tema()
        assertEquals("Ultron", u.ad); assertEquals(true, u.gecerli(29 * 60_000L).ultron); assertEquals(false, u.gecerli(31 * 60_000L).ultron)
        assertEquals("111,208,255", com.deniz.jarvis.data.StatusDto(renkler = listOf("x")).tema().renkler[0])
    }

    @Test fun ders() {
        for (pc in listOf(true, false)) {
            e("Dersi kaydet.", Komut.DersKaydet(""), pc); e("Java dersini kaydet", Komut.DersKaydet("Java"), pc); e("ingilizce dersini kaydetmeye başla", Komut.DersKaydet("İngilizce"), pc)
            e("Jarvis, dersi kayda al", Komut.DersKaydet(""), pc); e("dersi bitir", Komut.DersBitir, pc); e("ders bitti", Komut.DersBitir, pc)
        }
        e("ders bitti mi", null); e("bu dersi seviyorum", null); e("ders kayıtlarını sil", null); e("java dersinin notunu aç", null); e("dersi kaydetme", null)
    }

    @Test fun kameraPilot() {
        e("menüyü çevir", Komut.Bak("menüyü çevir")); e("kamerayla bak bu çiçek ne", Komut.Bak("bu çiçek ne")); e("şuna bak", Komut.Bak(Komutlar.BAK))
        e("kamerayı aç", Komut.KameraAc); e("elimdeki ne", Komut.Bak("elimdeki ne"))
        e("telefonda WhatsApp'tan Ali'ye geliyorum yaz", Komut.Pilot("WhatsApp'tan Ali'ye geliyorum yaz"))
        e("Telefonumda ayarlardan koyu modu aç.", Komut.Pilot("ayarlardan koyu modu aç")); e("telefonda konuştuğum kişi kimdi", null)
        e("telefonda WhatsApp'tan Ali'ye yaz: geliyorum", Komut.Pilot("WhatsApp'tan Ali'ye yaz: geliyorum"))
        e("bugün hava nasıl", null); e("bugün hava nasıl", null, false); e("ödevlerim ne durumda", null, false); e("saat kaç", null)
    }
}
