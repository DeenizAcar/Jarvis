"""SQLite (SQLModel): cihazlar, eşleştirme kodları, mesaj geçmişi, küçük ayarlar."""

from __future__ import annotations

from datetime import datetime, timezone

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


def engine():
    global _engine
    if _engine is None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
        SQLModel.metadata.create_all(_engine)
    return _engine


def session() -> Session:
    return Session(engine())


def kv_get(key: str) -> str | None:
    with session() as s:
        row = s.get(KV, key)
        return row.value if row else None


def kv_set(key: str, value: str | None) -> None:
    with session() as s:
        row = s.get(KV, key)
        if value is None:
            if row:
                s.delete(row)
        elif row:
            row.value = value
            s.add(row)
        else:
            s.add(KV(key=key, value=value))
        s.commit()


__all__ = ["Device", "PairingCode", "Message", "KV", "session", "select", "kv_get", "kv_set", "now"]
