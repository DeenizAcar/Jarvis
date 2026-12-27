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
_ters: ContextVar[list | None] = ContextVar("geri_ters", default=None)  # geri alırken: yeniden yapmanın cümleleri
YINE = "geri_yinele"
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
        if (t := _ters.get()) is not None and cumle and not cumle.startswith("#"):
            t.append(cumle)
        return
    try:
        with _kilit:
            _yaz([*_oku(), {"g": _istek.get() or uuid.uuid4().hex[:8], "ad": ad, "c": cumle, "t": time.time()}])
    except Exception:  # noqa: BLE001
        log.exception("Geri alma kaydı")


def bitti(niyet: str | None, soz: str = "") -> None:
    """İstek bitti: bir şey değiştiren ama tersini bırakmayan iş de sıraya girsin."""
    if soz.startswith(("Durdum", "Görevi durdurdum", "Tamam, göreve")):  # durdurmak yeni bir iş değil: "geri aç" önceki sekmeyi bulsun
        return
    if niyet in OLMAZ and not any(x["g"] == _istek.get() for x in _oku()):
        kaydet(OLMAZ[niyet], None)


def al(fiil: str = "") -> str:
    """fiil "aç": en son KAPATILAN şey ("geri aç"), arada başka iş olsa da; yoksa son iş."""
    from jarvis.router import intents, liste

    with _kilit:
        v = [x for x in _oku() if time.time() - x["t"] < SURE]
        hedef = next((x for x in reversed(v) if x["c"] and x["c"].endswith(f" {fiil}")), None) if fiil else None
        son = [x for x in v if x["g"] == (hedef or v[-1])["g"]]
        _yaz([x for x in v if x not in son])
    if not son:
        return "Son on beş dakikada geri alacağım bir şey yapmadım."
    liste.unut_son()
    izin, ters = _kapali.set(True), []
    izin2 = _ters.set(ters)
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
            olmadi = r and re.search(r"\b(?:yapamadım|ulaşamıyorum|ayarlayamadım|dokunamadım|açamadım|kapatamadım|bulamadım)\b", r.speak)  # olmayan işe "geri aldım" deme
            soz.append(f"Geri aldım. {r.speak}" if r and not soz and not olmadi else r.speak if r else f"{x['ad']} geri alınamadı.")
    finally:
        _kapali.reset(izin)
        _ters.reset(izin2)
    from jarvis.storage.db import kv_set

    kv_set(YINE, json.dumps({"c": ters, "t": time.time()}, ensure_ascii=False) if ters else None)
    log.info("Geri alındı: %s", ", ".join(x["ad"] for x in son))
    return " ".join(soz)


def yinele(fiil: str) -> list[str]:
    """"Geri aç" → "tekrar kapat": son geri alınan işin kendisi. Arada başka iş yapıldıysa ya da fiil tutmuyorsa boş."""
    from jarvis.storage.db import kv_get, kv_set

    try:
        v = json.loads(kv_get(YINE) or "{}")
    except ValueError:
        return []
    c = v.get("c") or []
    yeni_is = any(x["t"] > v.get("t", 0) for x in _oku())
    if not c or time.time() - v["t"] > SURE or yeni_is or fiil != "yap" and not all(x.endswith(fiil) for x in c):
        return []
    kv_set(YINE, None)
    return list(reversed(c))
