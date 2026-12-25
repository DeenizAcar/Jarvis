"""PC kontrolü (Aşama 5): güç, medya tuşları, tarayıcı/YouTube, pencere yerleştirme, modlar.

Sadece burada tanımlı işler yapılır; dışarıdan gelen metin hiçbir zaman komut olarak çalıştırılmaz
(URL'ler http/https ile sınırlı, uygulamalar `APPS` listesinden ya da config.toml'dan).

Servis Deniz'in oturumunda çalıştığı için pencere açma/taşıma ve kilitleme doğrudan çalışır.
Güç işlemleri cevap seslendirilebilsin diye birkaç saniye gecikmeyle yapılır.
"""

from __future__ import annotations

from jarvis.testguard import real_effect
import ctypes
import json
import logging
import os
import subprocess
import threading
import time
import urllib.parse
from ctypes import wintypes
from datetime import datetime, timedelta

from jarvis.config import load_config
from jarvis.storage.db import kv_get, kv_set

log = logging.getLogger("jarvis.pc")
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# ── Güç ──────────────────────────────────────────────────────────────────────
POWER_LABEL = {"kilitle": "kilitliyorum", "uyut": "uyutuyorum", "kapat": "kapatıyorum",
               "yeniden_baslat": "yeniden başlatıyorum"}
PENDING_KEY = "pc_pending"          # onay bekleyen güç işlemi: {"action", "expires"}
PENDING_TTL = timedelta(seconds=60)
SHUTDOWN_KEY = "pc_shutdown_at"     # zamanlanmış kapatma (iptal edilebilsin diye)


def _later(seconds: float, fn, *args) -> threading.Timer:
    t = threading.Timer(seconds, fn, args)
    t.daemon = True
    t.start()
    return t


_power_timer: threading.Timer | None = None  # bekleyen kilitle/uyut ("iptal" durdurabilsin)


@real_effect(True)
def monitor_off() -> bool:
    """Ekranları kapatır (PC çalışmaya devam eder; fare/klavye açar). 16 Ara: "ekranı kapat" PC'yi kapatma soruyordu."""
    def _off() -> None:
        # SendMessage yayın penceresi takılabilir: PostMessage + kısa gecikme (cevap önce okunsun)
        ctypes.windll.user32.PostMessageW(0xFFFF, 0x0112, 0xF170, 2)  # HWND_BROADCAST, WM_SYSCOMMAND, SC_MONITORPOWER, kapalı

    _later(4, _off)
    return True


@real_effect(True)
def lock() -> bool:
    return bool(ctypes.windll.user32.LockWorkStation())


class _Luid(ctypes.Structure):
    _fields_ = [("LowPart", wintypes.DWORD), ("HighPart", wintypes.LONG)]


class _TokenPrivileges(ctypes.Structure):
    _fields_ = [("PrivilegeCount", wintypes.DWORD), ("Luid", _Luid), ("Attributes", wintypes.DWORD)]


def _enable_shutdown_privilege() -> bool:
    """SeShutdownPrivilege kullanıcıda var ama süreçte kapalı gelir; SetSuspendState onsuz başarısız olur."""
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    adv.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    adv.LookupPrivilegeValueW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.POINTER(_Luid)]
    adv.AdjustTokenPrivileges.argtypes = [wintypes.HANDLE, wintypes.BOOL, ctypes.POINTER(_TokenPrivileges),
                                          wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p]
    token = wintypes.HANDLE()
    if not adv.OpenProcessToken(k32.GetCurrentProcess(), 0x0020 | 0x0008, ctypes.byref(token)):  # ADJUST | QUERY
        return False
    try:
        tp = _TokenPrivileges(PrivilegeCount=1, Attributes=0x2)  # SE_PRIVILEGE_ENABLED
        if not adv.LookupPrivilegeValueW(None, "SeShutdownPrivilege", ctypes.byref(tp.Luid)):
            return False
        ok = adv.AdjustTokenPrivileges(token, False, ctypes.byref(tp), 0, None, None)
        return bool(ok) and ctypes.get_last_error() == 0
    finally:
        k32.CloseHandle(token)


def _sleep_now() -> None:
    # SetSuspendState(hibernate=False): S3 uyku (WoL ile uyanır). rundll32 yolu hazırda bekletir.
    if not _enable_shutdown_privilege():
        log.warning("Kapatma yetkisi açılamadı (SeShutdownPrivilege)")
    powrprof = ctypes.WinDLL("powrprof", use_last_error=True)
    powrprof.SetSuspendState.argtypes = [wintypes.BOOLEAN, wintypes.BOOLEAN, wintypes.BOOLEAN]
    if not powrprof.SetSuspendState(False, False, False):
        log.warning("Uyku başarısız (SetSuspendState, hata %s)", ctypes.get_last_error())


def _shutdown(flag: str, seconds: int) -> bool:
    r = subprocess.run(["shutdown", flag, "/t", str(seconds)], capture_output=True, creationflags=_NO_WINDOW)
    if r.returncode == 0:
        kv_set(SHUTDOWN_KEY, (datetime.now() + timedelta(seconds=seconds)).isoformat())
    else:
        log.warning("shutdown %s başarısız: %s", flag, r.stderr.decode("mbcs", "replace").strip())
    return r.returncode == 0


@real_effect(True)
def power(action: str) -> bool:
    """İşlemi başlatır. kilitle/uyut: `power_delay_seconds` sonra; kapat/yeniden başlat:
    `shutdown_delay_seconds` sonra (Windows'un kendi sayacı, "iptal" ile durdurulur)."""
    global _power_timer
    cfg = load_config().pc
    log.info("Güç işlemi: %s", action)
    if action in ("kilitle", "uyut"):
        if _power_timer:
            _power_timer.cancel()
        _power_timer = _later(cfg.power_delay_seconds, lock if action == "kilitle" else _sleep_now)
    elif action == "kapat":
        return _shutdown("/s", cfg.shutdown_delay_seconds)
    elif action == "yeniden_baslat":
        return _shutdown("/r", cfg.shutdown_delay_seconds)
    else:
        return False
    return True


def cancel_shutdown() -> bool:
    """Zamanlanmış kapatma/yeniden başlatmayı ve birkaç saniye sonraki kilitle/uyut'u iptal eder (yoksa False)."""
    global _power_timer
    waiting, _power_timer = _power_timer, None
    stopped = bool(waiting and waiting.is_alive())
    if waiting:
        waiting.cancel()
    at = kv_get(SHUTDOWN_KEY)
    if not at:
        return stopped
    kv_set(SHUTDOWN_KEY, None)
    if datetime.fromisoformat(at) < datetime.now():
        return stopped
    return subprocess.run(["shutdown", "/a"], capture_output=True, creationflags=_NO_WINDOW).returncode == 0


def set_pending(action: str) -> None:
    """Güç onayı Jarvis'in tek bekleyen sorusu olarak (`router.pending`): başka bir cümle gelince düşer."""
    from jarvis.router import pending

    pending.ask("power", PENDING_TTL, action=action)


def take_pending() -> str | None:
    """Onay bekleyen güç işlemini (süresi dolmadıysa) alır ve temizler. Bekleyen soru güç değilse dokunmaz."""
    from jarvis.router import pending

    p = pending.peek()
    if not p or p["kind"] != "power":
        return None
    pending.take()
    return p["data"]["action"]


# ── Wake-on-LAN bilgisi (telefon paketi kendisi yollar) ──────────────────────
def wol_info() -> dict | None:
    """Bağlı Ethernet kartının MAC'i ve yayın adresi: telefon bunu saklar, PC uyurken kullanır."""
    import ipaddress

    ps = ("Get-NetAdapter -Physical | Where-Object { $_.Status -eq 'Up' -and $_.MediaType -eq '802.3' } | "
          "ForEach-Object { $ip = Get-NetIPAddress -InterfaceIndex $_.ifIndex -AddressFamily IPv4 -ErrorAction "
          "SilentlyContinue | Select-Object -First 1; [pscustomobject]@{ mac = $_.MacAddress; ip = $ip.IPAddress; "
          "prefix = $ip.PrefixLength } } | Select-Object -First 1 | ConvertTo-Json -Compress")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                           capture_output=True, timeout=20, creationflags=_NO_WINDOW)
        d = json.loads(r.stdout.decode("utf-8", "replace") or "null")
    except (OSError, subprocess.TimeoutExpired, ValueError) as e:
        log.warning("WoL bilgisi okunamadı: %s", e)
        return None
    if not d or not d.get("mac") or not d.get("ip"):
        return None
    net = ipaddress.ip_interface(f"{d['ip']}/{d['prefix']}").network
    return {"mac": d["mac"].replace("-", ":"), "broadcast": str(net.broadcast_address)}


# ── Medya tuşları (Spotify API'si kurulmadan da çalışır) ─────────────────────
_VK = {"play_pause": 0xB3, "next": 0xB0, "previous": 0xB1, "volume_up": 0xAF, "volume_down": 0xAE, "mute": 0xAD}


@real_effect(None)
def media_key(name: str, times: int = 1) -> None:
    vk = _VK[name]
    for _ in range(times):
        ctypes.windll.user32.keybd_event(vk, 0, 1, 0)   # KEYEVENTF_EXTENDEDKEY
        ctypes.windll.user32.keybd_event(vk, 0, 3, 0)   # + KEYEVENTF_KEYUP
        time.sleep(0.03)


# ── Sistem sesi: Core Audio (IAudioEndpointVolume, ctypes COM; ek paket yok) ─────────────────────────────
def _aygit():
    """Varsayılan çıkış aygıtı (IMMDevice) ve COM çağırıcı."""
    import uuid

    ole32 = ctypes.OleDLL("ole32")
    ole32.CoInitializeEx(None, 2)  # COINIT_APARTMENTTHREADED; zaten açıksa S_FALSE
    guid = lambda s: (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(s).bytes_le)  # noqa: E731
    enum = ctypes.c_void_p()
    ole32.CoCreateInstance(guid("BCDE0395-E52F-467C-8E3D-C4579291692E"), None, 23,
                           guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), ctypes.byref(enum))

    def call(obj, idx, *args, types=()):
        vt = ctypes.cast(ctypes.cast(obj, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
        fn = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *types)(vt[idx])
        return fn(obj, *args)

    dev = ctypes.c_void_p()
    call(enum, 4, 0, 1, ctypes.byref(dev), types=(ctypes.c_int, ctypes.c_int, ctypes.c_void_p))  # eRender, eMultimedia
    return dev, call


def _endpoint_volume():
    """Varsayılan çıkış aygıtının IAudioEndpointVolume işaretçisi ve çağırıcı."""
    import uuid

    dev, call = _aygit()
    guid = lambda s: (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(s).bytes_le)  # noqa: E731
    vol = ctypes.c_void_p()
    call(dev, 3, guid("5CDF2C82-841E-4546-9722-0CF74078229A"), 23, None, ctypes.byref(vol),
         types=(ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p))
    return vol, call


@real_effect(None)
def uygulama_sesi(exe: str, yuzde: int | None = None, fark: int = 0) -> int | None:
    """Tek programın Windows ses karıştırıcısındaki düzeyi (ör. spotify.exe). Yeni yüzde; program ses çıkarmıyorsa None."""
    import uuid

    from jarvis.voice.gorusme import surecler

    pidler = {p for p, ad in surecler() if ad == exe}
    if not pidler:
        return None
    guid = lambda s: (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(s).bytes_le)  # noqa: E731
    P, sonuc = ctypes.c_void_p, None
    try:
        dev, call = _aygit()
        man, enum, n = P(), P(), ctypes.c_int()
        call(dev, 3, guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), 23, None, ctypes.byref(man), types=(P, ctypes.c_uint, P, P))
        call(man, 5, ctypes.byref(enum), types=(P,))        # IAudioSessionManager2.GetSessionEnumerator
        call(enum, 3, ctypes.byref(n), types=(P,))
        for i in range(n.value):
            s, s2, vol, pid, v = P(), P(), P(), wintypes.DWORD(), ctypes.c_float()
            call(enum, 4, i, ctypes.byref(s), types=(ctypes.c_int, P))
            call(s, 0, guid("BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D"), ctypes.byref(s2), types=(P, P))
            call(s2, 14, ctypes.byref(pid), types=(P,))     # IAudioSessionControl2.GetProcessId
            if pid.value not in pidler:
                continue
            call(s, 0, guid("87CE5498-68D6-44E5-9215-6DA47EF883D8"), ctypes.byref(vol), types=(P, P))
            call(vol, 4, ctypes.byref(v), types=(P,))       # ISimpleAudioVolume.GetMasterVolume
            yeni = max(0, min(100, round(v.value * 100) + fark if yuzde is None else yuzde))
            if yuzde is not None or fark:
                call(vol, 3, yeni / 100, None, types=(ctypes.c_float, P))
            sonuc = yeni
    except OSError as e:
        log.warning("Uygulama sesi ayarlanamadı: %s", e)
    return sonuc


@real_effect(None)
def is_muted() -> bool | None:
    try:
        vol, call = _endpoint_volume()
        b = ctypes.c_int()
        call(vol, 15, ctypes.byref(b), types=(ctypes.c_void_p,))  # GetMute
        return bool(b.value)
    except OSError as e:
        log.warning("Ses durumu okunamadı: %s", e)
        return None


@real_effect(True)
def set_mute(on: bool) -> bool:
    try:
        vol, call = _endpoint_volume()
        call(vol, 14, int(on), None, types=(ctypes.c_int, ctypes.c_void_p))  # SetMute
        return True
    except OSError as e:
        log.warning("Sessize alınamadı: %s", e)
        return False


# ── Pencereler ve monitörler ─────────────────────────────────────────────────
user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32.GetForegroundWindow.restype = wintypes.HWND
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, wintypes.UINT]
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.IsIconic.argtypes = [wintypes.HWND]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                ctypes.POINTER(wintypes.DWORD)]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]


class _MonitorInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD)]


def _dpi_aware() -> None:
    """Bu iş parçacığını monitör başına DPI farkında yap: koordinatlar gerçek piksel olsun."""
    try:
        user32.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        user32.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2
    except (AttributeError, OSError):
        pass


class _LastInput(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


def idle_seconds() -> float:
    """Son klavye/fare girişinden bu yana geçen süre (Jarvis'in kendi SendInput'u da sayılır)."""
    li = _LastInput(cbSize=ctypes.sizeof(_LastInput))
    if not user32.GetLastInputInfo(ctypes.byref(li)):
        return 0.0
    return ((kernel32.GetTickCount() - li.dwTime) & 0xFFFFFFFF) / 1000


def user_away(idle_minutes: float = 2) -> bool:
    """Deniz PC başında değil mi: oturum kilitli ya da bir süredir klavye/fare kullanılmamış.
    Telefon bildirimi buna göre gider (16 Ara: PC başındayken "görev bitti" bildirimleri gereksizdi)."""
    from jarvis.modules import pc_voice

    try:
        if not pc_voice.session_unlocked():
            return True
    except OSError:
        pass
    return idle_seconds() > idle_minutes * 60


def monitors() -> list[dict]:
    """Bağlı monitörler: [{"primary", "work": (l, t, r, b)}]; birincil önce, sonra soldan sağa."""
    _dpi_aware()
    out: list[dict] = []
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HANDLE, wintypes.HDC, ctypes.POINTER(wintypes.RECT),
                              wintypes.LPARAM)

    def cb(hmon, _hdc, _rect, _lp):
        mi = _MonitorInfo(cbSize=ctypes.sizeof(_MonitorInfo))
        if user32.GetMonitorInfoW(wintypes.HANDLE(hmon), ctypes.byref(mi)):
            w = mi.rcWork
            out.append({"primary": bool(mi.dwFlags & 1), "work": (w.left, w.top, w.right, w.bottom)})
        return True

    user32.EnumDisplayMonitors(None, None, proc(cb), 0)
    out.sort(key=lambda m: (not m["primary"], m["work"][0]))
    return out


def pick_monitor(name: str | None) -> dict | None:
    """ "ana" = birincil, "yan" = birincil olmayan ilk monitör (yoksa None: taşımadan bırak)."""
    mons = monitors()
    if not mons or not name:
        return None
    if name == "ana":
        return mons[0]
    return mons[1] if len(mons) > 1 else None


def _exe_of(hwnd: int) -> str:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(520)
        n = wintypes.DWORD(520)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
            return os.path.basename(buf.value).lower()
        return ""
    finally:
        kernel32.CloseHandle(h)


def _is_main_window(hwnd: int) -> bool:
    """Açılış/güncelleme pencereleri (Discord Updater, Steam açılış ekranı) gibi küçük pencereler değil."""
    if user32.IsIconic(hwnd):
        return True  # simge durumundaki pencerenin boyutu anlamsız
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return r.right - r.left >= 500 and r.bottom - r.top >= 400 and "updater" not in buf.value.lower()


def windows_of(exes: tuple[str, ...]) -> list[int]:
    """Verilen exe'lerin görünür, başlıklı üst düzey ana pencereleri (araç ve açılış pencereleri hariç)."""
    found: list[int] = []
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _lp):
        if (user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0
                and not user32.GetWindowLongW(hwnd, -20) & 0x80  # WS_EX_TOOLWINDOW
                and _exe_of(hwnd) in exes and _is_main_window(hwnd)):
            found.append(hwnd)
        return True

    user32.EnumWindows(proc(cb), 0)
    return found


def move_to_monitor(hwnd: int, mon: dict) -> None:
    left, top, right, bottom = mon["work"]
    user32.ShowWindow(hwnd, 9)   # SW_RESTORE (büyütülmüş pencere taşınmaz)
    user32.SetWindowPos(hwnd, None, left, top, right - left, bottom - top, 0x0014)  # NOZORDER | NOACTIVATE
    user32.ShowWindow(hwnd, 3)   # SW_MAXIMIZE


def _place(exes: tuple[str, ...], before: set[int], monitor: str | None, timeout: float = 15,
           new_only: bool = False) -> bool:
    """Az önce açılan pencereyi bulup monitöre taşır: yeni pencere > öndeki pencere > mevcut pencere.
    new_only: sadece yeni açılan pencere taşınır (tarayıcıda mevcut pencereye dokunma)."""
    mon = pick_monitor(monitor)
    if not mon:
        return False
    _dpi_aware()
    deadline = time.monotonic() + timeout
    hwnd = None
    while time.monotonic() < deadline:
        now = windows_of(exes)
        new = [h for h in now if h not in before]
        fg = user32.GetForegroundWindow()
        if new:
            hwnd = fg if fg in new else new[0]
            break
        if not new_only and fg in now and time.monotonic() > deadline - timeout + 3:  # açık pencere öne geldi
            hwnd = fg
            break
        time.sleep(0.4)
    if hwnd is None:
        now = [] if new_only else windows_of(exes)
        if not now:
            return False
        hwnd = now[0]
    time.sleep(0.3)  # pencere kendi boyutunu ayarlasın
    move_to_monitor(hwnd, mon)
    return True


# ── Tarayıcı / uygulama açma ─────────────────────────────────────────────────
BROWSER_EXES = ("chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe")
# Bilinen uygulamalar: ad → (başlatma adresi, pencere exe'leri)
APPS: dict[str, tuple[str, tuple[str, ...]]] = {
    "steam": ("steam://open/main", ("steamwebhelper.exe", "steam.exe")),
    "spotify": ("spotify:", ("spotify.exe",)),
    "discord": ("discord://-/", ("discord.exe",)),
}


@real_effect(True)
def open_url(url: str, monitor: str | None = None) -> bool:
    """Adresi varsayılan tarayıcıda açar (sadece http/https)."""
    if not url.startswith(("https://", "http://")):
        log.warning("Açılmadı (http/https değil): %s", url[:80])
        return False
    browser = _default_browser() if monitor else None
    try:
        if browser:
            # Monitöre yerleştirilecekse YENİ pencere: mevcut penceredeki sekmeler yerinden oynamasın.
            before = set(windows_of(BROWSER_EXES))
            flag = "-new-window" if "firefox" in browser.lower() else "--new-window"
            subprocess.Popen([browser, flag, url], close_fds=True, creationflags=0x01000000)  # Job'dan ayrıl
            _place(BROWSER_EXES, before, monitor, new_only=True)
        else:
            os.startfile(url)  # noqa: S606
    except OSError as e:
        log.warning("Adres açılamadı (%s): %s", url[:80], e)
        return False
    return True


def _default_browser() -> str | None:
    """Varsayılan tarayıcının exe yolu (https ilişkilendirmesinden)."""
    import shlex
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice") as k:
            prog = winreg.QueryValueEx(k, "ProgId")[0]
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, rf"{prog}\shell\open\command") as k:
            exe = shlex.split(winreg.QueryValueEx(k, None)[0], posix=False)[0].strip('"')
    except (OSError, ValueError, IndexError):
        return None
    return exe if os.path.basename(exe).lower() in BROWSER_EXES and os.path.isfile(exe) else None


@real_effect(True)
def open_app(name: str, monitor: str | None = None) -> bool:
    app = APPS.get(name)
    if not app:
        log.warning("Bilinmeyen uygulama: %s", name)
        return False
    target, exes = app
    before = set(windows_of(exes)) if monitor else set()
    try:
        os.startfile(target)  # noqa: S606
    except OSError as e:
        log.warning("%s açılamadı: %s", name, e)
        return False
    if monitor:
        _place(exes, before, monitor, timeout=40 if not before else 15)  # Steam soğuk açılışta yavaş
    return True


def ensure_app(name: str, monitor: str | None = None) -> bool:
    """Açık değilse aç; açıksa (yeni pencere açmadan) penceresini monitöre taşı."""
    exes = ("chrome.exe",) if name == "chrome" else APPS.get(name, ("", ()))[1]
    wins = windows_of(exes)
    if wins:
        if monitor and (mon := pick_monitor(monitor)):
            _dpi_aware()
            move_to_monitor(wins[0], mon)
        return True
    if name == "chrome":
        return open_url("https://www.google.com", monitor)
    return open_app(name, monitor)


# Nazik kapatma: pencereye "kapan" mesajı (WM_CLOSE). Zorla öldürülmez; kaydedilmemiş iş varsa uygulama sorar.
# Asla kapatılmayanlar: Jarvis'in kendisi, sistem, Tailscale, ses/sürücü araçları.
NEVER_CLOSE = {"explorer.exe", "msedge.exe", "python.exe", "pythonw.exe", "jarvis-service.exe", "tailscale-ipn.exe",
               "claude.exe", "windowsterminal.exe", "fnkey.exe", "smartthings.exe", "textinputhost.exe",
               "applicationframehost.exe", "shellexperiencehost.exe", "searchhost.exe", "startmenuexperiencehost.exe"}


@real_effect(0)
def close_apps(exes: list[str]) -> int:
    """Listedeki uygulamaların pencerelerine WM_CLOSE gönderir. Kapatılan pencere sayısı."""
    want = tuple(e.lower() for e in exes if e.lower() not in NEVER_CLOSE)
    n = 0
    for hwnd in windows_of(want):
        if user32.PostMessageW(hwnd, 0x0010, 0, 0):  # WM_CLOSE
            n += 1
    log.info("Kapatılan pencere: %d (%s)", n, ", ".join(want))
    return n


def youtube_search(query: str) -> bool:
    """YouTube araması: bir YouTube hesabı bağlıysa Data API ile ilk video doğrudan açılır
    (search.list = 100 kota birimi), değilse ya da API hata verirse arama sonuçları sayfası."""
    from jarvis.modules import youtube

    try:
        vid = youtube.first_video(query) if youtube.connected() else None
    except youtube.YouTubeError as e:
        log.warning("YouTube API araması olmadı, sonuç sayfası açılıyor: %s", e)
        vid = None
    if vid:
        return open_url(f"https://www.youtube.com/watch?v={vid}")
    return open_url("https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(query))


# ── Modlar ───────────────────────────────────────────────────────────────────
# Varsayılanlar; config.toml'daki [modes.<ad>] aynı adı ezer, yenisini ekler.
DEFAULT_MODES: dict[str, dict] = {
    "oyun": {"say": "Oyun modu hazır.", "steps": [
        {"profile": "performance"},
        {"app": "steam", "monitor": "ana"},
        {"url": "https://www.youtube.com", "monitor": "yan"},
    ]},
    "iyi_geceler": {"steps": [{"profile": "quiet"}]},
    "gunaydin": {"steps": [{"profile": "entertainment"}]},
    # Güzin modları (14 Kas, Deniz). "close" listesi config.toml'dan değiştirilebilir ([modes.guzin_film]).
    "guzin_film": {"say": "Film modu hazır, iyi seyirler.", "steps": [
        {"ensure": "discord", "monitor": "yan"},
        {"ensure": "chrome", "monitor": "ana"},
        {"light": 10},
        {"close": ["steamwebhelper.exe", "EpicGamesLauncher.exe", "Code.exe", "devenv.exe", "Unity Hub.exe",
                   "Unity.exe", "GitHubDesktop.exe", "Aseprite.exe", "CurseForge.exe", "wps.exe",
                   "XboxPcApp.exe"]},
    ]},
    "guzin_oyun": {"say": "Oyun modu hazır, iyi eğlenceler.", "steps": [
        {"ensure": "discord", "monitor": "yan"},
        {"ensure": "steam", "monitor": "ana"},
        {"light": 100},
    ]},
}
_mode_lock = threading.Lock()


def modes() -> dict[str, dict]:
    return {**DEFAULT_MODES, **load_config().modes}


def _run_step(step: dict) -> bool:
    if "profile" in step:
        from jarvis.modules import control_center

        return control_center.set_profile(step["profile"])
    if "app" in step:
        return open_app(step["app"], step.get("monitor"))
    if "ensure" in step:
        return ensure_app(step["ensure"], step.get("monitor"))
    if "light" in step:
        from jarvis.modules import smartthings

        return smartthings.set_level(int(step["light"]))
    if "close" in step:
        close_apps(step["close"])
        return True
    if "url" in step:
        return open_url(step["url"], step.get("monitor"))
    if "spotify" in step:
        from jarvis.modules import spotify

        return spotify.play(step["spotify"]).ok
    log.warning("Bilinmeyen mod adımı: %s", step)
    return False


@real_effect([])
def run_mode(name: str) -> list[dict]:
    """Modun adımlarını sırayla çalıştırır; başarısız adımları döndürür (log'a da yazar)."""
    mode = modes().get(name)
    if not mode:
        return [{"mode": name}]
    failed = []
    with _mode_lock:  # iki mod aynı anda pencere taşımasın
        for step in mode.get("steps", []):
            try:
                ok = _run_step(step)
            except Exception:
                log.exception("Mod adımı hata verdi: %s", step)
                ok = False
            if not ok:
                failed.append(step)
    log.info("Mod '%s' çalıştı%s", name, f", başarısız adımlar: {failed}" if failed else "")
    return failed


def run_mode_async(name: str) -> None:
    """Cevabı bekletmeden çalıştır (pencere açmak saniyeler sürer)."""
    if name in modes():
        threading.Thread(target=run_mode, args=(name,), daemon=True, name=f"mod-{name}").start()
