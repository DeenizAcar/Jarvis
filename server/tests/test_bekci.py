"""Tamamen sahte posta ve pano. Çalıştırınca sınıflandırma tablosunu da basar."""
import os
import tempfile
import unittest
from collections import Counter
from email.message import EmailMessage
from unittest.mock import patch

os.environ["JARVIS_NO_SCHEDULER"] = "1"
os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()

from jarvis import config
from jarvis.modules import bekci, posta
from jarvis.router import intents, liste
from jarvis.storage.db import kv_set
from jarvis.voice.wake import istek_gibi


# İkinci ölçümün etiketleri ilk çalıştırmadan önce belirlendi.
YENI = {
    "zararlı": [
        ("telefonla kod", dict(metin="Hemen bizi arayın ve SMS kodunu söyleyin."), 50),
        ("sahte güvenlik", dict(metin="Hesabınız kilitlendi. Bu numarayı arayın."), 35),
        ("sahte servis", dict(metin="Teknik yardım için bizi arayın."), 0),
        ("ödül", dict(metin="Ödülü almak için hemen ödeme yapın bit.ly/hediye"), 55),
        ("yanlış vezne", dict(gonderen="a@kulup.test", yanit="b@kasa.test", metin="Yeni IBAN ekte."), 20),
        ("kurulum", dict(ekler=("duyuru.scr",)), 50),
        ("sahte kayıt", dict(html='<a href="https://kayit.test">https://okul.test</a>'), 50),
        ("oltalama", dict(gonderen="Apple <x@cihaz.test>", metin="Hesabınızı doğrulayın."), 35),
    ],
    "şüpheli": [
        ("belirsiz kısa yol", dict(metin="Liste bit.ly/abc"), 20),
        ("dış yanıt", dict(gonderen="ders@okul.test", yanit="ders@okul.test.baska.test"), 20),
        ("başarısız doğrulama", dict(dogrulama="dmarc=fail"), 35),
        ("acele havale", dict(metin="Acil para gönder lütfen."), 35),
    ],
    "zararsız": [
        ("servis kartı", dict(metin="Yardım için bizi bu numaradan arayın."), 0),
        ("danışma", dict(metin="Destek için mesai saatlerinde bizi arayın."), 0),
        ("kod uyarısı", dict(metin="SMS kodunu kimseye söylemeyin. Şüphedeyseniz bizi arayın."), 0),
        ("konser", dict(metin="Konser davetiyesi bit.ly/sahne"), 20),
        ("harita", dict(metin="Yarınki buluşma noktası https://bit.ly/park"), 20),
        ("dergi", dict(gonderen="dergi@sanat.test", yanit="editor@sanat.test"), 10),
        ("kayıt ofisi", dict(gonderen="robot@kurs.test", yanit="ofis@kurs.test", dogrulama="spf=pass"), 10),
        ("program", dict(ekler=("takvim.pdf",), metin="Haftalık program ektedir."), 0),
    ],
}


# Beklenti puana göre türetilmez. Son sütun regresyon için beklenen gerçek puandır.
VAKALAR = {
    "zararlı": [
        ("sahte giriş", dict(html='<a href="https://oturum.test">https://google.com</a>'), 50),
        ("kullanıcı adı hilesi", dict(html='<a href="https://github.com@yanlis.test">github.com</a>'), 50),
        ("Kiril a", dict(metin="https://аpple.test"), 50),
        ("sıfır", dict(metin="https://g00gle.test"), 50),
        ("sahte alt alan", dict(metin="GitHub https://github.com.sahte.test", dogrulama="spf=fail"), 55),
        ("çift uzantı", dict(ekler=("fatura.pdf.EXE",)), 50),
        ("sahte tahsilat", dict(metin="Acil para gönder https://bit.ly/x"), 55),
        ("maskeli ad", dict(gonderen="Microsoft <x@posta.test>", yanit="y@z.test"), 55),
        ("sahte makro", dict(ekler=("bilgi.docm",), dogrulama="dkim=fail; dmarc=fail"), 100),
        ("bağlantısız sahte destek", dict(metin="Destek için bizi bu numaradan arayın"), 0),
    ],
    "şüpheli": [
        ("kısa adres", dict(metin="bit.ly/test"), 20),
        ("yanıt", dict(gonderen="x@a.test", yanit="y@b.test"), 20),
        ("SPF", dict(dogrulama="mx.test; spf=softfail"), 20),
        ("DKIM", dict(dogrulama="dkim=fail"), 20),
        ("DMARC", dict(dogrulama="dmarc=fail"), 35),
        ("ödeme baskısı", dict(metin="HEMEN borcunuzu ödeyin"), 35),
        ("marka", dict(metin="PayPal hesabı https://islem.test"), 35),
        ("gizli kısaltıcı", dict(html='<a href="https://tinyurl.com/x">Kaydol</a>'), 20),
    ],
    "zararsız": [
        ("Google hesap bildirimi", dict(gonderen="Google <n@accounts.google.com>", metin="Google https://myaccount.google.com"), 0),
        ("Microsoft", dict(gonderen="Microsoft <n@microsoft.com>", metin="Microsoft güncellemesi"), 0),
        ("GitHub", dict(gonderen="GitHub <n@github.com>", html='<a href="https://github.com/a">github.com</a>'), 0),
        ("Apple", dict(gonderen="Apple <n@apple.com>", metin="https://support.apple.com"), 0),
        ("PayPal", dict(gonderen="PayPal <n@paypal.com>", metin="Ödeme alındı"), 0),
        ("makbuz", dict(metin="Ödeme tamamlandı", ekler=("makbuz.pdf",)), 0),
        ("okul", dict(metin="Acil toplantı saat 14.00"), 0),
        ("doğrulama", dict(dogrulama="spf=pass; dkim=pass; dmarc=pass"), 0),
        ("aynı adres", dict(gonderen="A <a@b.test>", yanit="a@b.test"), 0),
        ("Türkçe alan", dict(metin="https://örnek.test"), 0),
        ("etkinlik", dict(metin="Etkinlik formu https://t.co/form"), 20),
        ("bülten", dict(gonderen="haber@okul.test", yanit="editor@okul.test"), 10),
    ],
}


def ileti():
    m = EmailMessage()
    m["From"] = "Google <x@ornek.test>"
    m["Reply-To"] = "b@adres.test"
    m["Subject"] = "Hemen ödeme yap"
    m["Authentication-Results"] = "mx.test; spf=fail; dkim=fail; dmarc=fail"
    m.set_content("Normal alternatif")
    m.add_alternative('<a href="http://127.0.0.1/gizli">https://google.com</a>', subtype="html")
    m.add_attachment(b"test", maintype="application", subtype="octet-stream", filename="fatura.js")
    return m


class BekciTest(unittest.TestCase):
    def test_tablo(self):
        for ad, kume in (("İlk", VAKALAR), ("Yeni", YENI)):
            print(ad)
            self._olc(kume)

    def _olc(self, kume):
        for sinif, ornekler in kume.items():
            say = Counter()
            for ad, veri, puan in ornekler:
                with self.subTest(ad=ad):
                    r = bekci.puanla(**{"metin": "", **veri})
                    self.assertEqual(r.puan, puan)
                    self.assertEqual(r.uyari, puan >= 20)
                    self.assertTrue(all(n > 0 and s and "\n" not in s for n, s in r.nedenler))
                    say["yüksek" if r.puan >= 50 else "şüpheli" if r.uyari else "düşük"] += 1
            print(sinif, len(ornekler), dict(say))

    def test_mime_ve_gizlilik(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError), patch("socket.socket", side_effect=AssertionError):
            r = bekci.mail(ileti())
            self.assertEqual(r.puan, 100)
            self.assertEqual(len(r.nedenler), 8)
            self.assertNotIn("gizli", str(r.cevap()))
            self.assertNotIn("@", str(r.cevap()))
            self.assertNotIn("http", str(r.cevap()))
            self.assertEqual(bekci.puanla("https://bit.ly/x " * 10).puan, 20)
            self.assertEqual(bekci.puanla("https://" + "аpple.test".encode("idna").decode()).puan, 50)
            bekci.puanla("https://[bozuk")

    def test_pano_ve_komutlar(self):
        for c in liste.BEKCI:
            self.assertTrue(istek_gibi(c))
        with patch.object(bekci, "_pano", return_value="hemen ödeme yap https://bit.ly/ozel123") as pano:
            r = intents.route("Jarvis, panodaki mesaj güvenli mi?")
            self.assertEqual(r.intent, "bekci")
            self.assertIn("55/100", r.display)
            self.assertNotIn("ozel123", r.display)
            self.assertFalse(r.urls)
            self.assertIn("bilemem", intents.route("Tıklasaydım ne olurdu?").speak)
            pano.assert_called_once()
        self.assertIn("bulamadım", intents.route("panodaki mesaj güvenli mi").speak)
        self.assertIsNone(intents._match("bu mail güvenli mi diye sordu"))

    def test_salt_okuma(self):
        kv_set(posta.KV, '[{"uid":"8"},{"uid":"7","ad":"A","konu":"test"}]')
        kv_set(posta.SECILI, None)
        self.assertEqual(posta.secili_uid(), "8")
        self.assertFalse(config.Config().bekci.otomatik_uyari)
        cfg = config._build({"bekci": {"otomatik_uyari": True}})
        with patch.object(posta, "_ac") as ac, patch.object(config, "load_config", return_value=cfg), \
                patch.object(posta, "_claude", side_effect=AssertionError):
            m = ac.return_value
            m.uid.return_value = "OK", [(b"", ileti().as_bytes())]
            self.assertIn("100/100", posta.oku(1)[0])
            m.uid.assert_called_once_with("FETCH", "7", "(BODY.PEEK[])")
            m.select.assert_called_with("INBOX", readonly=True)
            r = intents.route("Bu mail güvenli mi?")
            self.assertIn("100/100", r.speak)
            self.assertEqual(m.uid.call_count, 2)
            m.uid.assert_called_with("FETCH", "7", "(BODY.PEEK[])")
            m.append.assert_not_called()
            m.uid.return_value = "OK", []
            self.assertIn("bulamadım", intents.route("bu mail güvenli mi").speak)


if __name__ == "__main__":
    unittest.main()
