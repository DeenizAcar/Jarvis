package com.deniz.jarvis

import com.deniz.jarvis.phone.Komut
import com.deniz.jarvis.phone.Komutlar
import com.deniz.jarvis.phone.Mesaj
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class MesajTest {
    private val rehber = listOf("Oğuzhan", "Ayşe Yılmaz", "Ali Demir", "Ali Kaya", "Annem", "Mehmet Hoca", "Emre Can Öz", "Oğuzcan", "Işıl", "Ece", "Pelin 🌸", "Kardeş")
    private fun b(cumle: String, kim: String?, ne: String) {
        for (pc in listOf(true, false)) {
            val k = Komutlar.coz(cumle, pc)
            assertTrue("$cumle → $k", k is Komut.Mesaj)
            val (es, m) = Mesaj.bul((k as Komut.Mesaj).govde, rehber)
            assertEquals(cumle, kim, es.singleOrNull()); if (kim != null) assertEquals(cumle, ne, m)
        }
    }

    @Test fun kimeNe() {
        b("Ultron Whatsapp'dan Oğuzhan'a naber yaz.", "Oğuzhan", "naber") // 24 Ara'da yapamadığı cümle
        b("ultron whatsapptan oğuzhana selam yaz", "Oğuzhan", "selam"); b("Ultron, WhatsApp’tan Oğuzhan’a selam yazar mısın?", "Oğuzhan", "selam")
        b("Oğuzhan'a WhatsApp'tan geliyorum yaz", "Oğuzhan", "geliyorum"); b("Oğuzhan'a selam yaz", "Oğuzhan", "selam")
        b("telefonda WhatsApp'tan Oğuzhan'a yaz: 10 dakikaya oradayım", "Oğuzhan", "10 dakikaya oradayım")
        b("whats app'tan anneme geç geleceğim diye mesaj at", "Annem", "geç geleceğim"); b("Emre Can'a neredesin yaz", "Emre Can Öz", "neredesin")
        b("WhatsApp'tan Mehmet Hoca'ya Merhaba hocam, bugün ders var mı? yaz", "Mehmet Hoca", "Merhaba hocam, bugün ders var mı?")
        b("whatsapptan ışıla bilgisayar bozuldu yaz", "Işıl", "bilgisayar bozuldu"); b("whatsapptan ayşeye 7ye alarm kur yaz", "Ayşe Yılmaz", "7ye alarm kur")
        b("Pelin'e iyi geceler yaz", "Pelin 🌸", "iyi geceler"); b("kardeşime eve gel yaz", "Kardeş", "eve gel"); b("WhatsApp'tan Oğuzhan'a mesaj at", "Oğuzhan", "")
        b("WhatsApp'tan Oğuzhan'a yaz geliyorum", "Oğuzhan", "geliyorum"); b("Oğuzhan'a mesaj at, 5 dakikaya aşağıdayım", "Oğuzhan", "5 dakikaya aşağıdayım")
    }

    @Test fun belirsizVeYok() {
        b("WhatsApp'tan Ali'ye selam yaz", null, "") // iki Ali: sorulur
        assertEquals(listOf("Ali Demir", "Ali Kaya"), Mesaj.bul("Ali'ye selam", rehber).first)
        b("WhatsApp'tan Ecem'e selam yaz", null, "") // Ece'ye gitmesin
        b("WhatsApp'tan Oğuz'a selam yaz", null, "") // Oğuzhan'a gitmesin
        val a = listOf("Ali Demir", "Ali Kaya")
        assertEquals("Ali Kaya", Mesaj.sec("Kaya olan", a)); assertEquals("Ali Kaya", Mesaj.sec("ikincisi", a)); assertEquals("Ali Demir", Mesaj.sec("Ali Demir'e", a))
        assertNull(Mesaj.sec("Ali", a)); assertNull(Mesaj.sec("saat kaç", a)); assertNull(Mesaj.sec("üçüncü", a))
    }

    @Test fun mesajDegil() {
        for (c in listOf("bana bir şiir yaz", "python kodu yaz", "deftere süt al yaz", "bilgisayarda WhatsApp'tan Ali'ye selam yaz", "Ali'ye mail yaz", "Ali'ye konumumu at", "Ali'ye 100 lira gönder", "Ali'ye ödevi gönder", "saat kaç", "WhatsApp'ta kaç mesaj var"))
            assertTrue(c, Komutlar.coz(c, true) !is Komut.Mesaj)
        assertTrue(Komutlar.coz("WhatsApp'tan Oğuzhan'a geç kalacağımı yaz", true) is Komut.Pilot)
        assertTrue(Komutlar.coz("WhatsApp'tan kendime naber yaz", true) is Komut.Pilot)
    }

    @Test fun telefonunUygulamalari() {
        for (c in listOf("Ultron, Instagram'dan Ali'nin son gönderisini aç", "Telegram'dan Ali'ye selam yaz", "Oğuzhan'ı WhatsApp'tan ara", "WhatsApp'tan Ali'ye konumumu at", "WhatsApp'tan Ali'ye son fotoğrafı gönder", "WhatsApp'tan Oğuzhan'a geç kalacağımı söyle"))
            Komutlar.coz(c, true).let { assertTrue("$c → $it", it is Komut.Pilot) }
        assertEquals(Komut.Uygulama("whatsappı", false), Komutlar.coz("WhatsApp'ı aç", true)); assertNull(Komutlar.coz("Spotify'ı aç", true)); assertNull(Komutlar.coz("bilgisayarda Instagram'ı aç", true))
    }

    @Test fun numara() {
        for (n in listOf("+90 532 111 22 33", "0532 111 22 33", "532-111-2233", "0090 532 111 2233", "905321112233")) assertEquals(n, "905321112233", Mesaj.numara(n))
        assertNull(Mesaj.numara("155")); assertEquals("4915112345678", Mesaj.numara("+49 151 12345678"))
    }
}
