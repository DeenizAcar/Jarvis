"""SQLite (SQLModel): cihazlar, eşleştirme kodları, mesaj geçmişi, küçük ayarlar."""

from __future__ import annotations

import threading
from datetime import datetime, timezone

from sqlalchemy import event
from sqlalchemy.dialects.sqlite import insert
from sqlmodel import Field, Session, SQLModel, create_engine, select

from jarvis.config import DATA_DIR

DB_PATH = DATA_DIR / "jarvis.db"


def now() -> datetime:
    return datetime.now(timezone.utc)


class Device(SQLModel, table=True):
    """Eşleştirilmiş telefon. Token'ın kendisi değil, SHA-256 özeti saklanır."""

    id: int | None = Field(default=None, primary_key=True)
    name: str
    token_hash: str = Field(index=True, unique=True)
    fcm_token: str | None = None
    created_at: datetime = Field(default_factory=now)
    last_seen: datetime | None = None


class PairingCode(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    code_hash: str
    expires_at: datetime
    attempts: int = 0
    used: bool = False


class Message(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    device_id: int | None = Field(default=None, index=True)
    role: str  # "user" | "jarvis"
    text: str  # kullanıcı metni ya da ekranda gösterilen cevap
    speak: str | None = None
    source: str | None = None  # "router" | "claude" | "error"
    intent: str | None = None
    created_at: datetime = Field(default_factory=now, index=True)


class KV(SQLModel, table=True):
    key: str = Field(primary_key=True)
    value: str


_engine = None
_engine_lock = threading.Lock()


def _pragmas(conn, _record) -> None:
    """WAL: yazan okuyanı bekletmez ve her küçük yazma diske iki kez eşitlenmez (mesaj + KV her komutta yazılıyor).
    NORMAL: elektrik kesilirse son birkaç yazma gidebilir, veritabanı bozulmaz."""
    cur = conn.cursor()
    try:
        cur.execute("PRAGMA busy_timeout=5000")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA synchronous=NORMAL")
    finally:
        cur.close()


def engine():
    global _engine
    if _engine is None:
        with _engine_lock:
            if _engine is None:
                DATA_DIR.mkdir(parents=True, exist_ok=True)
                e = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
                event.listen(e, "connect", _pragmas)
                SQLModel.metadata.create_all(e)
                _engine = e
    return _engine


def session() -> Session:
    return Session(engine())


def kv_get(key: str) -> str | None:
    with session() as s:
        row = s.get(KV, key)
        return row.value if row else None


def kv_set(key: str, value: str | None) -> None:
    """Tek komutla yazar: iki iş parçacığı aynı yeni anahtarı aynı anda eklerse de hata olmaz."""
    with session() as s:
        if value is None:
            s.connection().execute(KV.__table__.delete().where(KV.__table__.c.key == key))
        else:
            q = insert(KV.__table__).values(key=key, value=value)
            s.connection().execute(q.on_conflict_do_update(index_elements=["key"], set_={"value": value}))
        s.commit()


def kv_take(key: str) -> str | None:
    """Değeri okur ve siler; aynı anda çağıranlardan yalnız BİRİ alır ("evet" iki kez işlenmesin)."""
    with session() as s:
        row = s.connection().execute(
            KV.__table__.delete().where(KV.__table__.c.key == key).returning(KV.__table__.c.value)).first()
        s.commit()
        return row[0] if row else None


__all__ = ["Device", "PairingCode", "Message", "KV", "session", "select", "kv_get", "kv_set", "kv_take", "now"]
