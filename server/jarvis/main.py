"""PC servisini başlatır.

    uv run jarvis-server                  # Tailscale IP'sinde (varsayılan)
    uv run jarvis-server --host 127.0.0.1 # sadece bu PC'den test
"""

from __future__ import annotations

import argparse
import sys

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
    args = parser.parse_args()

    try:
        host = resolve_host(args.host)
    except BindError as e:
        print(f"HATA: {e}", file=sys.stderr)
        return 2

    print(f"Jarvis dinliyor: http://{host}:{args.port}/")
    uvicorn.run("jarvis.api.app:app", host=host, port=args.port, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
