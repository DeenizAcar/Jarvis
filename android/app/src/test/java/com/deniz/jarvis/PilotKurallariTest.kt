package com.deniz.jarvis

import com.deniz.jarvis.pilot.PilotKurallari as K
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class PilotKurallariTest {
    @Test fun riskliDugmeler() {
        for (e in listOf("Gönder", "GÖNDER", "Sil", "Paylaş", "Satın al", "Siparişi tamamla", "Ödeme yap", "Kaldır", "İzin ver", "Kabul et", "Onayla",
            "Sesli arama", "Görüntülü arama", "Yanıtla", "Oturumu kapat", "Takip et", "Send", "Delete", "Sıfırla", "Yükle", "Engelle"))
            assertTrue(e, K.riskli(e, ""))
        for (e in listOf("Ara", "Ekran, Parlaklık", "Bildirimler", "Gönderiler", "Koyu mod", "İletişim", "Ayarlar", "Geri", "7", "Silikon Vadisi", "Kapat", "Araçlar"))
            assertFalse(e, K.riskli(e, "x_button"))
        assertTrue(K.riskli("", "")); assertTrue(K.riskli("", "com.whatsapp:id/send_button")); assertTrue(K.riskli("Ara", "", paket = "com.samsung.android.dialer"))
        assertTrue(K.riskli("Yorum yap", "", taslak = true)); assertFalse(K.riskli("Yorum yap", ""))
    }

    @Test fun odemeSorulur() {
        for (e in listOf("Satın al", "SATIN AL", "Ödeme yap", "Öde", "Siparişi tamamla", "Sepeti onayla", "Hemen al", "Para gönder", "Bağış yap", "Buy now", "Pay", "₺49,99", "49,99 TL", "₺57,99/ay", "1 dokunuşla satın al"))
            assertTrue(e, K.odemeRiski(e, "", ""))
        assertTrue(K.odemeRiski("", "com.x:id/btnPay", ""))
        for (ekran in listOf("text \"Sepetim (2)\"", "text \"Toplam tutar\"", "text \"Ödeme yöntemi\"", "text \"₺57,99/ay\"", "text \"Order total\""))
            for (e in listOf("", "Onayla", "Devam", "Tamam", "Evet", "Continue", "Abone ol")) assertTrue("$e / $ekran", K.odemeRiski(e, "", ekran))
        assertTrue(K.odemeRiski("Gönder", "", "text \"Para gönder\" field \"IBAN\""))
    }

    @Test fun odemeDegilseUltronSormaz() {
        for (e in listOf("Gönder", "Sil", "Paylaş", "Kaldır", "Onayla", "Yükle", "Ara", "", "Tamam", "Oturumu kapat", "Abone ol", "Ödevler", "Takip et"))
            assertFalse(e, K.odemeRiski(e, "x_button", "text \"Merhaba, 19:30'da buluşalım\""))
        assertFalse(K.odemeRiski("Sepete ekle", "", "text \"299 TL\" button \"Sepetim\"")); assertFalse(K.odemeRiski("Siparişlerim", "", ""))
        assertFalse(K.odemeRiski("Geri", "", "text \"Sepetim\"")); assertFalse(K.odemeRiski("Gönder", "", "text \"ödemeyi yaptım\""))
        assertFalse(K.odemeRiski("Kulaklık, 299 TL, ücretsiz kargo", "", "text \"Sepetim\""))
    }

    @Test fun yasakUygulamalar() {
        for (a in listOf("com.garanti.cepsubesi", "com.akbank.android.apps.akbank_direkt", "com.ziraat.ziraatmobil", "com.pozitron.iscep", "com.ykb.android",
            "com.vakifbank.mobile", "com.tmobtech.halkbank", "com.finansbank.mobile.cepsube", "Enpara.com Cep Şubesi", "Papara", "tr.gov.turkiye.edevlet.kapisi e-Devlet",
            "com.samsung.android.spay", "com.google.android.apps.walletnfcrel", "Samsung Wallet", "com.google.android.apps.authenticator2", "com.x8bit.bitwarden",
            "com.google.android.permissioncontroller", "Yapı Kredi Mobil", "BtcTurk")) assertTrue(a, K.yasak(a))
        for (a in listOf("com.whatsapp", "WhatsApp", "com.android.settings", "Ayarlar", "com.instagram.android", "com.spotify.music", "Hesap Makinesi", "com.sec.android.app.clockpackage"))
            assertFalse(a, K.yasak(a))
        assertTrue(K.yasakAdres("https://www.isbank.com.tr/giris")); assertTrue(K.yasakAdres("sube.garantibbva.com.tr")); assertTrue(K.yasakAdres("giris.turkiye.gov.tr/x"))
        assertFalse(K.yasakAdres("google.com/search?q=akbank.com")); assertFalse(K.yasakAdres("tr.wikipedia.org/wiki/Banka")); assertFalse(K.yasakAdres("booking.com"))
        assertTrue(K.kartAlani("Kart numarası")); assertFalse(K.kartAlani("Kartlar"))
    }

    @Test fun komutOkuma() {
        assertEquals(K.Adim("open", null, "Ayarlar"), K.oku("open \"Ayarlar\"")); assertEquals(K.Adim("type", 4, "Ali'ye \"selam\""), K.oku("type #4 \"Ali'ye \\\"selam\\\"\""))
        assertEquals(K.Adim("press", null, "back"), K.oku("press back")); assertNull(K.oku("press volume")); assertNull(K.oku("Tamam, yapıyorum")); assertNull(K.oku("click"))
        assertEquals(K.Adim("wait", null, "3000"), K.oku("wait 99999")); assertEquals(2, K.komutlar("type #1 \"a\nb\"\npress enter").size)
        assertEquals(0, K.sec(listOf("Gönder", "7"), null, "GÖNDER").first); assertNull(K.sec(listOf("a", "a"), null, "a").first); assertEquals(1, K.sec(listOf("a", "a"), 2, "a").first)
    }

    @Test fun gizleme() {
        assertEquals("[gizli]", K.ort("4242 4242 4242 4242")); assertEquals("Doğrulama kodun: [gizli]", K.ort("Doğrulama kodun: 482913"))
        assertEquals("Toplantı 14:30", K.ort("Toplantı 14:30")); assertFalse(K.yazilabilir("4242424242424242"))
        assertEquals("9", K.kanitsiz("5 + 4 = 9", "text \"55\"\nbutton \"9\"")); assertNull(K.kanitsiz("5 + 4 = 9", "text \"9\""))
        assertTrue(K.enterGuvenli("Ara", "")); assertFalse(K.enterGuvenli("Mesaj", "com.whatsapp:id/entry")); assertTrue(K.enterGuvenli("", "search_src_text"))
    }
}
