"""PC'nin hoparlöründen söyleme ve "oturum kilitli mi" (hatırlatmalar, ajan anlatımı, Windows bildirimi).

23 Ara: burada duran "Güzin yazdı" duyurusu (WhatsApp izleme + WhatsApp Web açma) Deniz'in isteğiyle kaldırıldı.
"""

from __future__ import annotations

import ctypes
import logging
import threading

from jarvis.testguard import real_effect

log = logging.getLogger("jarvis.pc_voice")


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
        from jarvis.voice import kulak

        kulak.ses.soyle(text, {"ben": text, "sure": max(6, len(text) / 12)})

    threading.Thread(target=run, daemon=True, name="pc-speak").start()
    return True
