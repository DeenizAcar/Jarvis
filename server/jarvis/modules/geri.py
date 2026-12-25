""""Geri al" (25 Ara): her iş, kendi tersini yönlendiricinin anladığı bir cümle olarak bırakır ("ışığı yüzde 40 yap"). Kaydı işi yapan fonksiyon yazar;
bu yüzden iş nereden gelirse gelsin (kalıp, Claude, ezber, zamanlayıcı) geri alınır. Aynı isteğin işleri birlikte geri alınır.

Geri alınamayan işler de cümlesiz yazılır: yoksa "geri al" ondan önceki, ilgisiz bir işi bozardı."""

from __future__ import annotations

import json
import logging
import re
import threading
import time
import uuid
from contextvars import ContextVar

log = logging.getLogger("jarvis.geri")
KV, SURE, EN_COK = "geri_al", 15 * 60, 20
_istek: ContextVar[str] = ContextVar("istek", default="")
_kapali: ContextVar[bool] = ContextVar("geri_kapali", default=False)
_kilit = threading.Lock()
# Bir şeyi değiştiren ama tersi olmayan işler (niyet adı → Deniz'e ne denir)
OLMAZ = {"ajan": "Ekranda tıklayarak yaptığım işi", "pc_guc": "Bilgisayarı kapatma ya da uyutma işini", "mail": "Gönderilen maili", "site": "Açtığım sayfayı",
         "youtube": "Açtığım sayfayı", "ara": "Açtığım sayfayı", "odev_ac": "Açtığım sayfaları", "oyun": "Oyunu açmayı", "oyna": "Oyunu açmayı", "mod": "Mod değişikliğini"}


def yeni() -> None:
    """Deniz'in yeni isteği başladı."""
    _istek.set(uuid.uuid4().hex[:8])


def _oku() -> list[dict]:
    from jarvis.storage.db import kv_get

    try:
        v = json.loads(kv_get(KV) or "[]")
        return v if isinstance(v, list) else []
    except ValueError:
        return []


def _yaz(v: list[dict]) -> None:
    from jarvis.storage.db import kv_set

    kv_set(KV, json.dumps(v[-EN_COK:], ensure_ascii=False) if v else None)


def kaydet(ad: str, cumle: str | None) -> None:
    """ad: ne yapıldı ("ışık"). cumle: tersi; None = geri alınamaz. Hatası işi bozmaz."""
    if _kapali.get():
        return
    try:
        with _kilit:
            _yaz([*_oku(), {"g": _istek.get() or uuid.uuid4().hex[:8], "ad": ad, "c": cumle, "t": time.time()}])
    except Exception:  # noqa: BLE001
        log.exception("Geri alma kaydı")


def bitti(niyet: str | None) -> None:
    """İstek bitti: bir şey değiştiren ama tersini bırakmayan iş de sıraya girsin."""
    if niyet in OLMAZ and not any(x["g"] == _istek.get() for x in _oku()):
        kaydet(OLMAZ[niyet], None)


def al() -> str:
    from jarvis.router import intents, liste

    with _kilit:
        v = [x for x in _oku() if time.time() - x["t"] < SURE]
        son = [x for x in v if v and x["g"] == v[-1]["g"]]
        _yaz([x for x in v if x not in son])
    if not son:
        return "Son on beş dakikada geri alacağım bir şey yapmadım."
    liste.unut_son()
    izin = _kapali.set(True)
    soz = []
    try:
        for x in reversed(son):
            if not x["c"]:
                soz.append(f"{x['ad']} geri alamıyorum.")
                continue
            if x["c"].startswith("#zaman:"):
                from jarvis.modules import commands

                soz.append("Kurduğum zamanlayıcıyı kaldırdım." if commands.timer_kaldir(x["c"][7:]) else "O zamanlayıcı zaten bitmiş.")
                continue
            r = intents.tek_komut(x["c"])
            olmadi = r and re.search(r"\b(?:yapamadım|ulaşamıyorum|ayarlayamadım|dokunamadım|açamadım|bulamadım)\b", r.speak)  # olmayan işe "geri aldım" deme
            soz.append(f"Geri aldım. {r.speak}" if r and not soz and not olmadi else r.speak if r else f"{x['ad']} geri alınamadı.")
    finally:
        _kapali.reset(izin)
    log.info("Geri alındı: %s", ", ".join(x["ad"] for x in son))
    return " ".join(soz)
