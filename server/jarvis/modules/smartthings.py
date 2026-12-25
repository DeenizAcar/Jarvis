"""Oda ışığı: SmartThings Windows uygulaması üzerinden (`scripts/smartthings-isik.ps1`, API/token yok).

Betik "Işıklar" özet penceresindeki parlaklık çubuğuna tıklar (fare ~1 sn), okunan değere göre düzeltir.
Konumdaki tüm ışıkları etkiler. Oturum kilitliyken çalışmaz.
"""

from __future__ import annotations

from jarvis.testguard import real_effect
import logging
import subprocess
import threading
import time

from jarvis.config import SERVER_DIR
from jarvis.modules import geri

log = logging.getLogger("jarvis.smartthings")
SCRIPT = SERVER_DIR.parent / "scripts" / "smartthings-isik.ps1"
_lock = threading.Lock()
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


@real_effect("ERR test modu")
def _run(arg: str) -> str:
    with _lock:
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                                "-File", str(SCRIPT), arg], capture_output=True, timeout=60, creationflags=_NO_WINDOW)
        except (OSError, subprocess.TimeoutExpired) as e:
            return f"ERR {e}"
    out = r.stdout.decode("utf-8", "replace").strip().splitlines()
    return out[-1] if out else f"ERR çıktı yok (kod {r.returncode})"


mesgul = False  # fare kullanımdaydı, ışığa dokunulmadı
cevrimdisi = False  # son denemede lamba SmartThings'e bağlı değildi (düğmeden/prizden kapalı, internet yok)
YOK = "Işığa ulaşamıyorum, SmartThings'te çevrimdışı görünüyor. Düğmesinden ya da prizinden kapatılmış olabilir."


def level() -> int | None:
    global cevrimdisi
    out = _run("durum")
    cevrimdisi = out == "ERR cevrimdisi"
    return int(out.split()[1]) if out.startswith("LEVEL ") else None


last_level: int | None = None  # son set_level'den sonra okunan gerçek seviye (okunamadıysa None)


def set_level(percent: int) -> bool:
    """Betik çalıştı VE okunan seviye hedefe yakınsa True. 16 Ara: betik "OK 10" dediğinde (hedef 50)
    Jarvis "Işık yüzde 50" diyordu; gerçek seviye `last_level`'da."""
    global last_level, cevrimdisi, mesgul
    percent = max(0, min(100, percent))
    out = _run(str(percent))
    if out == "ERR mesgul":  # Deniz o an fareyi oynatıyordu ya da pencere kapanmıştı: tıklanmadı, bir kez daha
        time.sleep(1.5)
        out = _run(str(percent))
    last_level, cevrimdisi, mesgul = None, out == "ERR cevrimdisi", out == "ERR mesgul"
    ok = out.startswith("OK ")
    if ok:
        try:
            read = int(out.split()[1])
        except (IndexError, ValueError):
            read = -1
        if read >= 0:
            last_level = read
            ok = abs(read - percent) <= 4
        p = out.split()
        if len(p) > 2 and p[2].isdigit() and int(p[2]) != read:
            geri.kaydet("ışık", f"ışığı yüzde {p[2]} yap" if int(p[2]) else "ışığı kapat")
    (log.info if ok else log.warning)("Işık %%%d: %s", percent, out)
    return ok
