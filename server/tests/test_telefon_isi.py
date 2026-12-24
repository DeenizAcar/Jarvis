"""Telefondan söylenen uygulama işi PC ajanına gitmez (24 Ara)."""
from jarvis.modules.telefon import telefon_isi as t

for soz, gorev, bekle in [
    ("Ultron WhatsApp'tan Ali'ye naber yaz", "WhatsApp Web'de Ali'ye naber yaz", True),
    ("Ali'ye haber versene geliyorum", "WhatsApp'tan Ali'ye geliyorum yaz", True),
    ("Instagram'da son hikayeye bak", "Instagram'ı aç", True),
    ("bilgisayarda WhatsApp'tan Ali'ye selam yaz", "WhatsApp Web'de yaz", False),
    ("Chrome'da Instagram aç", "Instagram'ı aç", False),
    ("Learn'de ödevi aç", "Learn'de ödev sayfasını aç", False),
]:
    assert t(soz, gorev) is bekle, soz
print("test_telefon_isi: tamam")
