"""Takvimden etkinlik silme: Deniz'in sözü → telefondan gelen listede eşleşme → telefon siler (APK 0.8.3+).

25 Ara: bilgisayar ajanı Google Takvim sayfasında yanlış etkinliği (final sınavı) sildi. Burada başlık birebir eşlenir, tahmin yok:
sınav etkinliği ancak adı söylenirse silinir, belirsizse sorulur. Silineni telefon saklar, "takvimi geri al" yeniden ekler."""

from __future__ import annotations

import logging
import re
import time
from datetime import date, datetime, timedelta

from jarvis.config import load_config
from jarvis.modules import calendar as cal
from jarvis.testguard import real_effect

log = logging.getLogger("jarvis.calendar")
BEKLE = 14.0
_DOLGU = {"o", "şu", "bu", "bir", "tüm", "bütün", "hepsi", "hepsini", "olan", "olanı", "olanları", "ve", "ile", "ilgili", "adlı", "isimli", "diye",
          "geçen", "tane", "tanesini", "takvimden", "takvimimden", "takvimdeki", "takvimimdeki", "tarihli", "saat", "artık", "lütfen",
          "her", "ne", "varsa", "olanların", "daha", "da", "de", "bir", "iki", "üç", "dört", "beş", "2", "3", "4", "5"}
_GENEL = re.compile(r"^(?:etkinli[kğ]|randevu|kayıt|kaydı|şey|takvim|gün|hatırlat)")
_EK = re.compile(r"(?:lerimin|larımın|lerimi|larımı|lerini|larını|lerin|ların|leri|ları|ler|lar|ini|ını|unu|ünü|sini|sını|imi|ımı|nin|nın|yi|yı|yu|yü|in|ın|i|ı|u|ü)$")
_SINAV = re.compile(r"\b(?:final|vize|sınav|quiz|büt)", re.I)
_COGUL = re.compile(r"\b(?:tüm|bütün|hepsi|hepsini|her şeyi|iki|üç|2|3|\w{2,}l[ae]r(?:[ıi]\w{0,3})?)\b")
_ESAD = {"ingilizce": ["ing 101", "ing 102", "ing "]}


def _tr(s: str) -> str:
    from jarvis.router.intents import tr_lower

    return tr_lower(s)


def _gunler(t: str, bugun: date) -> tuple[set[date], str]:
    """Cümledeki tarihler ve tarihsiz kalan metin."""
    g: set[date] = set()
    ay = "|".join(_tr(a) for a in cal.AY)

    def tarih(m: re.Match) -> str:
        a = [_tr(x) for x in cal.AY].index(m.group(2)) + 1
        try:
            d = date(bugun.year, a, int(m.group(1)))
            g.add(d if d >= bugun - timedelta(days=60) else d.replace(year=d.year + 1))
        except ValueError:
            pass
        return " "
    t = re.sub(rf"\b(\d{{1,2}}) ({ay})(?:ta|te|da|de|taki|teki|daki|deki)?\b", tarih, t)
    tarihli = bool(g)
    for k, n in (("bugün", 0), ("yarın", 1)):
        t, var = re.subn(rf"\b{k}(?:kü|ki)?\b", " ", t)
        if var:
            g.add(bugun + timedelta(days=n))
    for i, ad in enumerate(cal.GUN):
        t, var = re.subn(rf"\b{_tr(ad)}(?: gün\w*)?\b", " ", t)
        if var and not tarihli:  # "27 aralık pazar günü": gün adı tarihi yalnız süsler
            g.add(bugun + timedelta(days=(i - bugun.weekday()) % 7))
    return g, t


def bul(soz: str, simdi: datetime | None = None) -> list[cal.Event]:
    simdi = simdi or datetime.now()
    snap = cal.snapshot()
    if not snap:
        return []
    gunler, kalan = _gunler(_tr(soz), simdi.date())
    kelime = [w for w in re.findall(r"\w+", kalan) if w not in _DOLGU and not _GENEL.match(w)]
    kok = [w if len(k := _EK.sub("", w)) < 3 else k for w in kelime]
    if not kok and not gunler:
        return []
    if gunler and len(kok) > 1:  # tarih ve ders belliyse "test", "teslim" gibi sözler seçimi daraltmaz
        cift = [(w, k) for w, k in zip(kelime, kok) if not re.match(r"(?:test|ödev|teslim|görev)", w)] or list(zip(kelime, kok))
        kelime, kok = [c[0] for c in cift], [c[1] for c in cift]
    takma = {_tr(v): _tr(k) for k, v in load_config().school.course_names.items()}
    sinav = bool(_SINAV.search(_tr(soz)))

    def uyar(e: cal.Event) -> bool:
        b = _tr(e.title)
        if gunler and not any(e.on(g) if e.all_day else e.start.date() == g for g in gunler) or e.end < simdi - timedelta(days=1):
            return False
        for w, k in zip(kelime, kok):
            ad = [k, *_ESAD.get(w, []), *_ESAD.get(k, []), *(kod for t, kod in takma.items() if t.startswith(k))]
            if not any(re.search(rf"(?<!\w){re.escape(a)}", b) for a in ad):
                return False
        return sinav or not _SINAV.search(b)
    return [e for e in cal._events(snap) if uyar(e)]


def tazele(sure: float = 9.0) -> bool:
    """Telefondan güncel takvimi ister ve bekler (25 Ara: az önce eklenen "Deneme" listede yoktu, "bulamadım" denmişti)."""
    once = (cal.snapshot() or {}).get("synced_at", "")
    try:
        _yolla({"action": "calendar_sync"})
    except Exception as e:  # noqa: BLE001
        log.warning("Takvim istenemedi: %s", e)
        return False
    return _bekle(once, lambda y: True, sure)


def bul_taze(soz: str) -> tuple[list[cal.Event], bool]:
    """(eşleşenler, liste güncel mi). Bulunamadıysa, kimlik yoksa ya da "o gün ne varsa" denmişse önce telefona sorar."""
    snap, v = cal.snapshot(), bul(soz)
    yas = (datetime.now() - datetime.fromisoformat(snap["synced_at"])).total_seconds() if snap else 1e9
    if yas < 20 or v and all(e.id for e in v) and not (cogul(soz) and yas > 300):
        return v, True
    taze = tazele()
    return bul(soz), taze


def cogul(soz: str) -> bool:
    return bool(_COGUL.search(_tr(soz))) or len(_gunler(_tr(soz), date.today())[0]) > 1


def bos_gunler(soz: str, v: list[cal.Event]) -> str:
    """Birden çok gün söylendiyse boş çıkanları söyler (25 Ara: "27 Ocak ve 3 Ocak" → yalnız 3 Ocak silindi, öbürü sessizce geçildi)."""
    g = sorted(_gunler(_tr(soz), date.today())[0])
    bos = [x for x in g if not any(e.on(x) if e.all_day else e.start.date() == x for e in v)]
    return " ".join(f"{x.day} {cal.AY[x.month - 1]} için silinecek bir şey bulamadım." for x in bos) if len(g) > 1 else ""


def ad(e: cal.Event) -> str:
    return f"{e.title} ({e.start.day} {cal.AY[e.start.month - 1]})"


@real_effect(None)
def _yolla(veri: dict[str, str]) -> None:
    from jarvis.notify.fcm import send_data

    send_data(veri)


def _bekle(once: str, tamam, sure: float = BEKLE) -> bool:
    """Telefon işi yapınca takvimi yeniden yollar; yeni listeye bakılır."""
    son = time.monotonic() + sure
    while time.monotonic() < son:
        s = cal.snapshot()
        if s and s["synced_at"] != once and tamam(cal._events(s)):
            return True
        time.sleep(0.15)
    return False


def sil(ids: list[int]) -> str:
    snap = cal.snapshot() or {"events": [], "synced_at": ""}
    v = [e for e in cal._events(snap) if e.id in ids]
    if not v:
        return "O etkinlik takvimde yok artık."
    try:
        _yolla({"action": "calendar_delete", "ids": ",".join(str(e.id) for e in v)})
    except Exception as e:  # noqa: BLE001
        log.warning("Takvim silme isteği gitmedi: %s", e)
        return "Telefona ulaşamadım, silemedim."
    adlar = " ve ".join(ad(e) for e in v[:3]) + (f" ve {len(v) - 3} tane daha" if len(v) > 3 else "")
    from jarvis.modules import geri as geri_al

    geri_al.kaydet("takvim", "takvimi geri al")
    if _bekle(snap["synced_at"], lambda y: not {e.id for e in y} & set(ids)):
        return f"Takvimden sildim: {adlar}. Yanlışsa \"takvimi geri al\" de."
    kalan = {e.id for e in cal._events(cal.snapshot() or snap)} & set(ids)
    if kalan and (cal.snapshot() or {}).get("synced_at") != snap["synced_at"]:
        return "Telefon silemedi. Telefonda Jarvis'in takvim iznini kontrol et."
    return f"Silme isteğini telefona yolladım ama cevap gelmedi, telefon açılınca silinecek: {adlar}."


def geri() -> str:
    once = (cal.snapshot() or {}).get("synced_at", "")
    try:
        _yolla({"action": "calendar_undo"})
    except Exception as e:  # noqa: BLE001
        log.warning("Takvim geri alma isteği gitmedi: %s", e)
        return "Telefona ulaşamadım, geri alamadım."
    return "Takvimi geri aldım." if _bekle(once, lambda y: True) else "İsteği telefona yolladım ama cevap gelmedi."
