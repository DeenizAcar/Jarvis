"""Yönlendirici ek kalıpları: sabah önerileri ve kendini geliştirme. intents.py kendiliğinden toplar.

Kendini geliştirme yalnız Deniz'in sözüyle başlar/alınır: cümleyi Claude yazdıysa (`run`) kalıplar None döner.
"""

from __future__ import annotations

import re


def _say(intent: str, text: str, display: str | None = None):
    from jarvis.router import intents

    return intents._say(intent, text, display)


def _ctx() -> dict:
    from jarvis.router import intents

    return intents._ctx.get()


# ── Öneriler ──
def _oner(t: str):
    from jarvis.modules import oneri

    s, d = oneri.metin(oneri.uret())
    return _say("oneri", s or "Şimdilik bir önerim yok, her şey yolunda.", d or None)


_SIRA = {"ilk": 0, "birinci": 0, "ikinci": 1, "üçüncü": 2, "1": 0, "2": 1, "3": 2}
_YAP = re.compile(r"^((?P<s>ilk|birinci|ikinci|üçüncü|[123])(\.|sini|ni|yi|i| öneriyi| önerini)? (yap|uygula)|(?P<h>hepsini|önerilerin(in)? hepsini|önerileri|önerilerini) (yap|uygula)"
                  r"|(?P<b>öneriyi|önerini|dediğini) (yap|uygula))$")


def _yap(t: str):
    from jarvis.modules import oneri

    m = _YAP.match(t)
    s = oneri.yap(None if m.group("h") or m.group("b") else _SIRA[m.group("s")])
    return _say("oneri", s) if s else None


# ── Kendini geliştirme ──
_EKLE = re.compile(r"^(kendine (şu |yeni |bir )*özelli(k|ği) ekle (?P<a>.{6,})|kendine (?P<b>.{4,}?) özelli(k|ği)(ni)? ekle|kendini geliştir (?P<c>.{6,}))$")


def _ekle(t: str):
    from jarvis.modules import gelistir, ultron
    from jarvis.router import pending

    c = _ctx()
    if c["model"]:
        return None
    m = _EKLE.match(t)
    istek = c["text"] or m.group("a") or m.group("b") or m.group("c")
    if ultron.aktif():
        return _say("gelistir", gelistir.basla(istek))
    pending.ask("gelistir", istek=istek)
    return _say("gelistir", "Bunu kendi kodumun ayrı bir kopyasında yazıp denerim, Claude limitinden biraz yer. Başlayayım mı?")


def _guvenli(fn):
    from jarvis.modules.gelistir import Hata

    try:
        return _say("gelistir", fn())
    except Hata as e:
        return _say("gelistir", str(e))


def _al(t: str):
    from jarvis.modules import gelistir

    return None if _ctx()["model"] else _guvenli(gelistir.al)


def _geri(t: str):
    from jarvis.modules import gelistir

    return None if _ctx()["model"] else _guvenli(gelistir.geri)


def _sil(t: str):
    from jarvis.modules import gelistir, ultron
    from jarvis.router import pending

    if _ctx()["model"]:
        return None
    d = gelistir.durum()
    if ultron.aktif() or not d or d["durum"] not in ("hazir", "hata"):
        return _guvenli(gelistir.sil)
    pending.ask("gelistir_sil")
    return _say("gelistir", f"Yazdığım denemeyi (\"{d['istek'][:80]}\") siliyorum, geri gelmez. Sileyim mi?")


def _nasil(t: str):
    from jarvis.modules import gelistir

    return _say("gelistir", gelistir.anlat())


def _evet_ekle(d: dict):
    from jarvis.modules import gelistir

    return _say("gelistir", gelistir.basla(d["istek"]))


def _evet_sil(d: dict):
    from jarvis.modules import gelistir

    return _guvenli(gelistir.sil)


INTENTS: list = [
    ("oneri", re.compile(r"^(bana )?(ne(ler)? öner(iyorsun|irsin)|önerilerin(i söyle| ne(ler)?)?|bugün ne yapmalıyım|bir önerin var mı|önerin var mı)$"), _oner),
    ("oneri", _YAP, _yap),
    ("gelistir", _EKLE, _ekle),
    ("gelistir", re.compile(r"^(yeni|yazdığın) özelliği (al|kabul et|kendine al|onaylıyorum)$"), _al),
    ("gelistir", re.compile(r"^(son|yeni) özelliği geri al$"), _geri),
    ("gelistir", re.compile(r"^(yeni|yazdığın) özelliği (sil|istemiyorum|at)$"), _sil),
    ("gelistir", re.compile(r"^(yeni )?özellik (ne durumda|hazır mı|bitti mi)$"), _nasil),
]
EVET: dict = {"gelistir": _evet_ekle, "gelistir_sil": _evet_sil}


def isler(s) -> None:
    pass


def sonra(soru: str, cevap: str) -> None:
    pass
