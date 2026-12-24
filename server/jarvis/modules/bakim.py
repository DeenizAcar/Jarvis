"""PC bakımı: geçici dosyalar, açılışta açılan programlar, geri dönüşüm kutusu. 24 Ara.

Yalnız Deniz'in hesabı: HKLM ve yönetici işi yok. Açılış kaydı silinmez; Görev Yöneticisi gibi StartupApproved ile
kapatılıp açılır. Onay sorma router/ek_pc.py'de.
"""

from __future__ import annotations

import ctypes
import os
import re
import stat
import struct
import time
from pathlib import Path

from jarvis.testguard import real_effect

ESKI = 24 * 3600
KORUNAN = ("claude", "jarvis")  # bu adla başlayan her şeye dokunulmaz (çalışan oturumların dosyaları)


# ── Geçici dosyalar ──

def temp_koku() -> Path | None:
    """Yalnız kullanıcının TEMP'i (%LOCALAPPDATA%\\Temp); TEMP değişkeni Windows klasörünü gösteriyor olabilir."""
    yerel = os.environ.get("LOCALAPPDATA")
    p = Path(yerel) / "Temp" if yerel else None
    try:
        return p if p and p.is_dir() and not _baglanti(os.lstat(p)) else None
    except OSError:
        return None


def _baglanti(s: os.stat_result) -> bool:
    """Sembolik bağ ya da junction: izlenmez, silinmez."""
    return stat.S_ISLNK(s.st_mode) or bool(getattr(s, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _tara(klasor: str, sinir: float, dosyalar: list, klasorler: list) -> None:
    try:
        girdiler = list(os.scandir(klasor))
    except OSError:
        return
    for g in girdiler:
        if g.name.lower().startswith(KORUNAN):
            continue
        try:
            s = os.lstat(g.path)
        except OSError:
            continue
        if _baglanti(s):
            continue
        # Arşivden açılan dosya eski değiştirilme tarihini taşır: oluşturulma da eski olmalı
        eski = max(s.st_mtime, s.st_ctime) < sinir
        if stat.S_ISDIR(s.st_mode):
            _tara(g.path, sinir, dosyalar, klasorler)
            if eski:
                klasorler.append(g.path)  # içindekilerden sonra gelir
        elif eski:
            dosyalar.append((g.path, s.st_size))


def tara(kok: Path, simdi: float | None = None) -> tuple[list[tuple[str, int]], list[str]]:
    """(silinecek dosyalar ve boyları, boşalırsa silinecek klasörler). Hiçbir şey silmez."""
    dosyalar: list = []
    klasorler: list = []
    _tara(str(kok), (time.time() if simdi is None else simdi) - ESKI, dosyalar, klasorler)
    return dosyalar, klasorler


def _temizle(kok: Path, simdi: float | None = None) -> tuple[int, int, int]:
    """(silinen dosya, açılan bayt, kullanımda/izinsiz atlanan)."""
    dosyalar, klasorler = tara(kok, simdi)
    n = bayt = atlanan = 0
    for yol, boy in dosyalar:
        try:
            os.unlink(yol)
            n, bayt = n + 1, bayt + boy
        except OSError:
            atlanan += 1
    for yol in klasorler:
        try:
            os.rmdir(yol)  # yalnız boşsa
        except OSError:
            pass
    return n, bayt, atlanan


@real_effect((0, 0, 0))
def temizle() -> tuple[int, int, int]:
    kok = temp_koku()
    return _temizle(kok) if kok else (0, 0, 0)


def boyut(bayt: float) -> str:
    for birim, kat in (("GB", 1 << 30), ("MB", 1 << 20), ("KB", 1 << 10)):
        if bayt >= kat:
            return f"{bayt / kat:.1f}".replace(".", ",").removesuffix(",0") + f" {birim}"
    return f"{int(bayt)} bayt"


# ── Açılışta açılanlar ──

_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
_ONAYLI = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved"
_ADLAR = {"ut": "uTorrent", "riotclient": "Riot Client", "robloxplayerbeta": "Roblox", "lghub": "Logitech G Hub",
          "nefarius_virtualpad_updater": "VirtualPad güncelleyici", "gg.melty.desktop": "Melty",
          "epicgameslauncher": "Epic Games", "wirelessbattery": "BatteryHub", "onedrive": "OneDrive"}


def guzel_ad(ham: str) -> str:
    kok = ham.removesuffix(".lnk")
    if kok.lower().startswith("googleupdater"):
        return "Google güncelleyici"
    return _ADLAR.get(kok.lower(), kok)


def _baslangic_klasoru() -> Path:
    return Path(os.environ.get("APPDATA", "")) / r"Microsoft\Windows\Start Menu\Programs\Startup"


def _acik_mi(tur: str, ad: str) -> bool:
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"{_ONAYLI}\{tur}") as k:
            v = winreg.QueryValueEx(k, ad)[0]
    except OSError:
        return True  # kayıt yoksa açık
    return not (v and v[0] & 1)  # 02/06 açık, 03 kapalı


def girdiler() -> list[dict]:
    """[{tur: "Run"|"StartupFolder", ad, komut, acik}] — yalnız okur."""
    import winreg

    out = []
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN) as k:
            for i in range(winreg.QueryInfoKey(k)[1]):
                ad, deger, _ = winreg.EnumValue(k, i)
                out.append({"tur": "Run", "ad": ad, "komut": str(deger)})
    except OSError:
        pass
    try:
        out += [{"tur": "StartupFolder", "ad": p.name, "komut": str(p)}
                for p in _baslangic_klasoru().iterdir() if p.is_file() and p.name.lower() != "desktop.ini"]
    except OSError:
        pass
    for g in out:
        g["acik"] = _acik_mi(g["tur"], g["ad"])
    return out


def jarvis_mi(g: dict) -> bool:
    return bool(re.search(r"jarvis|ultron", f"{g['ad']} {g['komut']}", re.I))


def _sade(s: str) -> str:
    s = s.replace("I", "ı").replace("İ", "i").lower().translate(str.maketrans("çğıöşü", "cgiosu"))
    return re.sub(r"[^a-z0-9]", "", s)


def bul(soz: str) -> list[dict]:
    """Söylenen adla eşleşen açılış girdileri. "steami" (Steam'i) gibi ek alanlar da denenir."""
    q = _sade(soz)
    ekler = [q, *(q[: -len(e)] for e in ("yi", "yu", "i", "u") if q.endswith(e))]
    tumu = girdiler()
    for a in ekler:
        if not a:
            continue
        adlar = [(g, {_sade(guzel_ad(g["ad"])), _sade(g["ad"].removesuffix(".lnk"))}) for g in tumu]
        bulunan = [g for g, s in adlar if a in s] or [g for g, s in adlar if len(a) >= 3 and any(a in x for x in s)]
        if bulunan:
            return bulunan
    return []


@real_effect(True)
def acilis_yaz(tur: str, ad: str, ac: bool) -> bool:
    import winreg

    veri = bytes([2 if ac else 3, 0, 0, 0]) + struct.pack("<Q", 0 if ac else int((time.time() + 11644473600) * 10**7))
    try:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, rf"{_ONAYLI}\{tur}", 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, ad, 0, winreg.REG_BINARY, veri)
    except OSError:
        return False
    return True


# ── Geri dönüşüm kutusu ──

class _Cop(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint32), ("i64Size", ctypes.c_int64), ("i64NumItems", ctypes.c_int64)]


def cop_durumu() -> tuple[int, int] | None:
    """(öğe sayısı, bayt); okunamazsa None."""
    c = _Cop(cbSize=ctypes.sizeof(_Cop))
    if ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(c)) != 0:
        return None
    return c.i64NumItems, c.i64Size


@real_effect(True)
def cop_bosalt() -> bool:
    return ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 1 | 2 | 4) == 0  # onaysız, ilerlemesiz, sessiz
