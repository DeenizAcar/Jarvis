"""Jarvis'in cevap beklediği TEK soru ("Bilgisayarı kapatayım mı?", "Bunu ekranda yapayım mı?").

16 Ara test raporu (hata 1): "bilgisayarı kapat" → "saat kaç" → "hava nasıl" → "evet" PC'yi kapatıyordu; sürekli
dinlemede Claude'un sorusuna verilen "evet" de yetiyordu. Kural:
- Aynı anda tek bekleyen soru; yenisi eskisinin yerini alır.
- Süreli (varsayılan 60 sn).
- Cevap ("evet"/"hayır"/"iptal") DIŞINDA herhangi bir cümle gelince düşer (`intents.route` temizler).
Bilgisayar ajanının görev içi onayı (`agent.core`) ayrı: o, çalışan görevin kendi adımıdır.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta

from jarvis.storage.db import kv_get, kv_set, kv_take

KEY = "pending_question"
TTL = timedelta(seconds=60)


def ask(kind: str, ttl: timedelta = TTL, **data) -> None:
    kv_set(KEY, json.dumps({"kind": kind, "data": data, "expires": (datetime.now() + ttl).isoformat()}))


def _valid(raw: str | None) -> dict | None:
    try:
        p = json.loads(raw) if raw else None
        return p if p and datetime.fromisoformat(p["expires"]) > datetime.now() else None
    except (ValueError, KeyError, TypeError):
        return None


def peek() -> dict | None:
    """Süresi dolmamış bekleyen soru ({"kind", "data"}) ya da None."""
    return _valid(kv_get(KEY))


def take() -> dict | None:
    """Bekleyen soruyu alır ve temizler. Aynı anda gelen iki "evet"ten yalnız biri alır (23 Ara: güç eylemi
    200 denemenin 198'inde iki kez çalışıyordu)."""
    return _valid(kv_take(KEY))


def clear() -> None:
    if kv_get(KEY):
        kv_set(KEY, None)
