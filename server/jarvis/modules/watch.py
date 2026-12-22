"""Önemli kişilerden gelen mesajlar ("Güzin acil", 14 Kas).

Telefon (`push/MessageWatcher.kt`, bildirim erişimi) WhatsApp'ta izlenen birinden mesaj bildirimi görünce
`POST /api/watch/message` yollar. Sadece GÖNDEREN ADI gelir; mesaj içeriği telefondan çıkmaz, kaydedilmez.

- PC'de oturum açıksa (kilitli değil) Jarvis PC hoparlöründen "Güzin yazdı" der; değilse telefon kendisi söyler.
- `open_after_seconds` içinde telefonda bildirim açılmazsa/kaldırılmazsa (`/api/watch/seen`) PC'de
  WhatsApp Web açılır (açık bir WhatsApp penceresi varsa öne getirilir). PC kilitliyse açılmaz.
- Aynı kişi için `cooldown_seconds` boyunca tek duyuru (art arda mesajlar susturulur).
"""

from __future__ import annotations

from jarvis.testguard import real_effect
import ctypes
import io
import logging
import re
import threading
import time
import wave

from jarvis.config import load_config

log = logging.getLogger("jarvis.watch")
WHATSAPP_WEB = "https://web.whatsapp.com"

_lock = threading.Lock()
_last_alert: dict[str, float] = {}
_timers: dict[str, threading.Timer] = {}
_enabled_override: bool | None = None  # sesle açılıp kapatılır ("güzin acil modu" / "güzin acil kapat")


def enabled() -> bool:
    return load_config().watch.enabled if _enabled_override is None else _enabled_override


def set_enabled(on: bool) -> None:
    global _enabled_override
    _enabled_override = on
    if not on:
        with _lock:
            for t in _timers.values():
                t.cancel()
            _timers.clear()


def names() -> list[str]:
    return list(load_config().watch.names)


def _match(sender: str) -> str | None:
    from jarvis.router.intents import tr_lower

    s = tr_lower(sender)  # tam sözcük: "Nurgüzin" ya da "Güzinler Apt." eşleşmesin
    return next((n for n in names() if re.search(rf"(?<!\w){re.escape(tr_lower(n))}(?!\w)", s)), None)


class _WtsInfoEx1(ctypes.Structure):
    _fields_ = [("SessionId", ctypes.c_ulong), ("SessionState", ctypes.c_int), ("SessionFlags", ctypes.c_long)]


def session_unlocked() -> bool:
    """Oturum kilitli değil mi. WTSSessionInfoEx → SessionFlags: 0 = kilitli, 1 = açık (Windows 10+).
    (OpenInputDesktop kilit ekranında da başarılı dönüyor; 14 Kas'ta denendi, güvenilmez.)"""
    from ctypes import wintypes

    wts = ctypes.WinDLL("wtsapi32")
    k32 = ctypes.WinDLL("kernel32")
    sid = wintypes.DWORD()
    if not k32.ProcessIdToSessionId(k32.GetCurrentProcessId(), ctypes.byref(sid)):
        return True
    buf = ctypes.c_void_p()
    n = wintypes.DWORD()
    wts.WTSQuerySessionInformationW.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.c_int,
                                                ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.DWORD)]
    if not wts.WTSQuerySessionInformationW(None, sid.value, 25, ctypes.byref(buf), ctypes.byref(n)):  # WTSSessionInfoEx
        return True
    try:
        # WTSINFOEXW: Level (DWORD) + birleşim; Level 1 yapısı 8 bayt sonra başlar (hizalama)
        info = _WtsInfoEx1.from_address(buf.value + 8)
        return info.SessionFlags != 0
    finally:
        wts.WTSFreeMemory(buf)


@real_effect(True)
def speak_on_pc(text: str) -> bool:
    """Metni PC hoparlöründen söyler (HUD açık olmasa da). Engellemez."""
    def run():
        import winsound

        import numpy as np
        from faster_whisper.audio import decode_audio

        from jarvis.voice import tts

        try:
            speech = tts.synthesize(text)
            pcm = decode_audio(io.BytesIO(speech.audio), sampling_rate=22050)
            buf = io.BytesIO()
            with wave.open(buf, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(22050)
                w.writeframes((np.clip(pcm, -1, 1) * 32767).astype("<i2").tobytes())
            winsound.PlaySound(buf.getvalue(), winsound.SND_MEMORY)
        except Exception:
            log.exception("PC'de seslendirilemedi")

    threading.Thread(target=run, daemon=True, name="watch-speak").start()
    return True


def _open_whatsapp(name: str) -> None:
    from jarvis.modules import pc

    with _lock:
        _timers.pop(name, None)
    if not session_unlocked():
        log.info("%s: WhatsApp Web açılmadı (PC kilitli)", name)
        return
    for hwnd in pc.windows_of(pc.BROWSER_EXES):
        n = pc.user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(n + 1)
        pc.user32.GetWindowTextW(hwnd, buf, n + 1)
        if "whatsapp" in buf.value.lower():
            pc.user32.ShowWindow(hwnd, 9)
            pc.user32.SetForegroundWindow(hwnd)
            log.info("%s: açık WhatsApp penceresi öne getirildi", name)
            return
    pc.open_url(WHATSAPP_WEB)
    log.info("%s: %d sn içinde bakılmadı, WhatsApp Web açıldı", name, load_config().watch.open_after_seconds)


def incoming(sender: str) -> dict:
    """Telefondan gelen bildirim. Dönüş: {"alert": bool, "spoken_on": "pc"|"phone"|None, "name": ...}."""
    name = _match(sender)
    if not name or not enabled():
        return {"alert": False, "spoken_on": None, "name": name}
    cfg = load_config().watch
    now = time.monotonic()
    with _lock:
        if now - _last_alert.get(name, -1e9) < cfg.cooldown_seconds:
            return {"alert": False, "spoken_on": None, "name": name}
        _last_alert[name] = now
        old = _timers.pop(name, None)
        if old:
            old.cancel()
        if cfg.open_after_seconds > 0:
            t = threading.Timer(cfg.open_after_seconds, _open_whatsapp, (name,))
            t.daemon = True
            _timers[name] = t
            t.start()
    text = f"{name} yazdı."
    on_pc = session_unlocked()
    if on_pc:
        speak_on_pc(text)
    log.info("%s yazdı (duyuru: %s)", name, "PC" if on_pc else "telefon")
    return {"alert": True, "spoken_on": "pc" if on_pc else "phone", "name": name, "text": text}


def seen(sender: str) -> bool:
    """Telefonda bildirim açıldı/kaldırıldı: WhatsApp Web'i açma."""
    name = _match(sender)
    if not name:
        return False
    with _lock:
        t = _timers.pop(name, None)
    if t:
        t.cancel()
        log.info("%s: telefonda bakıldı, WhatsApp Web açılmayacak", name)
    return bool(t)
