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

log = logging.getLogger("jarvis.duzen")
KV = "duzen_son"
AYNI = "Aynı Dosyalar"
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


def plan(k: Path, simdi: float | None = None) -> list[tuple[Path, str]]:
    """[(dosya, hedef klasör adı)]. Kopyalarda en eski olan yerinde (kendi türünde) kalır."""
    simdi = simdi or time.time()
    v: list[tuple[Path, os.stat_result]] = []
    with os.scandir(k) as it:
        for e in it:
            if e.is_file(follow_symlinks=False) and not dosya._gizli_klasor(e) and not e.name.lower().endswith(dosya._YARIM):
                s = e.stat()
                if simdi - max(s.st_mtime, getattr(s, "st_birthtime", s.st_ctime)) > TAZE:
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
    return [(p, AYNI if p in ayni else _KLASOR[p.suffix.lower()]) for p, _ in v if p in ayni or p.suffix.lower() in _KLASOR]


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
            (k / h).mkdir(exist_ok=True)
            hedef = _bos_ad(k / h / p.name)
            p.rename(hedef)  # aynı disk: ya olur ya olmaz, yarım kopya kalmaz
            yapilan.append([str(p), str(hedef)])
        except OSError as e:
            log.info("Taşınamadı: %s", type(e).__name__)
    if yapilan:
        kv_set(KV, json.dumps(yapilan, ensure_ascii=False))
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
            if y.is_file() and not e.exists():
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
