"""PC servisini başlatır.

    uv run jarvis-server                  # Tailscale IP'sinde (varsayılan)
    uv run jarvis-server --host 127.0.0.1 # sadece bu PC'den test
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import socket
import sys

# numpy'den önce: OpenBLAS iş parçacığı başına tampon ayırıyor (~0,5 GB). Jarvis BLAS çağırmaz; alt süreçlere de geçer.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import uvicorn

from jarvis.config import load_config
from jarvis.net import BindError, resolve_host


class _Server(uvicorn.Server):
    """Tailscale açılışta geç gelirse (bir kez 4 dk sürdü) HUD ve sesli komutlar onu beklemez: 127.0.0.1 hemen
    dinlenir, Tailscale adresi hazır olunca aynı sunucuya eklenir."""

    late: tuple[str, int] | None = None

    async def startup(self, sockets=None) -> None:
        await super().startup(sockets=sockets)
        if self.late and not self.should_exit:
            self._late_task = asyncio.create_task(self._bind_late(*self.late))

    async def _bind_late(self, want: str, port: int) -> None:
        waited = 0
        while not self.should_exit:
            try:
                host = await asyncio.to_thread(resolve_host, want)
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.bind((host, port))
            except (BindError, OSError) as e:
                if waited % 60 == 0:
                    print(f"Tailscale bekleniyor… ({waited} sn) {type(e).__name__}", flush=True)
                await asyncio.sleep(3)
                waited += 3
                continue
            cfg = self.config

            def protocol() -> asyncio.Protocol:
                return cfg.http_protocol_class(config=cfg, server_state=self.server_state,
                                               app_state=self.lifespan.state)

            srv = await asyncio.get_running_loop().create_server(protocol, sock=sock, backlog=cfg.backlog)
            self.servers.append(srv)  # kapanışta uvicorn bunu da kapatır
            print(f"Tailscale hazır, telefon bağlanabilir: http://{host}:{port}/ ({waited} sn sonra)", flush=True)
            return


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

    from jarvis.prio import normal_priority

    normal_priority()  # Görev Zamanlayıcı düşük öncelikle başlatıyor (prio.py)
    want = args.host.strip()
    host: str | None = None
    try:
        host = resolve_host(want)
    except BindError as e:
        if not (args.wait_tailscale and want == "tailscale"):
            print(f"HATA: {e}", file=sys.stderr)
            return 2
        print("Tailscale IP'si henüz hazır değil: şimdilik sadece bu PC'den (HUD) çalışıyorum.", flush=True)

    # jarvis.* logları (ses, zamanlayıcı) da konsola/servis loguna düşsün; uvicorn kendi loglarını ayrı kurar.
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s:     %(name)s: %(message)s")
    logging.getLogger("jarvis").setLevel(logging.INFO)
    # Tailscale adresine ek olarak 127.0.0.1 de dinlenir: PC'deki HUD (/hud) oradan açılır, çünkü
    # tarayıcı mikrofonu sadece güvenli bağlamda (localhost) verir. 0.0.0.0 yine dinlenmez.
    hosts = [host] if host in ("127.0.0.1", "localhost") else [h for h in (host, "127.0.0.1") if h]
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
    # HUD durumu saniyede birkaç kez sorar: başarılı olanlar logu doldurmasın
    logging.getLogger("uvicorn.access").addFilter(lambda r: not ("GET /api/kulak?" in r.getMessage() and r.getMessage().rstrip().endswith("200")))
    server = _Server(uvicorn.Config("jarvis.api.app:app", log_level="info"))
    if host is None:
        server.late = (want, args.port)
    server.run(sockets=sockets)
    return 0 if server.started else 3


if __name__ == "__main__":
    raise SystemExit(main())
