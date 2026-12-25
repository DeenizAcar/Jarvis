"""Deniz şu an başkasıyla sesli konuşuyor mu? (Discord, Zoom, WhatsApp, oyun içi sohbet…)

Windows her programın mikrofonu en son ne zaman bıraktığını kayıt defterinde tutar; bırakma zamanı 0 = şu an kullanıyor.
Yalnız program adı okunur, ses dinlenmez. Görüşmedeyken Jarvis'e yalnız adıyla BAŞLAYAN cümle söylenmiş sayılır (wake.py)."""

from __future__ import annotations

import ctypes
import time
from ctypes import wintypes

from jarvis.testguard import real_effect

_KOK = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"
# Görüşme sayılmayanlar: HUD'un tarayıcısı, Jarvis'in kendisi, Wispr, ses sürücüleri, kayıt programları
_DEGIL = ("chrome.exe", "msedge.exe", "msedgewebview2.exe", "python", "jarvis", "wispr", "quantum", "nvidia", "rundll32", "svchost", "obs64",
          "steam.exe", "steamwebhelper", "windowscamera", "immersivecontrolpanel", "soundrecorder", "code.exe", "claude")
_PAKET = {"whatsapp": "WhatsApp.exe", "teams": "ms-teams.exe", "skype": "Skype.exe", "discord": "Discord.exe"}
_son: tuple[float, str] = (-1e9, "")


def kullanan(simdi: float | None = None) -> str:
    """Mikrofonu kullanan görüşme programının adı; yoksa ""."""
    global _son
    t = time.monotonic() if simdi is None else simdi
    if t - _son[0] > 1.5:
        _son = (t, _bak())
    return _son[1]


def var() -> bool:
    return bool(kullanan())


@real_effect("")
def _bak() -> str:
    calisan = None
    for ad, bitis in _kayitlar():
        k = ad.lower()
        if bitis or any(x in k for x in _DEGIL):
            continue
        exe = ad.rsplit("#", 1)[-1] if "#" in ad else next((v for p, v in _PAKET.items() if p in k), "")
        if not exe:
            continue
        calisan = _calisan() if calisan is None else calisan
        if exe.lower() in calisan:  # program çöktüyse kayıt 0'da kalır
            return exe.removesuffix(".exe")
    return ""


def _kayitlar() -> list[tuple[str, int]]:
    import winreg

    out: list[tuple[str, int]] = []
    for yol in (_KOK, _KOK + r"\NonPackaged"):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, yol) as h:
                for i in range(winreg.QueryInfoKey(h)[0]):
                    ad = winreg.EnumKey(h, i)
                    try:
                        with winreg.OpenKey(h, ad) as a:
                            if winreg.QueryValueEx(a, "LastUsedTimeStart")[0]:
                                out.append((ad, int(winreg.QueryValueEx(a, "LastUsedTimeStop")[0])))
                    except OSError:
                        continue
        except OSError:
            continue
    return out


class _Surec(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                ("szExeFile", wintypes.WCHAR * 260)]


def _calisan() -> set[str]:
    return {ad for _, ad in surecler()}


def surecler() -> list[tuple[int, str]]:
    """(pid, küçük harfli exe adı)"""
    k = ctypes.WinDLL("kernel32")
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Surec)]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    h = k.CreateToolhelp32Snapshot(2, 0)
    p, out = _Surec(), []
    p.dwSize = ctypes.sizeof(_Surec)
    try:
        ok = k.Process32FirstW(h, ctypes.byref(p))
        while ok:
            out.append((p.th32ProcessID, p.szExeFile.lower()))
            ok = k.Process32NextW(h, ctypes.byref(p))
    finally:
        k.CloseHandle(h)
    return out
