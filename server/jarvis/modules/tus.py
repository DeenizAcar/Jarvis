"""Tab basılı tut → konuş (24 Ara). Kısa basış normal Tab'dır: 0,28 sn'den önce bırakılırsa ya da araya başka tuş girerse Tab
uygulamaya aynen gönderilir. Alt/Ctrl/Shift/Win ile basılan Tab'a ve tam ekran programlara hiç karışmaz.
"""

from __future__ import annotations

import ctypes
import threading
from ctypes import wintypes

from jarvis.agent.stopkeys import _HOOKPROC, _KbdLL

TAB, ESC, BEKLE = 0x09, 0x1B, 0.28


class TabBas:
    """`dis(1)` konuşma başladı, `dis(0)` bitti, `dis(-1)` vazgeçildi (Esc). `engel()` doğruysa Tab'a dokunulmaz."""

    def __init__(self, dis, engel=lambda: False, gonder=None, basili=None):
        self.dis, self.engel = dis, engel
        self.gonder = gonder or _gonder
        self.basili = basili or (lambda vk: ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)
        self.durum = ""  # "" | "bekle" | "konus" | "bitti" (bırakılması bekleniyor)
        self.saat: threading.Timer | None = None
        self.kilit = threading.RLock()

    def _uzun(self) -> None:
        with self.kilit:
            if self.durum != "bekle":
                return
            self.durum = "konus"
        self.dis(1)

    def tus(self, vk: int, bas: bool, alt: bool) -> bool:
        """True: tuş yutulur."""
        with self.kilit:
            if vk == TAB:
                if bas:
                    if self.durum:
                        return True  # otomatik tekrar
                    if alt or any(self.basili(k) for k in (0x10, 0x11, 0x12, 0x5B, 0x5C)) or self.engel():
                        return False
                    self.durum = "bekle"
                    self.saat = threading.Timer(BEKLE, self._uzun)
                    self.saat.daemon = True
                    self.saat.start()
                    return True
                d, self.durum = self.durum, ""
                if d == "bekle":
                    self.saat.cancel()  # type: ignore[union-attr]
                    self.gonder([(TAB, True), (TAB, False)])
                elif d == "konus":
                    self.dis(0)
                return bool(d)
            if bas and self.durum == "konus" and vk == ESC:
                self.durum = "bitti"
                self.dis(-1)
                return True
            if bas and self.durum == "bekle":  # hızlı yazıyor: sıra bozulmasın
                self.saat.cancel()  # type: ignore[union-attr]
                self.durum = "bitti"
                self.gonder([(TAB, True), (TAB, False), (vk, True)])
                return True
        return False

    def calis(self) -> None:
        """Kanca + ileti döngüsü (kendi iş parçacığında)."""
        u = ctypes.WinDLL("user32", use_last_error=True)
        u.SetWindowsHookExW.restype = wintypes.HHOOK
        u.SetWindowsHookExW.argtypes = [ctypes.c_int, _HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
        u.CallNextHookEx.restype = ctypes.c_ssize_t
        u.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]

        def proc(n, wp, lp):
            if n == 0:
                k = ctypes.cast(lp, ctypes.POINTER(_KbdLL)).contents
                if not k.flags & 0x10 and (k.vkCode == TAB or self.durum):  # enjekte tuşlar (ajan, biz) sayılmaz
                    try:
                        if self.tus(k.vkCode, wp in (0x100, 0x104), bool(k.flags & 0x20)):
                            return 1
                    except Exception:  # noqa: BLE001 - klavye asla kilitlenmesin
                        self.durum = ""
            return u.CallNextHookEx(None, n, wp, lp)

        self._proc = _HOOKPROC(proc)
        if u.SetWindowsHookExW(13, self._proc, None, 0):
            m = wintypes.MSG()
            while u.GetMessageW(ctypes.byref(m), None, 0, 0) > 0:
                pass


class _KI(ctypes.Structure):
    _fields_ = [("vk", wintypes.WORD), ("sc", wintypes.WORD), ("fl", wintypes.DWORD), ("t", wintypes.DWORD), ("ex", ctypes.c_size_t)]


class _U(ctypes.Union):
    _fields_ = [("ki", _KI), ("bos", ctypes.c_ubyte * 32)]


class _GIRDI(ctypes.Structure):
    _fields_ = [("tip", wintypes.DWORD), ("u", _U)]


def _gonder(tuslar: list[tuple[int, bool]]) -> None:
    a = (_GIRDI * len(tuslar))()
    for g, (vk, bas) in zip(a, tuslar):
        g.tip = 1
        g.u.ki = _KI(vk, ctypes.windll.user32.MapVirtualKeyW(vk, 0), 0 if bas else 2, 0, 0)
    ctypes.windll.user32.SendInput(len(a), a, ctypes.sizeof(_GIRDI))
