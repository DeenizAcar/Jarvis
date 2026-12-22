"""Öndeki pencerenin UI Automation özeti (scripts/uia-durum.ps1, görev boyunca açık kalan tek PowerShell süreci).

Dönen: {"window": {title, process, rect}, "focus": {name, type, password, rect}, "elements": [{type, name, password,
rect}]}. Şifre alanlarının değeri hiç okunmaz; sadece "şifre alanı mı" bilgisi.
"""

from __future__ import annotations

import json
import logging
import subprocess
import threading

from jarvis.config import SERVER_DIR

log = logging.getLogger("jarvis.agent")
SCRIPT = SERVER_DIR.parent / "scripts" / "uia-durum.ps1"


class Uia:
    def __init__(self) -> None:
        self.proc: subprocess.Popen | None = None
        self.lock = threading.Lock()

    def _start(self) -> None:
        self.proc = subprocess.Popen(
            ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), encoding="utf-8", errors="replace")

    def focus(self, timeout: float = 3.0) -> dict:
        """Sadece öndeki pencere + odaktaki öğe (öğe listesi yok, hızlı): klavye dizisinin adımları arasında."""
        return self.snapshot(timeout=timeout, cmd="focus")

    def snapshot(self, budget_ms: int = 2500, timeout: float = 8.0, cmd: str = "snap") -> dict:
        with self.lock:
            if self.proc is None or self.proc.poll() is not None:
                self._start()
            assert self.proc and self.proc.stdin and self.proc.stdout
            result: list[str] = []

            def read() -> None:
                result.append(self.proc.stdout.readline())  # type: ignore[union-attr]

            try:
                self.proc.stdin.write(f"{cmd} {budget_ms}\n")
                self.proc.stdin.flush()
            except OSError:
                self.close()
                return {}
            t = threading.Thread(target=read, daemon=True)
            t.start()
            t.join(timeout)
            if not result:
                log.warning("UIA özeti zaman aşımı; süreç yeniden başlatılacak")
                self.close()
                return {}
            try:
                d = json.loads(result[0] or "{}")
            except ValueError:
                return {}
            for k in ("elements",):
                if isinstance(d.get(k), dict):  # PowerShell tek elemanlı diziyi nesneye çevirir
                    d[k] = [d[k]]
            return d if isinstance(d, dict) else {}

    def close(self) -> None:
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.stdin.write("quit\n")  # type: ignore[union-attr]
                self.proc.stdin.flush()  # type: ignore[union-attr]
                self.proc.wait(2)
            except (OSError, subprocess.TimeoutExpired):
                self.proc.kill()
        self.proc = None
