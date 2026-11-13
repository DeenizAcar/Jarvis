"""Veritabanının günlük yedeği (yol haritası "bakım", 14 Kas).

SQLite'ın kendi yedekleme API'si kullanılır: sunucu çalışırken de tutarlı kopya alınır.
`data/backups/jarvis-YYYY-MM-DD.db`, en yeni `KEEP` tanesi kalır. Günde bir kez (o günün yedeği yoksa).
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import date
from pathlib import Path

from jarvis.storage.db import DB_PATH

log = logging.getLogger("jarvis.backup")
KEEP = 7


def backup_dir() -> Path:
    return DB_PATH.parent / "backups"


def backup_if_needed(today: date | None = None) -> Path | None:
    """Bugünün yedeği yoksa alır. Dönen: yeni yedeğin yolu (alınmadıysa None)."""
    if not DB_PATH.is_file():
        return None
    today = today or date.today()
    folder = backup_dir()
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"jarvis-{today.isoformat()}.db"
    if target.exists():
        return None
    tmp = target.with_suffix(".tmp")
    src = sqlite3.connect(DB_PATH)
    try:
        dst = sqlite3.connect(tmp)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()
    tmp.replace(target)
    old = sorted(folder.glob("jarvis-*.db"))[:-KEEP]
    for p in old:
        p.unlink(missing_ok=True)
    log.info("Veritabanı yedeklendi: %s (%d KB), silinen eski: %d", target.name, target.stat().st_size // 1024, len(old))
    return target
