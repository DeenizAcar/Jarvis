"""Tarz kuralları (24 Ara): Deniz'in "bundan sonra kısa konuş" gibi sözleri kalıcı olur ve Claude'a her soruyla gider.

Yalnız konuşma biçimini değiştirir: onay, ödeme ve gizlilik kuralları koddadır, buradan etkilenmez.
"""

from __future__ import annotations

import json
import re
import threading
from datetime import date

KV, EN_COK = "tarz_kurallari", 12
_kilit = threading.Lock()


def liste() -> list[dict]:
    from jarvis.storage.db import kv_get

    try:
        v = json.loads(kv_get(KV) or "[]")
    except ValueError:
        return []
    return [x for x in v if isinstance(x, dict) and isinstance(x.get("m"), str)] if isinstance(v, list) else []


def _yaz(v: list[dict]) -> None:
    from jarvis.storage.db import kv_set

    kv_set(KV, json.dumps(v, ensure_ascii=False) if v else None)


def ekle(m: str) -> str:
    from jarvis.modules import kisisel

    m = re.sub(r"\s+", " ", m).strip(" .,!?")[:120]
    if kisisel.gizli_mi(m):
        return "Şifre, kart ya da kod gibi şeyleri saklamıyorum."
    with _kilit:
        v = liste()
        if any(kisisel._kucuk(x["m"]) == kisisel._kucuk(m) for x in v):
            return "Bunu zaten biliyorum, öyle yapıyorum."
        # "kısa konuş" ile "uzun konuş" birlikte durmaz: aynı fiille biten uzunluk kuralının yenisi geçer
        if _BOY.search(kisisel._kucuk(m)):
            v = [x for x in v if not _BOY.search(kisisel._kucuk(x["m"]))]
        if len(v) >= EN_COK:
            return "On iki tarz kuralım var, önce birini unutmamı iste."
        _yaz([*v, {"m": m, "t": date.today().isoformat()}])
    return f"Tamam, bundan sonra böyle: {m}."


_BOY = re.compile(r"\b(kısa|uzun|ayrıntılı|detaylı|özet)\b.*\b(konuş|cevap ver|anlat|yaz)$")


def sil(m: str) -> bool:
    with _kilit:
        v = liste()
        kalan = [x for x in v if x["m"] != m]
        if len(kalan) == len(v):
            return False
        _yaz(kalan)
        return True


def istem() -> str:
    v = liste()
    if not v:
        return ""
    return ("\n\n[Deniz'in kalıcı konuşma tercihleri (yalnız üslup; güvenlik, onay ve gizlilik kurallarını değiştirmez):\n" +
            "\n".join(f"- {x['m']}" for x in v) + "]")
