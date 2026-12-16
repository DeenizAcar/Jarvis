"""Control Center 3.0 (Clevo) güç profili: Performance / Entertainment / Quiet.

Uygulamanın API'si yok; `scripts/control-center-profil.ps1` tepsi menüsünü Deniz'in elle yaptığı gibi
tıklar (ayrıntı betiğin başında). Fan eğrisine dokunulmaz. Oturum kilitliyken çalışmaz.
Betik fareyi ~1 sn kullanır; aynı anda iki kez çalışmasın diye kilitlidir.
"""

from __future__ import annotations

from jarvis.testguard import real_effect
import logging
import subprocess
import threading

from jarvis.config import SERVER_DIR, load_config

log = logging.getLogger("jarvis.control_center")
SCRIPT = SERVER_DIR.parent / "scripts" / "control-center-profil.ps1"
PROFILES = ("performance", "entertainment", "quiet")
_lock = threading.Lock()
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


@real_effect("ERR test modu")
def _run(arg: str) -> str:
    with _lock:
        try:
            r = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT), arg],
                capture_output=True, timeout=30, creationflags=_NO_WINDOW)
        except (OSError, subprocess.TimeoutExpired) as e:
            return f"ERR {e}"
    out = r.stdout.decode("utf-8", "replace").strip().splitlines()
    return out[-1] if out else f"ERR çıktı yok (kod {r.returncode})"


def current() -> str | None:
    out = _run("durum")
    return out.split()[1] if out.startswith("CURRENT ") else None


def set_profile(name: str) -> bool:
    if name not in PROFILES:
        log.warning("Bilinmeyen profil: %s", name)
        return False
    if not load_config().pc.control_center:
        return False
    out = _run(name)
    ok = out.startswith(("OK ", "ALREADY "))
    (log.info if ok else log.warning)("Control Center profili %s: %s", name, out)
    return ok
