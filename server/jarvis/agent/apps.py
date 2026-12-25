"""Uygulama açma/kapama: Başlat menüsüne tıklamadan, doğrudan.

Açma: `Get-StartApps` listesi (ad → AppID, 1 saat önbellek) → `shell:AppsFolder\\<AppID>`.
Kapama: adı başlığında ya da exe'sinde geçen pencerelere WM_CLOSE (nazik; kaydedilmemiş iş varsa uygulama sorar).
"""

from __future__ import annotations

from jarvis.modules import geri
from jarvis.testguard import real_effect
import json
import logging
import os
import re
import subprocess
import threading
import time

log = logging.getLogger("jarvis.agent")

# Söylenen ad → Başlat menüsündeki ad (normalize edilmiş). Gerisi doğrudan listeden bulunur.
ALIASES = {
    "chrome": "google chrome", "google": "google chrome", "gezgin": "dosya gezgini", "dosyalar": "dosya gezgini",
    "explorer": "dosya gezgini", "notepad": "not defteri", "hesap makinası": "hesap makinesi",
    "calculator": "hesap makinesi", "ayarları": "ayarlar", "word": "word", "excel": "excel",
    "vs code": "visual studio code", "vscode": "visual studio code", "terminal": "terminal",
    "görev yöneticisi": "görev yöneticisi", "paint": "paint", "edge": "microsoft edge",
    "kurama": "google chrome", "kurom": "google chrome", "krom": "google chrome", "kırom": "google chrome",  # ve "Chrome"u böyle
    "cloud": "claude", "klod": "claude", "clod": "claude", "kılavd": "claude", "kılavdu": "claude", "klavd": "claude", "kloud": "claude",  # Whisper "Claude"u böyle yazıyor
}
# Kapatılmayacaklar (Jarvis'in kendisi, sistem kabuğu)
NEVER_CLOSE = {"explorer.exe", "python.exe", "pythonw.exe", "jarvis-service.exe", "claude.exe",
               "shellexperiencehost.exe", "searchhost.exe", "startmenuexperiencehost.exe", "textinputhost.exe"}
# Tek başına uygulama adı sayılmayan sözler ("geri aç" → Geri Bildirim Merkezi açılmıştı, 25 Ara)
_GENEL_SOZ = {"geri", "yeni", "ileri", "ses", "ekran", "sayfa", "sekme", "pencere", "bunu", "onu", "tekrar", "hızlı", "yavaş", "uygulama", "program"}
_SUFFIXES = ("nı", "ni", "nu", "nü", "yı", "yi", "yu", "yü", "ı", "i", "u", "ü",  # "-(y/n)ı" belirtme eki
             "nın", "nin", "nun", "nün", "ye", "ya", "ne", "na", "e", "a")  # "balatronun", "learne git"

_cache: dict = {"at": 0.0, "apps": {}, "names": {}}


def norm(s: str) -> str:
    s = s.replace("I", "ı").replace("İ", "i").lower()
    s = re.sub(r"[’'`]", "", s)
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


_scan_lock = threading.Lock()


def start_apps() -> dict[str, str]:
    """{normalize ad: AppID}. Liste eskiyse eldeki hemen döner, arkada tazelenir (PowerShell 1,7 sn: saatte bir
    "X aç" bunu bekliyordu)."""
    if _cache["apps"]:
        if time.monotonic() - _cache["at"] > 3600 and _scan_lock.acquire(blocking=False):
            def refresh() -> None:
                try:
                    _scan()
                finally:
                    _scan_lock.release()
            threading.Thread(target=refresh, daemon=True, name="apps-refresh").start()
        return _cache["apps"]
    with _scan_lock:
        # Az önce denendiyse (okunamadı) her cümlede 20 sn beklenmesin
        if not _cache["apps"] and time.monotonic() - _cache.get("tried", -1e9) > 60:
            _cache["tried"] = time.monotonic()
            _scan()
    return _cache["apps"]


@real_effect({})
def _scan() -> dict[str, str]:
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command",
             "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | Select-Object Name,AppID | "
             "ConvertTo-Json -Compress"],
            capture_output=True, text=True, encoding="utf-8", timeout=20,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        rows = json.loads(out or "[]")
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        log.warning("Başlat uygulamaları okunamadı: %s", e)
        return _cache["apps"]
    rows = [r for r in (rows if isinstance(rows, list) else [rows]) if r.get("Name")]
    apps = {norm(r["Name"]): r["AppID"] for r in rows}
    _cache.update(at=time.monotonic(), apps=apps, names={norm(r["Name"]): r["Name"] for r in rows})
    return apps


def display(n: str) -> str:
    """Normalize ad → Başlat menüsündeki asıl yazılışı ("not defteri" → "Not Defteri")."""
    return _cache["names"].get(n, n)


def _candidates(spoken: str) -> list[str]:
    s = norm(spoken)
    out = [s]
    for suf in _SUFFIXES:
        if s.endswith(suf) and len(s) - len(suf) >= 3:
            out.append(s[: -len(suf)].rstrip())
    return out


def resolve(spoken: str) -> tuple[str, str] | None:
    """Söylenen ad → (Başlat'taki ad, AppID). Emin değilse None (yanlış uygulama açmaktansa)."""
    apps = start_apps()
    if not apps:
        return None
    for c in _candidates(spoken):
        c = ALIASES.get(c, c)
        if c in apps:
            return c, apps[c]
        if c in _GENEL_SOZ:
            continue
        # "spotify" → "spotify", "steam" → "steam"; tek aday başlayan varsa
        starts = [n for n in apps if n.startswith(c + " ") or n == c]
        if len(starts) == 1:
            return starts[0], apps[starts[0]]
        words = [n for n in apps if re.search(rf"\b{re.escape(c)}\b", n)]
        if len(words) == 1 and len(c) >= 4:
            return words[0], apps[words[0]]
    return None


@real_effect(None)
def open_app(spoken: str, focus: bool = True) -> str | None:
    """Açılan uygulamanın adı; bulunamazsa None. focus: penceresi gelince öne getir (servis arka planda
    çalıştığı için Windows yeni pencereyi kendiliğinden öne almıyor)."""
    hit = resolve(spoken)
    if not hit:
        return None
    name, app_id = hit
    before = {h for h, _t, _e in _windows()} if focus else set()
    kapaliydi = focus and not _close_targets(spoken)[1]  # açık penceresi varsa "geri al" onları da kapatmasın
    try:
        os.startfile(f"shell:AppsFolder\\{app_id}")  # noqa: S606
    except OSError as e:
        log.warning("%s açılamadı: %s", name, e)
        return None
    log.info("Uygulama açıldı: %s", name)
    if focus:
        geri.kaydet("Açık olan başka pencereleri de kapatmamak için bunu" if not kapaliydi else "uygulama", f"{spoken} kapat" if kapaliydi else None)
    if focus:
        focus_app(name, before)
    return display(name)


def _matches(name: str, title: str, exe: str) -> bool:
    t, stem = norm(title), exe.removesuffix(".exe")
    return bool(name) and (t == name or t.endswith(" " + name) or stem == name.replace(" ", "")
                           or (name == "google chrome" and stem == "chrome"))


def focus_app(name: str, before: set[int] | None = None, timeout: float = 8) -> bool:
    """Uygulamanın penceresini (yeni açılanı önce) bekleyip öne getirir."""
    from jarvis.agent import winio

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        wins = _windows()
        new = [h for h, t, e in wins if before is not None and h not in before and e not in NEVER_CLOSE]
        same = [h for h, t, e in wins if _matches(name, t, e)]
        target = next((h for h in new if h in same), None) or (same[0] if same else None)
        if target is None and new and time.monotonic() > deadline - timeout / 2:
            target = new[0]
        if target and winio.bring_to_front(target):
            return True
        time.sleep(0.2)
    return False


def _windows() -> list[tuple[int, str, str]]:
    """Görünür, başlıklı üst düzey pencereler: (hwnd, başlık, exe)."""
    import ctypes
    from ctypes import wintypes

    from jarvis.modules import pc

    user32 = ctypes.windll.user32
    dwm = ctypes.WinDLL("dwmapi")
    found: list[tuple[int, str, str]] = []
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _lp):
        n = user32.GetWindowTextLengthW(hwnd)
        gizli = wintypes.DWORD()  # askıdaki Mağaza uygulamasının görünmeyen penceresi (25 Ara: Hesap Makinesi öne gelmiyordu)
        dwm.DwmGetWindowAttribute(wintypes.HWND(hwnd), 14, ctypes.byref(gizli), 4)
        if gizli.value:
            return True
        if user32.IsWindowVisible(hwnd) and n > 0 and not user32.GetWindowLongW(hwnd, -20) & 0x80:
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            found.append((hwnd, buf.value, pc._exe_of(hwnd)))
        return True

    user32.EnumWindows(proc(cb), 0)
    return found


@real_effect(("", []))
def _close_targets(spoken: str) -> tuple[str, list]:
    hit = resolve(spoken)
    names = {hit[0]} if hit else set()
    names |= {ALIASES.get(c, c) for c in _candidates(spoken)}
    wins = []
    for hwnd, title, exe in _windows():
        if exe in NEVER_CLOSE or title == "Jarvis":  # "Jarvis" = HUD penceresi (Edge --app); asla kapanmaz
            continue
        if any(_matches(n, title, exe) for n in names):
            wins.append(hwnd)
    return (display(hit[0]) if hit else norm(spoken)), wins


def count_windows(spoken: str) -> tuple[str, int] | None:
    """(Görünen ad, eşleşen pencere sayısı); hiç yoksa None. Kapatmadan önce sormak için."""
    shown, wins = _close_targets(spoken)
    return (shown, len(wins)) if wins else None


def close_app(spoken: str) -> tuple[str, int] | None:
    """Adı pencere başlığının sonunda ("… - Not Defteri") ya da exe adında geçen pencereleri kapatır.
    (Görünen ad, kapatılan pencere sayısı); eşleşen pencere yoksa None."""
    import ctypes

    shown, wins = _close_targets(spoken)
    if not wins:
        return None
    for hwnd in wins:
        ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
    log.info("Kapatılan pencere: %d (%s)", len(wins), shown)
    geri.kaydet("uygulama", f"{spoken} aç")
    return shown, len(wins)
