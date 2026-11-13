"""Dinlenecek adresi belirler. Servis sadece Tailscale IP'sini dinler (brief §7, §8)."""

from __future__ import annotations

import ipaddress
import shutil
import socket
import subprocess
from pathlib import Path

# Tailscale adresleri bu aralıktan verilir (CGNAT bloğu).
TAILSCALE_NET = ipaddress.ip_network("100.64.0.0/10")
_FORBIDDEN = {"0.0.0.0", "::", ""}


class BindError(RuntimeError):
    pass


def _tailscale_cli() -> str | None:
    found = shutil.which("tailscale")
    if found:
        return found
    default = Path(r"C:\Program Files\Tailscale\tailscale.exe")
    return str(default) if default.is_file() else None


def tailscale_ipv4() -> str | None:
    cli = _tailscale_cli()
    if cli:
        try:
            out = subprocess.run([cli, "ip", "-4"], capture_output=True, text=True, timeout=10,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            for line in out.stdout.split():
                if _is_tailscale(line):
                    return line.strip()
        except (OSError, subprocess.TimeoutExpired):
            pass
    # Yedek: bilgisayarın kendi adreslerinde 100.64.0.0/10 aralığını ara.
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if _is_tailscale(ip):
                return ip
    except OSError:
        pass
    return None


def _is_tailscale(ip: str) -> bool:
    try:
        return ipaddress.ip_address(ip) in TAILSCALE_NET
    except ValueError:
        return False


def resolve_host(configured: str) -> str:
    host = configured.strip()
    if host in _FORBIDDEN:
        raise BindError("Güvenlik: 0.0.0.0 / tüm arayüzler dinlenmez. host = \"tailscale\" kullan.")
    if host == "tailscale":
        ip = tailscale_ipv4()
        if not ip:
            raise BindError(
                "Tailscale IP'si bulunamadı. Tailscale kurulu ve bağlı mı?\n"
                "Sadece bu PC'den test etmek için: jarvis-server --host 127.0.0.1"
            )
        return ip
    return host
