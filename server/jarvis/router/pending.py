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

from jarvis.storage.db import kv_get, kv_set

KEY = "pending_question"
TTL = timedelta(seconds=60)


def ask(kind: str, ttl: timedelta = TTL, **data) -> None:
    kv_set(KEY, json.dumps({"kind": kind, "data": data, "expires": (datetime.now() + ttl).isoformat()}))


def peek() -> dict | None:
    """Süresi dolmamış bekleyen soru ({"kind", "data"}) ya da None."""
    raw = kv_get(KEY)
    if not raw:
        return None
    p = json.loads(raw)
    if datetime.fromisoformat(p["expires"]) <= datetime.now():
        kv_set(KEY, None)
        return None
    return p


def take() -> dict | None:
    """Bekleyen soruyu alır ve temizler."""
    p = peek()
    if p:
        kv_set(KEY, None)
    return p


def clear() -> None:
    if kv_get(KEY):
        kv_set(KEY, None)
