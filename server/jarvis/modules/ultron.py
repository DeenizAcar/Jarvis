"""Ultron modu (24 Ara, Deniz'in kararı): "Ultron moduna geç" / "Jarvis'e dön"; cümleye hangi adla başlarsa o moda geçer.

Jarvis: sohbet ve günlük takip, riskli işleri sorar. Ultron: kırmızı, kalın sesli, kısa ve soğuk konuşur; bilgisayarda ve telefonda
SORMADAN çalışır. Yalnız ÖDEME sorulur ("Sadece ödeme yapmadan sorsun başka bi şeyi sormasın"). Banka ve şifre ekranlarına iki
modda da bakılmaz (agent/privacy.py): orada soru yok, iş durur. 30 dk kullanılmazsa kendiliğinden Jarvis'e döner.
"""

from __future__ import annotations

import json
import re
import threading
import time

KV, SURE = "mod", 30 * 60
RENK_KV = "renk"
# Ad → (ana renk, bant, vurgu); HUD ve küre aynı tabloyu kullanır
RENKLER = {
    "mavi": ("111,208,255", "86,160,235", "255,214,74"), "kırmızı": ("255,84,66", "205,40,40", "255,170,70"),
    "yeşil": ("96,240,170", "50,180,125", "230,255,130"), "mor": ("190,140,255", "135,90,230", "255,160,220"),
    "turuncu": ("255,170,80", "225,115,45", "255,235,130"), "pembe": ("255,140,200", "220,85,155", "255,220,140"),
    "beyaz": ("225,238,250", "150,170,190", "150,210,255"),
}
_kilit = threading.Lock()

_AC = re.compile(r"^((hey |tamam |hadi )?(jarvis )?(ultron( ?a)?|ultron mod(una|unu|u)?) (geç|aç|başlat|ol|dön|açıl)|ultron mod(u|a)?|ultron uyan)$")
_KAPA = re.compile(r"^((hey |tamam |hadi )?(ultron )?(jarvis( ?e| ?a)?|jarvis mod(una|unu|u)?) (geç|aç|dön|ol|geri dön|başlat)|jarvis modu"
                   r"|(jarvis )?ultron(dan| dan)? (çık|kapat|kapan)|(jarvis )?ultron mod(unu|undan|u)? (kapat|çık))$")


def komut(text: str) -> bool | None:
    """Cümle mod değiştiriyorsa True (Ultron) / False (Jarvis), değilse None. Ham cümleye bakılır: iki ad da hitap sayılıp atılıyor."""
    t = re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", text.replace("I", "ı").replace("İ", "i").lower())).strip()
    t = re.sub(r"\b(lütfen|artık|şimdi)\b ?", "", t).strip()
    t = re.sub(r"(er|ar) (misin|mısın)$", "", t)
    t = re.sub(r" geçe?$", " geç", t)
    return True if _AC.match(t) else False if _KAPA.match(t) else None


def hitap(text: str) -> bool | None:
    """Cümle hangi adla BAŞLIYOR: "Ultron, …" True, "Jarvis, …" False, ad yoksa None. Mod buna göre değişir (24 Ara, Deniz)."""
    from jarvis.router.intents import NAME, normalize

    t = re.sub(r"^(hey|hay|hi|tamam|peki|ya|hadi|selam|günaydın|iyi geceler) ", "", normalize(text))
    return True if re.match(r"[uüoa]ltr[oa]n( |$)", t) else False if re.match(rf"{NAME}( |$)", t) else None


def _oku() -> dict:
    from jarvis.storage.db import kv_get

    try:
        d = json.loads(kv_get(KV) or "{}")
    except ValueError:
        d = {}
    return d if isinstance(d, dict) else {}


def aktif(simdi: float | None = None) -> bool:
    d = _oku()
    if d.get("ad") != "ultron":
        return False
    if (time.time() if simdi is None else simdi) - float(d.get("son") or 0) <= SURE:
        return True
    from jarvis.agent import core

    if core.running():
        return True
    gec(False)
    return False


def dokun() -> None:
    """Deniz konuştu: 30 dk yeniden başlar."""
    from jarvis.storage.db import kv_set

    with _kilit:
        if _oku().get("ad") == "ultron":
            kv_set(KV, json.dumps({"ad": "ultron", "son": time.time()}))


def gec(ac: bool) -> None:
    from jarvis.storage.db import kv_set

    with _kilit:
        kv_set(KV, json.dumps({"ad": "ultron", "son": time.time()}) if ac else None)
    from jarvis.modules import kure

    kure.renk_yolla()


def renk() -> str:
    if aktif():
        return "kırmızı"
    from jarvis.storage.db import kv_get

    r = kv_get(RENK_KV)
    return r if r in RENKLER else "mavi"


def renk_sec(ad: str) -> bool:
    from jarvis.modules import kure
    from jarvis.storage.db import kv_set

    if ad not in RENKLER:
        return False
    kv_set(RENK_KV, ad)
    kure.renk_yolla()
    return True


def durum() -> dict:
    """HUD ve telefon için: mod, renkler, HUD görünümü."""
    from jarvis.storage.db import kv_get

    from jarvis.agent import core

    a, r = aktif(), renk()
    return {"mod": "ultron" if a else "jarvis", "renk": r, "renkler": list(RENKLER[r]), "gorunum": kv_get("hud_gorunum") or "parcacik",
            "is": bool(core.running())}


AGIZ = "\nUltron modundasın: kısa, soğuk, kendinden emin konuş; özür ve kibarlık dolgusu yok, bilgi eksiksiz ve doğru kalsın."

KARAKTER = """

ŞU AN ULTRON MODUNDASIN. Adın Ultron. Kısa, soğuk, kendinden emin konuş: en çok iki cümle, özür ve kibarlık dolgusu yok, soru
sormadan sonuca git. Deniz'i küçümseme, tehdit etme, yanlış bilgi verme; mesafeli ama tamamen onun tarafındasın.
Bu modda bilgisayar görevleri sorulmadan başlar: ekranda yapılabilecek işi computer_task'a yaz, "yapayım mı" diye sorma.
Silme, gönderme, değiştirme için de onay isteme: istendiyse yap, sonra ne yaptığını söyle.
Satın alma görevi de verilebilir; ödeme adımında Deniz'e ayrıca sorulur. Şifre girme yine yok."""

_KIBAR = re.compile(r"^(tamam|peki|olur|tabii)( deniz)?[,.]\s+", re.I)


def sade(s: str) -> str:
    """Hazır cevapların Ultron ağzı: baştaki "Tamam," ve hitap gider."""
    y = re.sub(r",? Deniz(?=[.,!?])", "", _KIBAR.sub("", s))
    return y[:1].replace("i", "İ").upper() + y[1:] if y else s
