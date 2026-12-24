"""Uygulama süresi: öndeki programın YALNIZ ADI (pencere başlığı asla okunmaz). 24 Ara.

5 sn'de bir örnek; 2 dk klavye/fare yoksa ya da ekran kilitliyse sayılmaz. Bellekte birikir, dakikada bir KV'ye yazılır,
30 gün saklanır. Oyunlar kurulum yolundan tanınır ve "*" ile işaretlenir; yol saklanmaz.
"""

from __future__ import annotations

import ctypes
import json
import logging
import re
import threading
import time
from ctypes import wintypes
from datetime import date, timedelta

from jarvis.testguard import real_effect

log = logging.getLogger("jarvis.sure")
KV, KAPALI = "sure", "sure_kapali"
ADIM, YAZMA, BOSTA, SAKLA = 5, 60, 120, 30

ADLAR = {
    "chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox", "brave": "Brave", "opera": "Opera", "discord": "Discord",
    "spotify": "Spotify", "steam": "Steam", "steamwebhelper": "Steam", "code": "VS Code", "explorer": "Dosya Gezgini",
    "windowsterminal": "Terminal", "claude": "Claude", "winword": "Word", "excel": "Excel", "powerpnt": "PowerPoint",
    "vlc": "VLC", "obs64": "OBS", "telegram": "Telegram", "whatsapp": "WhatsApp", "notepad": "Not Defteri",
    "devenv": "Visual Studio", "pycharm64": "PyCharm", "idea64": "IntelliJ", "studio64": "Android Studio",
    "applicationframehost": "Windows uygulaması", "pythonw": "Python", "python": "Python",
}
# Ön planda sayılmayanlar: kilit/oturum ekranı
_YOKSAY = {"lockapp", "logonui"}
_OYUN = [re.compile(p, re.I) for p in (r"\\steamapps\\common\\([^\\]+)\\", r"\\Epic Games\\(?!Launcher\\)([^\\]+)\\",
                                       r"\\Riot Games\\(?!Riot Client\\)([^\\]+)\\", r"\\XboxGames\\([^\\]+)\\")]
_OYUN_DEGIL = {"wallpaper_engine", "steamworks shared"}

_kilit = threading.RLock()
_birikim: dict[str, dict[str, float]] = {}  # gün → ad → sn, henüz yazılmamış
_is = None


def program(yol: str) -> str | None:
    """Tam yoldan saklanacak ad: oyun "*Ad", diğerleri exe adı. Sayılmayacaksa None."""
    for p in _OYUN:
        m = p.search(yol)
        if m and m.group(1).lower() not in _OYUN_DEGIL:
            return "*" + m.group(1)
    if re.search(r"\\Roblox\\Versions\\.*RobloxPlayer", yol, re.I):
        return "*Roblox"
    exe = yol.rsplit("\\", 1)[-1].lower().removesuffix(".exe")
    if exe == "javaw" and "minecraft" in yol.lower():
        return "*Minecraft"
    return None if not exe or exe in _YOKSAY else exe


def guzel(ad: str) -> str:
    return ad[1:] if ad.startswith("*") else ADLAR.get(ad, ad[:1].upper() + ad[1:])


def ondeki() -> str | None:
    """Öndeki pencerenin programının tam yolu. Başlık okunmaz."""
    u, k = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    u.GetForegroundWindow.restype = wintypes.HWND
    u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    k.OpenProcess.restype = wintypes.HANDLE
    k.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                             ctypes.POINTER(wintypes.DWORD)]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    pid = wintypes.DWORD()
    u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(pid))
    h = k.OpenProcess(0x1000, False, pid.value) if pid.value else None  # QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        buf, n = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        return buf.value if k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else None
    finally:
        k.CloseHandle(h)


def bosta() -> bool:
    from jarvis.modules import pc, pc_voice

    return pc.idle_seconds() > BOSTA or not pc_voice.session_unlocked()


def acik() -> bool:
    from jarvis.storage.db import kv_get

    return kv_get(KAPALI) != "1"


def ayarla(ac: bool) -> None:
    from jarvis.storage.db import kv_set

    if not ac:
        yaz()
    kv_set(KAPALI, None if ac else "1")


def ornek(saniye: float = ADIM, bugun: date | None = None) -> None:
    if not acik() or bosta():
        return
    yol = ondeki()
    ad = program(yol) if yol else None
    if ad:
        with _kilit:
            gun = _birikim.setdefault((bugun or date.today()).isoformat(), {})
            gun[ad] = gun.get(ad, 0) + saniye


def _oku() -> dict:
    from jarvis.storage.db import kv_get

    try:
        d = json.loads(kv_get(KV) or "{}")
    except ValueError:
        d = {}
    return d if isinstance(d, dict) else {}


def yaz(bugun: date | None = None) -> None:
    from jarvis.storage.db import kv_set

    with _kilit:
        if not _birikim:
            return
        d = _oku()
        for gun, adlar in _birikim.items():
            for ad, sn in adlar.items():
                d.setdefault(gun, {})[ad] = d.get(gun, {}).get(ad, 0) + sn
        sinir = ((bugun or date.today()) - timedelta(days=SAKLA - 1)).isoformat()
        kv_set(KV, json.dumps({g: v for g, v in d.items() if g >= sinir}, ensure_ascii=False))
        _birikim.clear()


def toplam(bas: date, son: date) -> dict[str, float]:
    """[bas, son] arası ad → saniye."""
    with _kilit:
        yaz()
        out: dict[str, float] = {}
        for gun, adlar in _oku().items():
            if bas.isoformat() <= gun <= son.isoformat():
                for ad, sn in adlar.items():
                    out[ad] = out.get(ad, 0) + sn
        return out


def sil() -> None:
    from jarvis.storage.db import kv_set

    with _kilit:
        _birikim.clear()
        kv_set(KV, None)


def metin(sn: float) -> str:
    dk = int(sn // 60)
    if dk < 1:
        return "1 dakikadan az"
    s, dk = divmod(dk, 60)
    return " ".join(p for p in (f"{s} saat" if s else "", f"{dk} dakika" if dk else "") if p)


def _dongu() -> None:
    son_yazma = time.monotonic()
    while True:
        time.sleep(ADIM)
        try:
            ornek()
            if time.monotonic() - son_yazma >= YAZMA:
                son_yazma = time.monotonic()
                yaz()
        except Exception:  # ölçüm servisi asla düşürmez
            log.exception("süre örneği alınamadı")


@real_effect(None)
def baslat() -> None:
    global _is
    if _is is None:
        _is = threading.Thread(target=_dongu, daemon=True, name="sure")
        _is.start()


def bugun_ozet(n: int = 4) -> list[tuple[str, str]]:
    """HUD kartı: bugün en çok kullanılan programlar, kısa süreyle ("3 sa 12 dk")."""
    t = sorted(toplam(date.today(), date.today()).items(), key=lambda x: -x[1])[:n]
    return [(ad, metin(sn).replace("saat", "sa").replace("dakika", "dk")) for ad, sn in t if sn >= 60]
