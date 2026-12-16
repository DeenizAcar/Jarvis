"""Oda ışığı: SmartThings Windows uygulaması üzerinden (`scripts/smartthings-isik.ps1`, API/token yok).

Betik "Işıklar" özet penceresindeki parlaklık çubuğuna tıklar (fare ~1 sn), okunan değere göre düzeltir.
Konumdaki tüm ışıkları etkiler. Oturum kilitliyken çalışmaz.
"""

from __future__ import annotations

from jarvis.testguard import real_effect
import logging
import subprocess
import threading

from jarvis.config import SERVER_DIR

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


def level() -> int | None:
    out = _run("durum")
    return int(out.split()[1]) if out.startswith("LEVEL ") else None


last_level: int | None = None  # son set_level'den sonra okunan gerçek seviye (okunamadıysa None)


def set_level(percent: int) -> bool:
    """Betik çalıştı VE okunan seviye hedefe yakınsa True. 16 Ara: betik "OK 10" dediğinde (hedef 50)
    Jarvis "Işık yüzde 50" diyordu; gerçek seviye `last_level`'da."""
    global last_level
    percent = max(0, min(100, percent))
    out = _run(str(percent))
    last_level = None
    ok = out.startswith("OK ")
    if ok:
        try:
            read = int(out.split()[1])
        except (IndexError, ValueError):
            read = -1
        if read >= 0:
            last_level = read
            ok = abs(read - percent) <= 4
    (log.info if ok else log.warning)("Işık %%%d: %s", percent, out)
    return ok
