"""FastAPI uygulaması.

Açık uç noktalar: / ve /health (bilgi sızdırmaz), /api/pair (tek kullanımlık kodla).
Diğer her şey 'Authorization: Bearer <token>' ister. Servis zaten sadece Tailscale
IP'sini dinler (brief §7-8).
"""

from __future__ import annotations

import asyncio
import socket
from datetime import datetime

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from jarvis import __version__
from jarvis.auth import pair, require_device
from jarvis.brain.claude_bridge import ClaudeBridge
from jarvis.config import SERVER_DIR, load_config
from jarvis.router.intents import route
from jarvis.storage.db import Device, Message, kv_get, kv_set, select, session

app = FastAPI(title="Jarvis", version=__version__, docs_url=None, redoc_url=None, openapi_url=None)

_bridge: ClaudeBridge | None = None
_brain_lock = asyncio.Lock()  # aynı anda tek claude -p süreci
BRAIN_SESSION_KEY = "brain_session_id"


def bridge() -> ClaudeBridge:
    global _bridge
    if _bridge is None:
        _bridge = ClaudeBridge(load_config().brain)
    return _bridge


# ── Modeller ─────────────────────────────────────────────────────────────────
class PairIn(BaseModel):
    code: str = Field(min_length=6, max_length=7)
    device_name: str = Field(default="telefon", max_length=60)


class PairOut(BaseModel):
    token: str


class ChatIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class ChatOut(BaseModel):
    id: int
    ok: bool
    speak: str
    display: str
    source: str  # "router" | "claude" | "error"
    intent: str | None = None
    error: str | None = None
    created_at: datetime


class MessageOut(BaseModel):
    id: int
    role: str
    text: str
    source: str | None
    created_at: datetime


class FcmIn(BaseModel):
    fcm_token: str = Field(min_length=10, max_length=4096)


# ── Açık uç noktalar ────────────────────────────────────────────────────────
@app.get("/")
def hello() -> dict:
    return {
        "jarvis": "Merhaba Deniz, buradayım.",
        "status": "ok",
        "pc": socket.gethostname(),
        "server_time": datetime.now().astimezone().isoformat(timespec="seconds"),
        "version": __version__,
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


APK_PATH = SERVER_DIR.parent / "android/app/build/outputs/apk/debug/app-debug.apk"


@app.get("/apk")
def apk() -> FileResponse:
    """Son derlenen uygulamayı telefona indirmek için (sadece Tailscale'den erişilir)."""
    if not APK_PATH.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "APK henüz derlenmedi.")
    return FileResponse(APK_PATH, media_type="application/vnd.android.package-archive",
                        filename="jarvis.apk")


@app.post("/api/pair", response_model=PairOut)
def api_pair(body: PairIn) -> PairOut:
    token = pair(body.code.replace(" ", ""), body.device_name)
    if token is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                            "Kod yanlış veya süresi dolmuş. PC'de 'uv run jarvis-pair' ile yeni kod al.")
    return PairOut(token=token)


# ── Kimlik doğrulamalı uç noktalar ──────────────────────────────────────────
@app.get("/api/status")
def api_status(device: Device = Depends(require_device)) -> dict:
    return {
        "status": "ok",
        "pc": socket.gethostname(),
        "version": __version__,
        "device": device.name,
        "claude_session": kv_get(BRAIN_SESSION_KEY) is not None,
    }


@app.post("/api/chat", response_model=ChatOut)
async def api_chat(body: ChatIn, device: Device = Depends(require_device)) -> ChatOut:
    text = body.text.strip()
    _save(Message(device_id=device.id, role="user", text=text))

    r = route(text)
    if r is not None:
        if r.action == "reset_session":
            kv_set(BRAIN_SESSION_KEY, None)
        msg = _save(Message(device_id=device.id, role="jarvis", text=r.display, speak=r.speak,
                            source="router", intent=r.intent))
        return ChatOut(id=msg.id, ok=True, speak=r.speak, display=r.display, source="router",
                       intent=r.intent, created_at=msg.created_at)

    async with _brain_lock:
        reply = await bridge().ask(text, kv_get(BRAIN_SESSION_KEY))
        if reply.ok and reply.session_id:
            kv_set(BRAIN_SESSION_KEY, reply.session_id)
    source = "claude" if reply.ok else "error"
    msg = _save(Message(device_id=device.id, role="jarvis", text=reply.display, speak=reply.speak,
                        source=source))
    return ChatOut(id=msg.id, ok=reply.ok, speak=reply.speak, display=reply.display, source=source,
                   error=reply.error, created_at=msg.created_at)


@app.get("/api/messages", response_model=list[MessageOut])
def api_messages(limit: int = 50, device: Device = Depends(require_device)) -> list[MessageOut]:
    limit = max(1, min(limit, 200))
    with session() as s:
        rows = s.exec(select(Message).order_by(Message.id.desc()).limit(limit)).all()
    return [MessageOut(id=m.id, role=m.role, text=m.text, source=m.source, created_at=m.created_at)
            for m in reversed(rows)]


@app.post("/api/devices/fcm")
def api_fcm(body: FcmIn, device: Device = Depends(require_device)) -> dict:
    with session() as s:
        row = s.get(Device, device.id)
        row.fcm_token = body.fcm_token
        s.add(row)
        s.commit()
    return {"status": "ok"}


def _save(msg: Message) -> Message:
    with session() as s:
        s.add(msg)
        s.commit()
        s.refresh(msg)
        return msg
