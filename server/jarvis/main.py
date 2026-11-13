"""PC servisini başlatır.

    uv run jarvis-server                  # Tailscale IP'sinde (varsayılan)
    uv run jarvis-server --host 127.0.0.1 # sadece bu PC'den test
"""

from __future__ import annotations

import argparse
import logging
import socket
import sys
import time

import uvicorn

from jarvis.config import load_config
from jarvis.net import BindError, resolve_host


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    cfg = load_config()
    parser = argparse.ArgumentParser(prog="jarvis-server")
    parser.add_argument("--host", default=cfg.server.host,
                        help='"tailscale" (varsayılan) veya 127.0.0.1')
    parser.add_argument("--port", type=int, default=cfg.server.port)
    parser.add_argument("--wait-tailscale", action="store_true",
                        help="Tailscale IP'si hazır değilse hata verme, hazır olana kadar bekle "
                             "(PC açılışında otomatik başlatma için)")
    args = parser.parse_args()

    waited = 0
    while True:
        try:
            host = resolve_host(args.host)
            break
        except BindError as e:
            if not (args.wait_tailscale and args.host.strip() == "tailscale"):
                print(f"HATA: {e}", file=sys.stderr)
                return 2
            if waited % 60 == 0:
                print(f"Tailscale IP'si henüz hazır değil, bekleniyor… ({waited} sn)", flush=True)
            time.sleep(3)
            waited += 3

    # jarvis.* logları (ses, zamanlayıcı) da konsola/servis loguna düşsün; uvicorn kendi loglarını ayrı kurar.
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s:     %(name)s: %(message)s")
    logging.getLogger("jarvis").setLevel(logging.INFO)
    # Tailscale adresine ek olarak 127.0.0.1 de dinlenir: PC'deki HUD (/hud) oradan açılır, çünkü
    # tarayıcı mikrofonu sadece güvenli bağlamda (localhost) verir. 0.0.0.0 yine dinlenmez.
    hosts = [host] if host in ("127.0.0.1", "localhost") else [host, "127.0.0.1"]
    sockets = []
    try:
        for h in hosts:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.bind((h, args.port))
            sockets.append(s)
    except OSError as e:
        print(f"HATA: {h}:{args.port} dinlenemiyor: {e}", file=sys.stderr)
        return 3
    print("Jarvis dinliyor: " + ", ".join(f"http://{h}:{args.port}/" for h in hosts), flush=True)
    server = uvicorn.Server(uvicorn.Config("jarvis.api.app:app", log_level="info"))
    server.run(sockets=sockets)
    return 0 if server.started else 3


if __name__ == "__main__":
    raise SystemExit(main())
