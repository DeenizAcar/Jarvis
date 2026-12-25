"""Deneme kaydı (25 Ara, Deniz istedi): neden duymadığımı bulmak için kulağın aldığı her parçanın sesi ve ne duyulduğu.

Yalnız Deniz "deneme kaydını başlat" deyince çalışır, 20 dakikada kendiliğinden biter; `DATA_DIR/deneme`de kalır (git'e girmez), bir haftada silinir.
Hiçbir şey kendiliğinden bir yere gönderilmez. Görüşme sürerken (Discord…) yazılmaz: karşıdaki kişi buna izin vermedi."""

from __future__ import annotations

import json
import logging
import shutil
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

log = logging.getLogger("jarvis.deneme")
SURE, GUN, EN_COK = 20 * 60, 7, 600
_son, _say, _kilit = 0.0, 0, threading.Lock()


def klasor() -> Path:
    from jarvis.config import DATA_DIR

    return DATA_DIR / "deneme"


def acik() -> bool:
    return time.monotonic() < _son


def baslat() -> str:
    global _son, _say
    eskiyi_sil()
    klasor().mkdir(parents=True, exist_ok=True)
    _son, _say = time.monotonic() + SURE, 0
    log.info("Deneme kaydı başladı")
    return "Deneme kaydı başladı, yirmi dakika sürer. Odada konuşulanlar da kaydolur; bitince deneme kaydını bitir de."


def bitir() -> str:
    global _son
    vardi, _son = acik(), 0.0
    return f"Deneme kaydını bitirdim, {_say} parça var." if vardi else "Deneme kaydı açık değil."


def yaz(wav: bytes, **bilgi) -> None:
    """Hatası dinlemeyi bozmaz."""
    global _say
    if not acik() or _say >= EN_COK:
        return
    from jarvis.voice import gorusme

    try:
        if gorusme.var():
            return
        with _kilit:
            _say += 1
            ad = f"{datetime.now():%Y%m%d-%H%M%S}-{_say:03}.wav"
            (klasor() / ad).write_bytes(wav)
            with open(klasor() / "kayit.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({"dosya": ad, **bilgi}, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001
        log.exception("Deneme kaydı yazılamadı")


def var() -> int:
    return len(list(klasor().glob("*.wav"))) if klasor().is_dir() else 0


def sil() -> str:
    global _son
    _son = 0.0
    n = var()
    if klasor().is_dir():
        shutil.rmtree(klasor(), ignore_errors=True)
    return f"{n} deneme kaydını sildim." if n else "Deneme kaydı yok."


def eskiyi_sil(simdi: datetime | None = None) -> None:
    sinir = f"{(simdi or datetime.now()) - timedelta(days=GUN):%Y%m%d}"
    k = klasor()
    if not k.is_dir():
        return
    with _kilit:
        for p in k.glob("*.wav"):
            if p.name[:8] < sinir:
                p.unlink(missing_ok=True)
        j = k / "kayit.jsonl"
        if j.exists():
            v = j.read_text("utf-8").splitlines(True)
            y = [s for s in v if s[11:19] >= sinir]  # {"dosya": "YYYYMMDD…
            if len(y) != len(v):
                j.write_text("".join(y), "utf-8")
