"""Esc×2 acil durdurma: düşük seviye klavye kancası (sadece ajan çalışırken).

Ajanın kendi gönderdiği (enjekte) tuşlar sayılmaz; 0,8 sn içinde iki fiziksel Esc → durdur.
Bilinen sınır: yönetici olarak çalışan pencere öndeyken Windows kancaya tuş vermeyebilir ("dur" de).
"""

from __future__ import annotations

import ctypes
import threading
import time
from ctypes import wintypes

WH_KEYBOARD_LL, WM_KEYDOWN, WM_QUIT, VK_ESCAPE, LLKHF_INJECTED = 13, 0x0100, 0x0012, 0x1B, 0x10


class _KbdLL(ctypes.Structure):
    _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


_HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)


class EscTwice:
    def __init__(self, on_stop, window: float = 0.8) -> None:
        self.on_stop = on_stop
        self.window = window
        self.last = 0.0
        self.tid = 0
        self.ready = threading.Event()
        self.thread = threading.Thread(target=self._run, name="agent-esc", daemon=True)
        self.thread.start()
        self.ready.wait(2)

    def _run(self) -> None:
        u32 = ctypes.WinDLL("user32", use_last_error=True)
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        u32.SetWindowsHookExW.restype = wintypes.HHOOK
        u32.SetWindowsHookExW.argtypes = [ctypes.c_int, _HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
        u32.CallNextHookEx.restype = ctypes.c_ssize_t
        u32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        self.tid = k32.GetCurrentThreadId()

        def proc(n, wp, lp):
            if n == 0 and wp == WM_KEYDOWN:
                k = ctypes.cast(lp, ctypes.POINTER(_KbdLL)).contents
                if k.vkCode == VK_ESCAPE and not k.flags & LLKHF_INJECTED:
                    now = time.monotonic()
                    if now - self.last <= self.window:
                        self.last = 0.0
                        threading.Thread(target=self.on_stop, daemon=True).start()
                    else:
                        self.last = now
            return u32.CallNextHookEx(None, n, wp, lp)

        self._proc = _HOOKPROC(proc)  # çöp toplayıcı silmesin
        hook = u32.SetWindowsHookExW(WH_KEYBOARD_LL, self._proc, None, 0)
        self.ready.set()
        msg = wintypes.MSG()
        while u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            pass
        if hook:
            u32.UnhookWindowsHookEx(hook)

    def close(self) -> None:
        if self.tid:
            ctypes.windll.user32.PostThreadMessageW(self.tid, WM_QUIT, 0, 0)
