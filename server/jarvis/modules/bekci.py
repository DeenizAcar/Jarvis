"""Yerel oltalama denetimi. İletideki adresleri çözmez, açmaz veya yanıta koymaz."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import parseaddr
from urllib.parse import urlsplit

from jarvis.testguard import real_effect

_MARKA = {"google": "google.com", "microsoft": "microsoft.com", "apple": "apple.com",
          "github": "github.com", "paypal": "paypal.com"}
_KISA = {"bit.ly", "tinyurl.com", "t.co", "is.gd", "cutt.ly", "goo.gl", "ow.ly", "rb.gy"}
_BENZER = str.maketrans("01іоаерсхуӏαο", "olioaepcxylao")
_URL = re.compile(r"""(?i)\b(?:https?://|www\.)[^\s<>"']+|(?<![\w@.-])(?:[\w-]+\.)+(?:com|org|net|tr|ly|co|gl|gd|gy|test)\b""")
_EK = re.compile(r"\.(exe|scr|bat|cmd|com|js|jse|vbs|vbe|ps1|hta|lnk|msi|iso|img|docm|xlsm|jar|reg|wsf|pif)$", re.I)
_ACIL = re.compile(r"\b(acil|hemen|derhal|son (?:şans|uyarı|gün)|bugün|urgent|immediately|within \d+ hours|\d+ saat içinde)\b", re.I)
_ODE = re.compile(r"\b(öde(?:yin|yiniz|me yap\w*|meniz\w*|meyi tamamla\w*)?|para (?:gönder|aktar)\w*|havale yap\w*|pay now|send money)\b", re.I)
_ARA = re.compile(r"\b(?:bizi|beni|numarayı|numaradan|hattını|merkezini) ara(?:yın(?:ız)?)?\b", re.I)
_BASKI = re.compile(r"\b(?:acil|hemen|derhal|(?:hesabınız|kartınız) (?:kilitlendi|kapatılacak|askıya alındı))\b", re.I)
_KOD_ISTE = re.compile(
    r"\b(?:sms|doğrulama|onay|tek kullanımlık) kodunu(?:zu)? (?:bize |bana )?"
    r"(?:söyle(?:yin)?|ilet(?:in)?|paylaş(?:ın)?|ver(?:in)?)\b", re.I)
_ESIK = 20


@dataclass(frozen=True)
class Sonuc:
    nedenler: tuple[tuple[int, str], ...]

    @property
    def puan(self) -> int:
        return min(100, sum(n for n, _ in self.nedenler))

    @property
    def uyari(self) -> bool:
        return self.puan >= _ESIK

    def cevap(self) -> tuple[str, str]:
        if self.uyari:
            karar = "Tehlikeli görünüyor" if self.puan >= 50 else "Şüpheli görünüyor"
            soz = f"{karar}. {self.nedenler[0][1]}"
        else:
            soz = "Belirgin bir sorun görmedim. Bu bir güvence değil."
        soz += f" Risk puanı {self.puan}/100."
        return soz, "\n".join([soz, *(f"+{n} {s}" for n, s in self.nedenler)])


def _alan(adres: str) -> str:
    try:
        ad = urlsplit(adres if "://" in adres or adres.startswith("//") else "//" + adres).hostname
        if not ad or len(ad) > 253:
            return ""
        ad = ad.lower().rstrip(".")
        return ad.encode("ascii").decode("idna") if ad.isascii() else ad
    except ValueError:
        return ""


def _resmi(ad: str, kok: str) -> bool:
    return ad == kok or ad.endswith("." + kok)


def _taklit(ad: str) -> bool:
    for etiket in ad.split("."):
        alfabe = {unicodedata.name(c, "").split(" ")[0] for c in etiket if c.isalpha()}
        if len(alfabe & {"LATIN", "CYRILLIC", "GREEK"}) > 1:
            return True
        sade = unicodedata.normalize("NFKD", etiket.translate(_BENZER)).encode("ascii", "ignore").decode()
        if sade != etiket and sade in _MARKA:
            return True
    return False


def puanla(metin: str, *, gonderen: str = "", yanit: str = "", dogrulama: str = "",
           ekler: tuple[str, ...] = (), html: str = "") -> Sonuc:
    """Aynı sinyal tekrarlanınca puan artmaz. Sonuçta yalnız sabit açıklamalar kalır."""
    neden = {}
    alanlar = set()
    if html:
        from bs4 import BeautifulSoup

        sayfa = BeautifulSoup(html, "html.parser")
        metin += "\n" + sayfa.get_text(" ", strip=True)
        for a in sayfa.find_all("a", href=True):
            hedef = a["href"].strip()
            if not hedef.lower().startswith(("https://", "http://", "//")):
                continue
            gercek = _alan(hedef)
            alanlar.add(gercek)
            gorunen = _URL.search(a.get_text("", strip=True))
            if gorunen and _alan(gorunen.group()) != gercek:
                neden["Görünen bağlantı ile gerçek hedefin alan adları farklı."] = 50

    alanlar.update(_alan(x.group()) for x in _URL.finditer(metin))
    alanlar.discard("")
    ad, adres = parseaddr(gonderen)
    kaynak = _alan(adres.rsplit("@", 1)[1]) if "@" in adres else ""
    cevap = parseaddr(yanit)[1] if yanit else ""
    if yanit and adres and cevap.casefold() != adres.casefold():
        # Yalnız posta kutusu değişiyorsa işareti koru, tek başına alarm verme.
        if kaynak and "@" in cevap and cevap.rsplit("@", 1)[1].lower() == adres.rsplit("@", 1)[1].lower():
            neden["Yanıt adresi aynı alan adında farklı bir posta kutusu."] = 10
        else:
            neden["Yanıt adresi (Reply-To) gönderenden farklı."] = 20
    if any(_taklit(x) for x in alanlar | {kaynak}):
        neden["Alan adında benzer harfler veya karışık alfabe var."] = 50
    for marka, kok in _MARKA.items():
        iddia = rf"\b{marka}\b"
        if ((kaynak and re.search(iddia, ad, re.I) and not _resmi(kaynak, kok))
                or any(marka in x and not _resmi(x, kok) for x in alanlar | {kaynak})
                or (re.search(iddia, metin, re.I) and alanlar and not _resmi(kaynak, kok)
                    and not any(_resmi(x, kok) for x in alanlar))):
            neden["Marka adı geçiyor ama adres bilinen resmî alan adıyla uyuşmuyor."] = 35
            break
    if any(_resmi(x, k) for x in alanlar for k in _KISA):
        neden["Kısaltılmış bağlantı son hedefi gizliyor."] = 20
    metin = " ".join(metin.split())
    if _KOD_ISTE.search(metin):
        neden["Doğrulama kodunu paylaşmanız isteniyor."] = 50
    elif _ARA.search(metin) and _BASKI.search(metin):
        neden["Baskı kuran bir ifadeyle birlikte telefonla arama isteği var."] = 35
    if _ACIL.search(metin) and _ODE.search(metin):
        neden["Acele ettiren bir ödeme isteği var."] = 35
    for tur, puan in (("spf", 20), ("dkim", 20), ("dmarc", 35)):
        if re.search(rf"\b{tur}\s*=\s*(?:soft)?fail\b", dogrulama, re.I):
            neden[f"{tur.upper()} doğrulaması başarısız görünüyor."] = puan
    if any(_EK.search(x.rstrip(" .")) for x in ekler):
        neden["Ek, çalıştırılabilir dosya veya makro içerebilen riskli bir türde."] = 50
    return Sonuc(tuple(sorted(((n, s) for s, n in neden.items()), reverse=True)))


def mail(msg: EmailMessage) -> Sonuc:
    """Alternatif HTML kısmını da denetle. Ekleri açma, yalnız adlarına bak."""
    metin, html, ekler = [str(msg.get("Subject", ""))], [], []
    for p in msg.walk():
        if isim := p.get_filename():
            ekler.append(isim)
        if p.get_content_disposition() == "attachment" or p.get_content_type() not in ("text/plain", "text/html"):
            continue
        try:
            t = p.get_content()
        except (LookupError, KeyError, UnicodeError):
            t = (p.get_payload(decode=True) or b"").decode("utf-8", "replace")
        (html if p.get_content_type() == "text/html" else metin).append(t)
    return puanla("\n".join(metin), html="\n".join(html), ekler=tuple(ekler),
                  gonderen=str(msg.get("From", "")), yanit=str(msg.get("Reply-To", "")),
                  dogrulama=str(msg.get("Authentication-Results", "")))


@real_effect("")
def _pano() -> str:
    from jarvis.modules.kisisel import pano

    return pano()


def komut(isim: str) -> tuple[str, str]:
    from jarvis.modules import posta

    if isim == "bekci_sonuc":
        s = ("Bağlantıyı açmadım, kesin sonucu bilemem. Sahte bir giriş veya ödeme sayfasına "
             "yönlendirilebilir ya da zararlı bir dosya indirebilirdin. Kurumun uygulamasından kontrol et.")
        return s, s
    if isim == "bekci_pano":
        t = _pano()
        if not t.strip():
            s = "Bilgisayar panosunda okunabilir metin bulamadım."
            return s, s
        return (puanla("", html=t) if re.search(r"<a\s", t, re.I) else puanla(t)).cevap()
    if isim == "bekci_mail":
        return mail(posta.ileti(posta.secili_uid())).cevap()
    raise ValueError("Bilinmeyen Bekçi komutu")
