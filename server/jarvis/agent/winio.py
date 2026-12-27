"""Bilgisayar ajanı: Windows ekran yakalama (GDI) ve fare/klavye (SendInput). Ek paket yok.

Koordinatlar gerçek piksel: çağıran iş parçacığı `dpi_aware()` ile monitör başına DPI farkında olmalı.
"""

from __future__ import annotations

import ctypes
import struct
import time
import zlib
from ctypes import wintypes

import numpy as np

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

for _f, _res, _args in [
    ("GetDC", wintypes.HDC, [wintypes.HWND]),
    ("ReleaseDC", ctypes.c_int, [wintypes.HWND, wintypes.HDC]),
    ("GetForegroundWindow", wintypes.HWND, []),
    ("MonitorFromWindow", wintypes.HANDLE, [wintypes.HWND, wintypes.DWORD]),
    ("MonitorFromPoint", wintypes.HANDLE, [wintypes.POINT, wintypes.DWORD]),
    ("GetMonitorInfoW", wintypes.BOOL, [wintypes.HANDLE, ctypes.c_void_p]),
    ("SetCursorPos", wintypes.BOOL, [ctypes.c_int, ctypes.c_int]),
    ("GetCursorPos", wintypes.BOOL, [ctypes.POINTER(wintypes.POINT)]),
    ("SendInput", wintypes.UINT, [wintypes.UINT, ctypes.c_void_p, ctypes.c_int]),
    ("MapVirtualKeyW", wintypes.UINT, [wintypes.UINT, wintypes.UINT]),
    ("GetWindowTextLengthW", ctypes.c_int, [wintypes.HWND]),
    ("GetWindowTextW", ctypes.c_int, [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]),
    ("SetForegroundWindow", wintypes.BOOL, [wintypes.HWND]),
    ("IsIconic", wintypes.BOOL, [wintypes.HWND]),
    ("IsWindow", wintypes.BOOL, [wintypes.HWND]),
    ("IsHungAppWindow", wintypes.BOOL, [wintypes.HWND]),
    ("BringWindowToTop", wintypes.BOOL, [wintypes.HWND]),
    ("GetAncestor", wintypes.HWND, [wintypes.HWND, wintypes.UINT]),
    ("GetLastActivePopup", wintypes.HWND, [wintypes.HWND]),
    ("AttachThreadInput", wintypes.BOOL, [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]),
    ("ShowWindow", wintypes.BOOL, [wintypes.HWND, ctypes.c_int]),
    ("IsWindowVisible", wintypes.BOOL, [wintypes.HWND]),
    ("GetWindowRect", wintypes.BOOL, [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]),
    ("GetWindowLongW", wintypes.LONG, [wintypes.HWND, ctypes.c_int]),
    ("GetWindowThreadProcessId", wintypes.DWORD, [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]),
]:
    getattr(user32, _f).restype = _res
    getattr(user32, _f).argtypes = _args
for _f, _res, _args in [
    ("CreateCompatibleDC", wintypes.HDC, [wintypes.HDC]),
    ("CreateDIBSection", wintypes.HBITMAP, [wintypes.HDC, ctypes.c_void_p, wintypes.UINT,
                                           ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD]),
    ("SelectObject", wintypes.HGDIOBJ, [wintypes.HDC, wintypes.HGDIOBJ]),
    ("SetStretchBltMode", ctypes.c_int, [wintypes.HDC, ctypes.c_int]),
    ("StretchBlt", wintypes.BOOL, [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   wintypes.DWORD]),
    ("DeleteObject", wintypes.BOOL, [wintypes.HGDIOBJ]),
    ("DeleteDC", wintypes.BOOL, [wintypes.HDC]),
]:
    getattr(gdi32, _f).restype = _res
    getattr(gdi32, _f).argtypes = _args


def dpi_aware() -> None:
    try:
        user32.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        user32.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2
    except (AttributeError, OSError):
        pass


# --- Ekran ------------------------------------------------------------------------------------------------

class _MonitorInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD)]


def _mon_rect(hmon) -> tuple[int, int, int, int]:
    mi = _MonitorInfo(cbSize=ctypes.sizeof(_MonitorInfo))
    user32.GetMonitorInfoW(hmon, ctypes.byref(mi))
    r = mi.rcMonitor
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def foreground() -> tuple[int, str]:
    hwnd = user32.GetForegroundWindow() or 0
    n = user32.GetWindowTextLengthW(hwnd) if hwnd else 0
    buf = ctypes.create_unicode_buffer(n + 1)
    if hwnd:
        user32.GetWindowTextW(hwnd, buf, n + 1)
    return hwnd, buf.value


def _process_name(hwnd: int) -> str:
    """"chrome.exe"; okunamazsa (yönetici penceresi) ""."""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = k32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        buf, n = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        return buf.value.rsplit("\\", 1)[-1] if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""
    finally:
        k32.CloseHandle(h)


def windows() -> list[dict]:
    """Görünen üst düzey pencereler, üstten alta: {hwnd, title, process, rect (sol, üst, sağ, alt), layered}."""
    dwm = ctypes.WinDLL("dwmapi")
    out: list[dict] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if not n:
            return True
        cloaked = wintypes.DWORD()
        dwm.DwmGetWindowAttribute(wintypes.HWND(hwnd), 14, ctypes.byref(cloaked), 4)  # başka sanal masaüstünde / askıda
        if cloaked.value:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        r = wintypes.RECT()  # 9 = gölgesiz gerçek çerçeve
        if dwm.DwmGetWindowAttribute(wintypes.HWND(hwnd), 9, ctypes.byref(r), ctypes.sizeof(r)) != 0:
            user32.GetWindowRect(hwnd, ctypes.byref(r))
        if r.right - r.left > 1 and r.bottom - r.top > 1:
            out.append({"hwnd": hwnd, "title": buf.value, "process": _process_name(hwnd),
                        "rect": (r.left, r.top, r.right, r.bottom),
                        "layered": bool(user32.GetWindowLongW(hwnd, -20) & 0x80000)})  # WS_EX_LAYERED: saydam olabilir
        return True

    user32.EnumWindows(each, 0)
    return out


def active_monitor() -> tuple[int, int, int, int]:
    """Öndeki pencerenin monitörü (x, y, w, h); pencere yoksa birincil monitör."""
    hwnd = user32.GetForegroundWindow()
    if hwnd:
        return _mon_rect(user32.MonitorFromWindow(hwnd, 2))  # MONITOR_DEFAULTTONEAREST
    return _mon_rect(user32.MonitorFromPoint(wintypes.POINT(0, 0), 1))  # PRIMARY


class _BitmapInfoHeader(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]


def capture(rect: tuple[int, int, int, int], max_w: int = 1280) -> np.ndarray:
    """Ekranın bir bölgesini RGB dizi olarak (yükseklik, genişlik, 3); genişlik en çok max_w (oran korunur)."""
    x, y, w, h = rect
    ow = min(w, max_w)
    oh = max(1, round(h * ow / w))
    sdc = user32.GetDC(None)
    mdc = gdi32.CreateCompatibleDC(sdc)
    bits = ctypes.c_void_p()
    bmi = _BitmapInfoHeader(biSize=ctypes.sizeof(_BitmapInfoHeader), biWidth=ow, biHeight=-oh, biPlanes=1,
                            biBitCount=32, biCompression=0)
    hbmp = gdi32.CreateDIBSection(mdc, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
    old = gdi32.SelectObject(mdc, hbmp)
    try:
        gdi32.SetStretchBltMode(mdc, 4)  # HALFTONE: küçültmede yazılar okunur kalsın
        if not gdi32.StretchBlt(mdc, 0, 0, ow, oh, sdc, x, y, w, h, 0x00CC0020 | 0x40000000):  # SRCCOPY|CAPTUREBLT
            raise OSError("Ekran yakalanamadı (oturum kilitli olabilir)")
        buf = (ctypes.c_ubyte * (ow * oh * 4)).from_address(bits.value)
        img = np.frombuffer(buf, dtype=np.uint8).reshape(oh, ow, 4)[:, :, 2::-1].copy()  # BGRA → RGB
    finally:
        gdi32.SelectObject(mdc, old)
        gdi32.DeleteObject(hbmp)
        gdi32.DeleteDC(mdc)
        user32.ReleaseDC(None, sdc)
    return img


def settle(rect: tuple[int, int, int, int], cap: float = 3.0, quiet: float = 0.35, stable: float = 0.15,
           stop=None) -> float:
    """Sabit uyku yerine ekranın oturmasını bekler (Skydive raporu A2): 60 ms'de bir 96 px gri küçük görüntü.
    Değiştiyse ve `stable` sn sabit kaldıysa döner; hiç değişmezse `quiet` sn sonra; en çok `cap` sn.
    Geçen süreyi (sn) döndürür."""
    t0 = time.monotonic()

    def small() -> np.ndarray:
        return capture(rect, 96).mean(axis=2)

    try:
        prev = small()
        time.sleep(0.06)
        cur = small()
    except OSError:
        time.sleep(min(cap, 0.8))
        return time.monotonic() - t0
    # Sürekli oynayan şeyler (HUD animasyonu, video) eşiği yükseltir: ilk iki karenin farkı = gürültü
    thr = max(0.8, float(np.abs(cur - prev).mean()) * 2.5)
    prev = cur
    changed = False
    last_change = time.monotonic()
    while True:
        time.sleep(0.06)
        now = time.monotonic()
        if now - t0 >= cap or (stop and stop()):
            break
        try:
            cur = small()
        except OSError:
            break
        if float(np.abs(cur - prev).mean()) > thr:
            last_change, changed = now, True
        prev = cur
        if not changed and now - t0 >= quiet:
            break
        if changed and now - last_change >= stable:
            break
    return time.monotonic() - t0


def png(img: np.ndarray) -> bytes:
    h, w, _ = img.shape
    raw = np.hstack([np.zeros((h, 1), np.uint8), img.reshape(h, w * 3)]).tobytes()

    def chunk(t: bytes, d: bytes) -> bytes:
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def jpg(img: np.ndarray) -> bytes:
    """Gemini'ye giden görüntü: PNG'nin üçte biri kadar. Kodlayıcı çift sayılı kenar ister, son satır/sütun atılır."""
    import av

    from jarvis.modules.kamera import jpeg

    h, w, _ = img.shape
    return jpeg(av.VideoFrame.from_ndarray(np.ascontiguousarray(img[: h // 2 * 2, : w // 2 * 2]), format="rgb24"))


# --- Fare / klavye ----------------------------------------------------------------------------------------

class _MouseInput(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _KeybdInput(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _InputUnion(ctypes.Union):
    _fields_ = [("mi", _MouseInput), ("ki", _KeybdInput), ("_pad", ctypes.c_byte * 32)]


class _Input(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _InputUnion)]


def _send(*inputs: _Input) -> None:
    arr = (_Input * len(inputs))(*inputs)
    user32.SendInput(len(inputs), arr, ctypes.sizeof(_Input))


def _mouse(flags: int, data: int = 0) -> _Input:
    return _Input(type=0, u=_InputUnion(mi=_MouseInput(0, 0, data & 0xFFFFFFFF, flags, 0, 0)))


def _key(vk: int, up: bool = False, scan: int = 0, unicode: bool = False) -> _Input:
    flags = (0x0002 if up else 0) | (0x0004 if unicode else 0)
    if vk in _EXTENDED:
        flags |= 0x0001
    return _Input(type=1, u=_InputUnion(ki=_KeybdInput(vk, scan, flags, 0, 0)))


_BUTTONS = {"left": (0x0002, 0x0004), "right": (0x0008, 0x0010), "middle": (0x0020, 0x0040)}


# Ajanın imleci en son bıraktığı yer: Deniz fareyi oynattı mı diye bakılır (Skydive raporu B1)
last_pos: tuple[int, int] | None = None


def cursor() -> tuple[int, int]:
    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def glide(x: int, y: int, seconds: float = 0.22) -> None:
    """İmleci ışınlamak yerine yumuşak götürür (Skydive raporu B4): Deniz ne yapıldığını görür."""
    global last_pos
    x, y = int(x), int(y)
    try:
        sx, sy = cursor()
    except OSError:
        sx, sy = x, y
    steps = max(1, min(14, int(((x - sx) ** 2 + (y - sy) ** 2) ** 0.5 / 25)))
    for i in range(1, steps + 1):
        f = i / steps
        f = f * f * (3 - 2 * f)  # yumuşak başla, yumuşak dur
        user32.SetCursorPos(int(sx + (x - sx) * f), int(sy + (y - sy) * f))
        time.sleep(seconds / steps)
    user32.SetCursorPos(x, y)
    last_pos = (x, y)


def user_moved(tolerance: int = 20) -> bool:
    """Ajanın son hareketinden sonra imleç başka yere gitti mi (Deniz fareyi aldı)."""
    if last_pos is None:
        return False
    try:
        cx, cy = cursor()
    except OSError:
        return False
    return abs(cx - last_pos[0]) > tolerance or abs(cy - last_pos[1]) > tolerance


def click(x: int, y: int, button: str = "left", count: int = 1) -> None:
    glide(x, y)
    time.sleep(0.05)
    down, up = _BUTTONS[button]
    for _ in range(count):
        _send(_mouse(down), _mouse(up))
        time.sleep(0.06)


def scroll(x: int, y: int, clicks: int) -> None:
    """clicks > 0 yukarı, < 0 aşağı (bir tık = 120)."""
    glide(x, y)
    time.sleep(0.05)
    _send(_mouse(0x0800, int(clicks) * 120))


VK = {
    "enter": 0x0D, "return": 0x0D, "tab": 0x09, "esc": 0x1B, "escape": 0x1B, "space": 0x20, "backspace": 0x08,
    "delete": 0x2E, "del": 0x2E, "insert": 0x2D, "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28, "ctrl": 0x11, "control": 0x11, "shift": 0x10,
    "alt": 0x12, "win": 0x5B, "windows": 0x5B, "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73, "f5": 0x74,
    "f6": 0x75, "f7": 0x76, "f8": 0x77, "f9": 0x78, "f10": 0x79, "f11": 0x7A, "f12": 0x7B,
}
_EXTENDED = {0x2E, 0x2D, 0x24, 0x23, 0x21, 0x22, 0x25, 0x26, 0x27, 0x28, 0x5B}


_ALIAS = {"control": "ctrl", "ctl": "ctrl", "strg": "ctrl", "windows": "win", "super": "win", "cmd": "win", "meta": "win",
          "option": "alt", "return": "enter", "giriş": "enter", "escape": "esc", "del": "delete", "sil": "delete",
          "ins": "insert", "pgup": "pageup", "pgdn": "pagedown", "boşluk": "space"}
_MODS = ("ctrl", "alt", "shift", "win")


def canon(combo) -> str:
    """Tuş birleşiminin tek yazımı: takma adlar çözülür, değiştiriciler sabit sırada başa alınır.
    "Return+Control" → "ctrl+enter", "f4 + alt" → "alt+f4". Risk kapısı ve gönderim aynı biçimi kullanır."""
    if isinstance(combo, (list, tuple)):
        combo = "+".join(str(c) for c in combo)
    parts = [_ALIAS.get(p, p) for p in str(combo or "").lower().replace(" ", "").split("+") if p]
    mods = [m for m in _MODS if m in parts]
    return "+".join(mods + [p for p in parts if p not in _MODS])


def parse_keys(combo: str) -> list[int]:
    """ "ctrl+l" → [VK_CONTROL, 'L']. Bilinmeyen tuş → ValueError."""
    out = []
    for part in canon(combo).split("+"):
        if part in VK:
            out.append(VK[part])
        elif len(part) == 1 and part.isascii() and part.isalnum():
            out.append(ord(part.upper()))
        else:
            raise ValueError(f"Bilinmeyen tuş: {part or '(boş)'}")
    return out


def press(combo: str) -> None:
    vks = parse_keys(combo)
    _send(*[_key(v) for v in vks])
    time.sleep(0.03)
    _send(*[_key(v, up=True) for v in reversed(vks)])


def _onde(hwnd: int, sn: float = 0.0) -> bool:
    """Pencere (ya da onun açtığı "kaydedilsin mi?" gibi pencere) önde mi; en çok `sn` saniye beklenir."""
    son = time.monotonic() + sn
    while True:
        fg = user32.GetForegroundWindow()
        if fg and (fg == hwnd or user32.GetAncestor(fg, 3) == hwnd):  # GA_ROOTOWNER
            return True
        if time.monotonic() >= son:
            return False
        time.sleep(0.03)


def bring_to_front(hwnd: int) -> bool:
    """Pencereyi öne getirir; gerçekten öne geldiyse True. Windows arka plandaki süreçlerin odak almasını kısıtlar.
    Önce öndeki pencerenin girdisine kısa süre bağlanılır (yöntem Open Ultron'dan uyarlandı, `desktop_control.focus`,
    Apache-2.0, bkz. android/UCUNCU-TARAF.md); olmazsa Alt'a basıp bırakılır. Alt tek yol iken öndeki uygulamanın menüsünü açabiliyordu."""
    if not hwnd or not user32.IsWindow(hwnd):
        return False
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    if _onde(hwnd):
        return True
    hedef = user32.GetLastActivePopup(hwnd) or hwnd  # soru penceresi açıksa asıl pencere odak alamaz
    fg = user32.GetForegroundWindow()
    ben = ctypes.windll.kernel32.GetCurrentThreadId()
    bagli = []
    if not (fg and user32.IsHungAppWindow(fg)) and not user32.IsHungAppWindow(hwnd):  # donmuş pencereye bağlanmak bizi de dondurur
        bagli = [t for t in {user32.GetWindowThreadProcessId(h, None) for h in (fg, hwnd) if h} - {0, ben}
                 if user32.AttachThreadInput(ben, t, True)]
    try:
        user32.BringWindowToTop(hedef)
        user32.SetForegroundWindow(hedef)
    finally:
        for t in bagli:
            user32.AttachThreadInput(ben, t, False)
    if _onde(hwnd, 0.3):
        return True
    _send(_key(0x12), _key(0x12, up=True))  # Alt: bu süreci "son girdiyi veren" yapar
    user32.SetForegroundWindow(hedef)
    return _onde(hwnd, 0.3)


def type_text(text: str, stop=None) -> None:
    """Unicode yazar (klavye düzeninden bağımsız, Türkçe karakterler dahil). stop() True olursa yarıda keser."""
    for ch in text:
        if stop and stop():
            return
        if ch == "\n":
            press("enter")
        elif ch == "\t":
            press("tab")
        else:
            for unit in struct.unpack(f"<{len(ch.encode('utf-16-le')) // 2}H", ch.encode("utf-16-le")):
                _send(_key(0, scan=unit, unicode=True), _key(0, up=True, scan=unit, unicode=True))
        time.sleep(0.012)
