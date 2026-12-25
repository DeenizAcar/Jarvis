"""Yönlendirici ek kalıpları (25 Ara akşamı, Deniz'in denemesinden): takvimden silme, "kapatır mısın" (az önceki şeyi),
Spotify'ın kendi sesi, okunuş öğretme."""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta


def _say(intent: str, text: str, display: str | None = None):
    from jarvis.router import intents

    return intents._say(intent, text, display)


def _onayla(intent: str, soru: str, is_: str, **data):
    from jarvis.modules import ultron
    from jarvis.router import pending

    if ultron.aktif():
        return EVET[is_](data)
    pending.ask(is_, **data)
    return _say(intent, soru)


# ── Takvim ──
_SIL = re.compile(r"^(?:(?:takvimden|takvimimden|takvimdeki|takvimimdeki) (?P<a>.+?)|(?P<b>.+?) (?:takvimden|takvimimden)) (?:sil|kaldır|çıkar)$")


def _takvim_sil(t: str):
    from jarvis.modules import calendar as cal, takvim_sil as ts

    m = _SIL.match(t)
    soz = m.group("a") or m.group("b")
    v = ts.bul(soz)
    if not v:
        return _say("takvim_sil", "Takviminde buna uyan bir etkinlik bulamadım, hiçbir şey silmedim.")
    if any(not e.id for e in v):
        return _say("takvim_sil", "Takvimden silebilmem için telefondaki Jarvis'i güncelleyip bir kez açman gerek.")
    if len(v) > 1 and not ts.cogul(soz):
        return _say("takvim_sil", f"{len(v)} etkinlik uyuyor, hangisi? " + ", ".join(ts.ad(e) for e in v[:4]) + ".")
    if any(e.repeats for e in v):
        return _say("takvim_sil", f"{next(e for e in v if e.repeats).title} tekrarlayan bir etkinlik, yanlışlıkla hepsini silmeyeyim. Onu takvimden sen sil.")
    return _onayla("takvim_sil", "Takvimden sileyim mi: " + ", ".join(ts.ad(e) for e in v) + "?", "takvim_sil", ids=[e.id for e in v])


def _sil_evet(d: dict):
    from jarvis.modules import takvim_sil as ts

    return _say("takvim_sil", ts.sil(d["ids"]))


def _takvim_geri(_: str):
    from jarvis.modules import takvim_sil as ts

    return _say("takvim_sil", ts.geri())


# ── "Kapatır mısın": az önce açılan ──
def _son_is() -> tuple[str, str]:
    """Son 5 dakikada Jarvis'in yaptığı son iş: (niyet, metin)."""
    from sqlmodel import select

    from jarvis.storage.db import Message, session

    with session() as s:
        for m in s.exec(select(Message).where(Message.role == "jarvis").order_by(Message.id.desc()).limit(4)):
            if datetime.now() - _yerel(m.created_at) > timedelta(minutes=5):
                break
            if m.intent in ("uygulama", "muzik", "isik"):
                return m.intent, m.text
    return "", ""


def _yerel(d: datetime) -> datetime:
    from datetime import timezone

    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone().replace(tzinfo=None)


def _kapat(_: str):
    from jarvis.router import intents

    niyet, metin = _son_is()
    m = re.match(r"Açtım: (.+?)\.?$|(.+?) zaten açıktı", metin)
    if niyet == "uygulama" and m:
        return intents._match(f"{intents.normalize(m.group(1) or m.group(2))} kapat")
    if niyet == "muzik":
        return intents._match("müziği durdur")
    if niyet == "isik" and "kapa" not in metin.lower():
        return intents._match("ışığı kapat")
    return None


# ── Spotify'ın kendi sesi ──
_SES = re.compile(r"^(?:müziğin|müzik|şarkının|spotify|spotifyın|spotifydaki|spotifyda) ses(?:i|ini|ine)?(?: seviye(?:si|sini|sine))? "
                  r"(?:(?:yüzde )?(?P<n>\d{1,3})(?:e|a|ye|ya)? ?(?P<is>art[t]?ır|yükselt|aç|azalt|kıs|düşür|yap|olsun|getir|ayarla)?|(?P<yon>art[t]?ır|yükselt|aç|azalt|kıs|düşür))$")


def _ses(t: str):
    from jarvis.modules import pc

    m = _SES.match(t)
    n, is_ = int(m.group("n") or 15), m.group("is") or m.group("yon") or "yap"
    kis = is_ in ("azalt", "kıs", "düşür")
    kesin = m.group("n") and is_ in ("yap", "olsun", "getir", "ayarla")
    y = pc.uygulama_sesi("spotify.exe", yuzde=n) if kesin else pc.uygulama_sesi("spotify.exe", fark=-n if kis else n)
    if y is None:
        return None  # Spotify kapalı/sessiz: eski yol (medya tuşu) denesin
    return _say("muzik", f"Spotify'ın sesi yüzde {y}.")


# ── Okunuş öğretme: "learn kelimesini lörn diye oku" ──
_OKU = re.compile(r"^(?P<a>.{2,40}?) (?:kelimesini|sözünü|yazısını|kısaltmasını) (?P<b>.{1,40}?) (?:diye|şeklinde) (?:oku|söyle|telaffuz et)$")
_OKUMA = re.compile(r"^(?P<a>.{2,40}?) (?:okunuşunu|telaffuzunu) (?:unut|sil)$")


def _oku(t: str):
    from jarvis.router import intents
    from jarvis.storage.db import kv_set
    from jarvis.voice import speech_text as st

    if intents._ctx.get()["model"]:
        return None
    m, sil = _OKU.match(t), False
    if not m:
        m, sil = _OKUMA.match(t), True
    d = st.ogretilen()
    if sil:
        if d.pop(m.group("a"), None) is None:
            return _say("okunus", "Öyle bir okunuş öğretmemiştin.")
    else:
        d[m.group("a")] = m.group("b")
    kv_set(st.KV_OKUNUS, json.dumps(dict(list(d.items())[-200:]), ensure_ascii=False))
    return _say("okunus", "Unuttum." if sil else f"Tamam, artık böyle okuyacağım: {m.group('b')}.")


INTENTS = [
    ("takvim_sil", _SIL, _takvim_sil),
    ("takvim_sil", re.compile(r"^(?:takvimi|takvimden sildiğini|sildiğin etkinliği|sildiğin etkinlikleri) geri (?:al|getir|yükle)$"), _takvim_geri),
    ("uygulama", re.compile(r"^(?:(?:onu|bunu|şunu|geri|hemen|tamam|şimdi) )*kapat$"), _kapat),
    ("muzik_ses", _SES, _ses),
    ("okunus", _OKU, _oku),
    ("okunus", _OKUMA, _oku),
]
EVET: dict = {"takvim_sil": _sil_evet}


def isler(s) -> None:
    pass


def sonra(soru: str, cevap: str) -> None:
    pass
