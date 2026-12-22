"""Giden kutusu: telefona ulaşmayan bildirim kaybolmaz.

22 Ara: telefonun FCM kaydı 17-18 Ara'da düşmüştü; okul kontrolü yeni görüntüyü kaydedip sonra bildirim
gönderdiği için 25 bildirim (yeni test/not) sessizce kayboldu. Artık gidemeyen bildirim KV'de bekler,
telefon yeniden kaydolunca (ya da 5 dakikada bir denemede) gider. PC başındayken Windows bildirimi de çıkar.
"""

from __future__ import annotations

import json
import logging
import threading
from datetime import datetime, timedelta

from jarvis.storage.db import Device, kv_get, kv_set, select, session

log = logging.getLogger("jarvis.outbox")
KEY = "notify_outbox"
MAX_ITEMS = 100
DEFAULT_TTL_HOURS = 24 * 7
MAX_SINGLE = 3  # bundan çok biriktiyse tek özet bildirim (telefon art arda 25 kez ötmesin)
_lock = threading.Lock()  # KV oku-değiştir-yaz
_flush_lock = threading.Lock()  # aynı anda iki boşaltma aynı bildirimi iki kez yollamasın


def _load() -> list[dict]:
    try:
        items = json.loads(kv_get(KEY) or "[]")
    except ValueError:
        return []
    return items if isinstance(items, list) else []


def _store(items: list[dict]) -> None:
    kv_set(KEY, json.dumps(items[-MAX_ITEMS:], ensure_ascii=False) if items else None)


def pending(now: datetime | None = None) -> list[dict]:
    stamp = (now or datetime.now()).isoformat()
    return [i for i in _load() if i.get("until", "") > stamp]


def phone_registered() -> bool:
    """Bildirim alabilecek (FCM kaydı olan) telefon var mı."""
    with session() as s:
        return any(d.fcm_token for d in s.exec(select(Device)))


def _try_send(title: str, body: str, channel: str, data: dict | None) -> bool:
    try:
        from jarvis.notify.fcm import send

        r = send(title, body, channel, data)
        return r is None or getattr(r, "sent", 1) > 0
    except Exception as e:  # noqa: BLE001 - bildirim gitmese de asıl iş sürsün
        log.warning("Bildirim gönderilemedi (sırada bekleyecek): %s", e)
        return False


def push(title: str, body: str, channel: str = "sistem", data: dict | None = None,
         ttl_hours: float = DEFAULT_TTL_HOURS, replace: bool = False) -> bool:
    """Gönderir; gidemezse sıraya koyar. True = telefona gitti. replace: aynı başlıklı eski bekleyenin yerine geçer
    (iki güncelleme bildirimi birikmesin)."""
    if _try_send(title, body, channel, data):
        return True
    now = datetime.now()
    item = {"at": now.isoformat(timespec="seconds"), "until": (now + timedelta(hours=ttl_hours)).isoformat(),
            "title": title, "body": body, "channel": channel, "data": data or {}}
    with _lock:
        items = [i for i in pending(now) if i["title"] != title or (not replace and i["body"] != body)]
        _store([*items, item])
    return False


def push_many(events: list[tuple[str, str]], channel: str, data: dict | None = None,
              ttl_hours: float = DEFAULT_TTL_HOURS) -> int:
    """Birden çok bildirim. Gidemeyenler için PC'de TEK Windows bildirimi çıkar. Dönen: gidemeyen sayısı."""
    failed = [(t, b) for t, b in events if not push(t, b, channel, data, ttl_hours)]
    if failed:
        from jarvis.notify import toast

        head = failed[0][0] if len(failed) == 1 else f"{len(failed)} yeni bildirim"
        toast.show(f"Jarvis: {head}", "\n".join(b if len(failed) == 1 else f"{t}: {b}" for t, b in failed[:3]))
    return len(failed)


def drop(title: str) -> None:
    """Bu başlıklı bekleyenleri siler (ör. sorun, haber telefona ulaşmadan düzeldi)."""
    with _lock:
        items = _load()
        keep = [i for i in items if i.get("title") != title]
        if len(keep) != len(items):
            _store(keep)


def _digest(items: list[dict]) -> tuple[str, str, str]:
    lines = [f"• {i['title']}: {i['body']}" for i in items[-8:]]
    if len(items) > 8:
        lines.append(f"… ve {len(items) - 8} tane daha")
    channels = [i.get("channel", "sistem") for i in items]
    return f"Sana ulaşamadığım {len(items)} bildirim", "\n".join(lines), max(set(channels), key=channels.count)


def flush() -> int:
    """Bekleyenleri yollar. Dönen: telefona giden bildirim sayısı. Gidemeyen sırada kalır."""
    if not _flush_lock.acquire(blocking=False):
        return 0
    try:
        with _lock:
            items = pending()
            if len(items) != len(_load()):
                _store(items)  # süresi geçenler
        if not items or not phone_registered():
            return 0
        if len(items) > MAX_SINGLE:
            title, body, channel = _digest(items)
            done = items if _try_send(title, body, channel, None) else []
        else:
            done = [i for i in items if _try_send(i["title"], i["body"], i.get("channel", "sistem"), i.get("data"))]
        if done:
            keys = {(i["at"], i["title"], i["body"]) for i in done}
            with _lock:  # bu sırada yeni eklenen olabilir: yalnız gidenleri çıkar
                _store([i for i in _load() if (i["at"], i["title"], i["body"]) not in keys])
            log.info("Bekleyen %d bildirim telefona gitti.", len(done))
        return len(done)
    finally:
        _flush_lock.release()
