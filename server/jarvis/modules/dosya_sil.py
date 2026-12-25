"""Dosyayı ADIYLA silme: Masaüstü, İndirilenler, Belgeler (yalnız en üst düzey) → Geri Dönüşüm Kutusu, "sildiğini geri getir".

25 Ara: ajan "Maskot Güncelle" kısayolunu silerken tahminî yere sağ tıkladı, başka dosyayı silecekti. Burada ekran yok: ad birebir ya da tek ve
çok yakın eşleşmeli; belirsizse hiçbir şey silinmez. Klasör yalnız birebir adla. Kalıcı silme YOK."""

from __future__ import annotations

import ctypes
import difflib
import json
import logging
import os
import subprocess
import time
from ctypes import wintypes
from pathlib import Path

from jarvis.modules import dosya
from jarvis.modules import geri as geri_al
from jarvis.testguard import real_effect

log = logging.getLogger("jarvis.dosya_sil")
KV = "dosya_silinen"
_GERI = r"""$ErrorActionPreference='Stop'; $s=New-Object -ComObject Shell.Application; $y=$env:JARVIS_YOL
$k=Split-Path $y; $a=Split-Path $y -Leaf; $b=[IO.Path]::GetFileNameWithoutExtension($y)
$i=$s.Namespace(10).Items() | Where-Object { $_.ExtendedProperty('System.Recycle.DeletedFrom') -eq $k -and ($_.Name -eq $a -or $_.Name -eq $b) } |
  Sort-Object { $_.ExtendedProperty('System.Recycle.DateDeleted') } -Descending | Select-Object -First 1
if($i){ $i.InvokeVerb('undelete'); for($n=0;$n -lt 30 -and -not (Test-Path -LiteralPath $y);$n++){ Start-Sleep -Milliseconds 100 } }"""


def _yerler(yer: str) -> list[Path]:
    out = [p for ad, p in dosya.kokler() if not yer or dosya._duz(ad).startswith(dosya._duz(yer)[:6])]
    ortak = Path(os.environ.get("PUBLIC", r"C:\Users\Public")) / "Desktop"
    if out and (not yer or dosya._duz(yer).startswith("masa")) and ortak.is_dir():
        out.append(ortak)
    return out


def _ad(s: str) -> str:
    return " ".join("".join(c if c.isalnum() else " " for c in dosya._duz(s)).split())


def bul(ad: str, yer: str = "", tur: str = "") -> tuple[Path | None, list[Path]]:
    """(silinecek, yakın olanlar). tur: "kısayol" | "klasör" | ""."""
    q = _ad(ad)
    if len(q) < 2:
        return None, []
    hepsi: list[tuple[float, Path]] = []
    for kok in _yerler(yer):
        for p in kok.iterdir():
            if p.name.startswith(("~$", ".")) or p.name.lower() in ("desktop.ini", "jarvis dersler"):
                continue
            if tur == "kısayol" and p.suffix.lower() not in (".lnk", ".url") or tur == "klasör" and not p.is_dir():
                continue
            adlar = {_ad(p.name), _ad(p.stem)}
            puan = 1.0 if q in adlar else max(difflib.SequenceMatcher(None, q, a).ratio() for a in adlar)
            if p.is_dir() and puan < 1:
                puan = min(puan, 0.8)
            hepsi.append((puan, p))
    hepsi.sort(key=lambda x: -x[0])
    yakin = [p for s, p in hepsi if s >= 0.6][:4]
    if not hepsi or hepsi[0][0] < 0.88:
        return None, yakin
    ikinci = hepsi[1][0] if len(hepsi) > 1 else 0
    if hepsi[0][0] - ikinci < 0.08:  # iki aday birbirine çok yakın
        return None, yakin
    return hepsi[0][1], yakin


class _Op(ctypes.Structure):
    _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", ctypes.c_void_p), ("pTo", ctypes.c_void_p),
                ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL), ("hNameMappings", ctypes.c_void_p),
                ("lpszProgressTitle", wintypes.LPCWSTR)]


@real_effect(False)
def _kutuya(yol: Path) -> bool:
    """Geri Dönüşüm Kutusu'na yollar. Kutuya sığmayacaksa Windows'un kalıcı silmesine izin verilmez (FOF_WANTNUKEWARNING)."""
    buf = ctypes.create_unicode_buffer(str(yol) + "\0")
    op = _Op(wFunc=3, pFrom=ctypes.cast(buf, ctypes.c_void_p).value, fFlags=0x40 | 0x10 | 0x4 | 0x400 | 0x4000)
    r = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    return r == 0 and not op.fAnyOperationsAborted and not yol.exists()


def sil(yol: str) -> str:
    from jarvis.storage.db import kv_set

    p = Path(yol)
    if not p.exists():
        return f"{p.name} artık orada değil."
    if not _kutuya(p):
        return f"{p.name} silinemedi; açık olabilir ya da yönetici izni istiyordur."
    kv_set(KV, json.dumps({"yol": str(p), "t": time.time()}))
    log.info("Geri Dönüşüm Kutusu'na: %s", p.name)
    geri_al.kaydet("dosya", "sildiğini geri getir")
    return f"Sildim: {p.stem if p.suffix.lower() in ('.lnk', '.url') else p.name}. Geri Dönüşüm Kutusu'nda, \"sildiğini geri getir\" dersen döner."


@real_effect(None)
def _geri(yol: str) -> None:
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", _GERI], env={**os.environ, "JARVIS_YOL": yol},
                   capture_output=True, timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def geri() -> str:
    from jarvis.storage.db import kv_get, kv_set

    d = json.loads(kv_get(KV) or "{}")
    if not d:
        return "Benim sildiğim bir dosya yok."
    p = Path(d["yol"])
    if p.exists():
        return f"{p.name} zaten yerinde."
    try:
        _geri(str(p))
    except (OSError, subprocess.TimeoutExpired):
        pass
    if not p.exists():
        return f"{p.name} geri getirilemedi; Geri Dönüşüm Kutusu'nda duruyor olmalı."
    kv_set(KV, None)
    return f"Geri getirdim: {p.name}."
