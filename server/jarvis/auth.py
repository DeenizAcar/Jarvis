"""Telefon eşleştirme ve token doğrulama (brief §7: Tailscale + paylaşılan token).

Akış: PC'de `uv run jarvis-pair` 6 haneli, 5 dakikalık, tek kullanımlık bir kod üretir.
Telefon bu kodu /api/pair'e gönderir, karşılığında uzun bir token alır ve Android
Keystore ile şifreleyip saklar. PC token'ın sadece SHA-256 özetini tutar.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
from datetime import timedelta

from fastapi import Header, HTTPException, Request, status

from jarvis.storage.db import Device, PairingCode, now, select, session

CODE_TTL = timedelta(minutes=5)
MAX_ATTEMPTS = 5
_pair_lock = threading.Lock()  # paralel istekler 5 deneme sınırını aşamasın, aynı kod iki kez kullanılamasın
_SEEN_EVERY = timedelta(seconds=60)


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def new_pairing_code() -> str:
    """Yeni kod üretir; önceki kullanılmamış kodları geçersiz kılar."""
    code = f"{secrets.randbelow(10**6):06d}"
    with session() as s:
        for old in s.exec(select(PairingCode).where(PairingCode.used == False)):  # noqa: E712
            old.used = True
            s.add(old)
        s.add(PairingCode(code_hash=_hash(code), expires_at=now() + CODE_TTL))
        s.commit()
    return code


def pair(code: str, device_name: str) -> str | None:
    """Kod doğruysa yeni cihaz kaydeder ve token döndürür; değilse None."""
    with _pair_lock:
        return _pair(code, device_name)


def _pair(code: str, device_name: str) -> str | None:
    code = code.strip()
    with session() as s:
        pc = s.exec(
            select(PairingCode).where(PairingCode.used == False)  # noqa: E712
            .order_by(PairingCode.id.desc())
        ).first()
        if pc is None:
            return None
        if pc.expires_at.replace(tzinfo=now().tzinfo) < now() or pc.attempts >= MAX_ATTEMPTS:
            pc.used = True
            s.add(pc)
            s.commit()
            return None
        if not hmac.compare_digest(pc.code_hash, _hash(code)):
            pc.attempts += 1
            s.add(pc)
            s.commit()
            return None
        pc.used = True
        token = secrets.token_urlsafe(32)
        s.add(pc)
        s.add(Device(name=device_name[:60] or "telefon", token_hash=_hash(token)))
        s.commit()
        return token


# PC'deki HUD sayfası için: her sunucu açılışında yeniden üretilir, sadece 127.0.0.1'den sunulan
# /hud sayfasına gömülür ve sadece 127.0.0.1'den gelen isteklerde geçerlidir. Başka sitelerin
# tarayıcı üzerinden yerel servise komut göndermesini (CSRF) engeller: token'ı okuyamazlar.
LOCAL_TOKEN = secrets.token_urlsafe(32)
LOOPBACK = {"127.0.0.1", "::1"}


def is_loopback(request: Request) -> bool:
    return bool(request.client) and request.client.host in LOOPBACK


def require_device(request: Request, authorization: str | None = Header(default=None)) -> Device:
    """FastAPI bağımlılığı: geçerli 'Authorization: Bearer <token>' ister."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Eşleştirme gerekli")
    token = authorization.removeprefix("Bearer ").strip()
    if is_loopback(request) and hmac.compare_digest(token, LOCAL_TOKEN):
        return Device(id=None, name="PC", token_hash="")
    token_hash = _hash(token)
    with session() as s:
        device = s.exec(select(Device).where(Device.token_hash == token_hash)).first()
        if device is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Geçersiz token")
        seen = device.last_seen
        if seen is None or now() - seen.replace(tzinfo=now().tzinfo) > _SEEN_EVERY:
            device.last_seen = now()  # her istekte değil, dakikada bir yazılır
            s.add(device)
            s.commit()
            s.refresh(device)
        return device
