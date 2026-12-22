"""Firebase Cloud Messaging ile telefona bildirim (brief §3, §7).

Kanallar Android uygulamasındakilerle aynı olmalı: okul / takvim / sosyal / sistem.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass

from jarvis.config import load_config
from jarvis.storage.db import Device, select, session

CHANNELS = ("okul", "takvim", "sosyal", "sistem")

log = logging.getLogger("jarvis.fcm")
_app = None
_app_lock = threading.Lock()


class NotifyError(RuntimeError):
    pass


def _firebase():
    global _app
    with _app_lock:  # iki iş parçacığı aynı anda başlatırsa ikincisi "zaten var" hatası alıyordu
        if _app is None:
            import firebase_admin
            from firebase_admin import credentials

            path = load_config().notify.service_account_path()
            if not path.is_file():
                raise NotifyError(f"Firebase hizmet hesabı dosyası yok: {path}")
            _app = firebase_admin.initialize_app(credentials.Certificate(str(path)), name="jarvis",
                                                 options={"httpTimeout": 15})
        return _app


@dataclass
class SendResult:
    sent: int
    failed: int
    removed: int  # geçersiz olduğu için silinen FCM token'ları


def send(title: str, body: str, channel: str = "sistem", data: dict[str, str] | None = None) -> SendResult:
    """FCM token'ı olan tüm cihazlara bildirim gönderir."""
    from firebase_admin import messaging

    if channel not in CHANNELS:
        raise NotifyError(f"Bilinmeyen kanal: {channel}. Geçerli: {', '.join(CHANNELS)}")
    app = _firebase()
    with session() as s:
        devices = [d for d in s.exec(select(Device)) if d.fcm_token]
    if not devices:
        raise NotifyError("Bildirim alacak cihaz yok. Telefon uygulamasını eşleştirip aç.")

    payload = {"channel": channel, **(data or {})}
    messages = [
        messaging.Message(
            token=d.fcm_token,
            notification=messaging.Notification(title=title, body=body),
            data=payload,
            android=messaging.AndroidConfig(
                priority="high",
                notification=messaging.AndroidNotification(channel_id=channel),
            ),
        )
        for d in devices
    ]
    return _deliver(devices, messages, app)


def send_data(data: dict[str, str]) -> SendResult:
    """Görünmez (data-only) mesaj: telefonda bildirim çıkmaz, uygulama arka planda iş yapar
    (ör. {"action": "calendar_sync"})."""
    from firebase_admin import messaging

    app = _firebase()
    with session() as s:
        devices = [d for d in s.exec(select(Device)) if d.fcm_token]
    if not devices:
        raise NotifyError("Bildirim alacak cihaz yok.")
    messages = [messaging.Message(token=d.fcm_token, data=data,
                                  android=messaging.AndroidConfig(priority="high", ttl=3600))
                for d in devices]
    return _deliver(devices, messages, app)


def _deliver(devices, messages, app) -> SendResult:
    from firebase_admin import messaging

    resp = messaging.send_each(messages, app=app)
    removed = 0
    with session() as s:
        for device, r in zip(devices, resp.responses):
            if not r.success and isinstance(r.exception, messaging.UnregisteredError):
                row = s.get(Device, device.id)
                if row and row.fcm_token == device.fcm_token:  # bu sırada yenilendiyse yenisini silme
                    row.fcm_token = None
                    s.add(row)
                    removed += 1
                    log.warning("Telefonun bildirim kaydı geçersiz olmuş (%s), silindi. Telefon Jarvis'i açınca "
                                "yeniden kaydolur; o zamana kadar bildirimler sırada bekler.", device.name)
            elif not r.success:
                log.warning("Bildirim %s cihazına gitmedi: %s", device.name, type(r.exception).__name__)
        s.commit()
    return SendResult(resp.success_count, resp.failure_count, removed)
