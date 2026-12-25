"""İndirilenler'i düzenleme (24 Ara): üst düzeydeki dosyalar türüne göre klasöre, birebir aynı kopyalar "Aynı Dosyalar"a taşınır.

HİÇBİR ŞEY SİLİNMEZ. Önce özet gösterilir, onayla taşınır; son taşıma "indirilenleri geri al" ile yerine döner. Klasörlere dokunulmaz.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from pathlib import Path

from jarvis.modules import dosya
from jarvis.testguard import real_effect
from jarvis.modules import geri as geri_al

log = logging.getLogger("jarvis.duzen")
KV = "duzen_son"
AYNI, DIGER = "Aynı Dosyalar", "Diğer"
TAZE = 3600  # son bir saatte inen dosya hâlâ kullanılıyor olabilir

TUR = {
    "Belgeler": ".pdf .doc .docx .txt .md .rtf .odt .epub .xls .xlsx .csv .ppt .pptx",
    "Resimler": ".jpg .jpeg .png .gif .webp .bmp .svg .heic .psd .ico .avif",
    "Videolar": ".mp4 .mkv .mov .avi .webm",
    "Sesler": ".mp3 .wav .m4a .ogg .flac .aac",
    "Arşivler": ".zip .rar .7z .tar .gz",
    "Kurulumlar": ".exe .msi .apk .msix .appx .iso .jar",
}
_KLASOR = {u: k for k, v in TUR.items() for u in v.split()}


def kok() -> Path | None:
    return next((p for ad, p in dosya.kokler() if ad == "İndirilenler"), None)


def _ozet(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def plan(k: Path, simdi: float | None = None, hepsi: bool = False) -> list[tuple[Path, str]]:
    """[(dosya, hedef klasör adı)]. Kopyalarda en eski olan yerinde (kendi türünde) kalır.
    hepsi: Deniz "hepsini klasörle" dedi; yeni inenler de, türü tanınmayanlar da ("Diğer") taşınır."""
    simdi = simdi or time.time()
    v: list[tuple[Path, os.stat_result]] = []
    with os.scandir(k) as it:
        for e in it:
            if e.is_file(follow_symlinks=False) and not dosya._gizli_klasor(e) and not e.name.lower().endswith(dosya._YARIM):
                s = e.stat()
                if hepsi or simdi - max(s.st_mtime, getattr(s, "st_birthtime", s.st_ctime)) > TAZE:
                    v.append((Path(e.path), s))
    boylar: dict[int, list] = {}
    for p, s in v:
        if s.st_size:
            boylar.setdefault(s.st_size, []).append((p, s))
    ayni: set[Path] = set()
    for grup in boylar.values():
        if len(grup) < 2:
            continue
        gorulen: set[str] = set()
        for p, _ in sorted(grup, key=lambda x: (x[1].st_mtime, len(x[0].name), x[0].name)):
            try:
                h = _ozet(p)
            except OSError:
                continue
            if h in gorulen:
                ayni.add(p)
            gorulen.add(h)
    return [(p, AYNI if p in ayni else _KLASOR.get(p.suffix.lower(), DIGER)) for p, _ in v
            if p in ayni or hepsi or p.suffix.lower() in _KLASOR]


def anlat(v: list[tuple[Path, str]]) -> tuple[str, str]:
    say: dict[str, list[str]] = {}
    for p, h in v:
        say.setdefault(h, []).append(p.name)
    s = ", ".join(f"{len(a)} dosya {h} klasörüne" for h, a in sorted(say.items(), key=lambda x: -len(x[1])))
    liste = "\n".join(f"**{h}** ({len(a)})\n" + "\n".join(f"- {n}" for n in a[:6]) + (f"\n- ve {len(a) - 6} dosya daha" if len(a) > 6 else "")
                      for h, a in say.items())
    return f"İndirilenler'de {s} taşıyacağım, hiçbir şey silmeyeceğim. Taşıyayım mı?", f"Taşınacaklar:\n{liste}\n\nHiçbir şey silinmez, \"indirilenleri geri al\" ile geri döner. Taşıyayım mı?"


def _bos_ad(hedef: Path) -> Path:
    p, i = hedef, 2
    while p.exists():
        p = hedef.with_name(f"{hedef.stem} ({i}){hedef.suffix}")
        i += 1
    return p


@real_effect(0)
def tasi(k: Path, v: list[tuple[Path, str]]) -> int:
    from jarvis.storage.db import kv_set

    yapilan = []
    for p, h in v:
        try:
            if (k / h) == p or (k / h).is_relative_to(p):
                continue  # klasör kendi içine taşınmaz
            (k / h).mkdir(exist_ok=True)
            hedef = _bos_ad(k / h / p.name)
            p.rename(hedef)  # aynı disk: ya olur ya olmaz, yarım kopya kalmaz
            yapilan.append([str(p), str(hedef)])
        except OSError as e:
            log.info("Taşınamadı: %s", type(e).__name__)
    if yapilan:
        kv_set(KV, json.dumps(yapilan, ensure_ascii=False))
        geri_al.kaydet("dosya taşıma", "taşımayı geri al")
    return len(yapilan)


@real_effect(None)
def geri() -> tuple[int, int] | None:
    """(dönen, dönemeyen); taşıma kaydı yoksa None."""
    from jarvis.storage.db import kv_get, kv_set

    v = json.loads(kv_get(KV) or "[]")
    if not v:
        return None
    n = 0
    for eski, yeni in v:
        e, y = Path(eski), Path(yeni)
        try:
            if y.exists() and not e.exists():
                y.rename(e)
                n += 1
        except OSError:
            pass
        try:
            y.parent.rmdir()  # yalnız boşsa silinir
        except OSError:
            pass
    kv_set(KV, None)
    return n, len(v) - n


# ── "Bunu ödevler klasörüne at": Dosya Gezgini'nde seçili dosyalar ──
_SECILI = r"""
$ErrorActionPreference='SilentlyContinue'; [Console]::OutputEncoding=[Text.Encoding]::UTF8
Add-Type -Namespace J -Name W -MemberDefinition '[DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow(); [DllImport("user32.dll")] public static extern IntPtr GetWindow(IntPtr h, uint c);'
$w=@{}; foreach($x in (New-Object -ComObject Shell.Application).Windows()){ $p=$x.Document.Folder.Self.Path; if($p -and (Test-Path -LiteralPath $p)){ $k=[string]$x.HWND; if(-not $w[$k]){$w[$k]=@()}; $w[$k]+=,$x } }
$h=[J.W]::GetForegroundWindow(); $n=0
while($h -ne [IntPtr]::Zero -and $n -lt 2000){ $l=$w[[string]$h.ToInt64()]
  if($l){ foreach($x in $l){ $s=@($x.Document.SelectedItems() | % { $_.Path }); if($s.Count){ $x.Document.Folder.Self.Path; $s; exit } } }
  $h=[J.W]::GetWindow($h,2); $n++ }
"""


@real_effect(None)
def secili() -> tuple[Path, list[Path]] | None:
    """(açık klasör, seçili öğeler): en öndeki, içinde seçim olan Dosya Gezgini penceresi. Yoksa None."""
    import subprocess

    try:
        r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _SECILI], capture_output=True, timeout=10,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        return None
    y = [Path(s) for s in r.stdout.decode("utf-8", "replace").lstrip("\ufeff").splitlines() if s.strip()]
    return (y[0], [p for p in y[1:] if p.parent == y[0]]) if len(y) > 1 else None


def klasor_bul(ad: str, acik: Path) -> Path:
    """Adı söylenen klasör: önce açık klasörün içinde, sonra İndirilenler/Masaüstü/Belgeler'de; yoksa açık klasörde yenisi."""
    from jarvis.router.intents import tr_lower

    kokler = dosya.kokler()
    for a, p in kokler:
        if tr_lower(a) == ad:
            return p
    for k in [acik, *(p for _, p in kokler)]:
        try:
            for e in os.scandir(k):
                if e.is_dir() and tr_lower(e.name) == ad:
                    return Path(e.path)
        except OSError:
            continue
    return acik / (ad[:1].replace("i", "İ").upper() + ad[1:])


def izinli(p: Path) -> bool:
    """Yalnız Deniz'in kendi klasörlerindeki dosyalar taşınır."""
    return any(p.is_relative_to(k) and p != k for _, k in dosya.kokler())
