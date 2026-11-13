"""FastAPI uygulaması. Aşama 0: sadece "hello" ve sağlık kontrolü."""

from __future__ import annotations

import socket
from datetime import datetime

from fastapi import FastAPI

from jarvis import __version__

app = FastAPI(title="Jarvis", version=__version__, docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/")
def hello() -> dict:
    return {
        "jarvis": "Merhaba Deniz, buradayım.",
        "status": "ok",
        "pc": socket.gethostname(),
        "server_time": datetime.now().astimezone().isoformat(timespec="seconds"),
        "version": __version__,
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
