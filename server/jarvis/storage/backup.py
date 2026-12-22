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
    tmp.unlink(missing_ok=True)
    src = sqlite3.connect(DB_PATH)
    try:
        dst = sqlite3.connect(tmp)
        try:
            src.backup(dst)
            dst.execute("PRAGMA journal_mode=DELETE")  # tek dosya: yanında -wal/-shm kalmasın
        except sqlite3.DatabaseError as e:
            log.error("Yedek kopyalanamadı: %s", e)
        finally:
            dst.close()
    finally:
        src.close()
    problem = _check(tmp)
    if problem:
        # Bozuk kopya "bugünün yedeği" olmasın ve eski sağlam yedekler döngüyle silinmesin
        tmp.replace(folder / "bozuk-son.db")
        log.error("Veritabanı bozuk görünüyor, yedek alınmadı: %s", problem)
        from jarvis.notify import outbox

        outbox.push("Jarvis veritabanı bozuk olabilir",
                    f"Son sağlam yedek duruyor ({_newest(folder)}). Bunu Claude Code'a göster.",
                    "sistem")
        return None
    tmp.replace(target)
    old = sorted(folder.glob("jarvis-*.db"))[:-KEEP]
    for p in old:
        p.unlink(missing_ok=True)
    log.info("Veritabanı yedeklendi: %s (%d KB), silinen eski: %d", target.name, target.stat().st_size // 1024, len(old))
    return target


def _check(path: Path) -> str | None:
    """Yedeğin bütünlüğü: sorun varsa açıklaması, yoksa None."""
    try:
        con = sqlite3.connect(path)
        try:
            row = con.execute("PRAGMA quick_check(1)").fetchone()
        finally:
            con.close()
    except sqlite3.DatabaseError as e:
        return str(e)
    return None if row and row[0] == "ok" else str(row and row[0])


def _newest(folder: Path) -> str:
    files = sorted(folder.glob("jarvis-*.db"))
    return files[-1].stem.removeprefix("jarvis-") if files else "yok"
