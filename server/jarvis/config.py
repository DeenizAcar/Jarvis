"""Ayarları config.toml'dan okur (yoksa varsayılanlar kullanılır).

Şifre ve token'lar burada DEĞİL, keyring'de tutulur (brief §8).
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = SERVER_DIR / "config.toml"
DATA_DIR = SERVER_DIR / "data"
# claude -p bu boş klasörde çalışır. Repo DIŞINDA olmalı: Claude üst klasörlerdeki
# CLAUDE.md dosyalarını da okur; repo'daki geliştirme notları beyne sızmasın.
BRAIN_WORKDIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Jarvis" / "brain_workspace"


@dataclass
class ServerConfig:
    host: str = "tailscale"
    port: int = 8765


@dataclass
class BrainConfig:
    claude_path: str = ""
    model: str = ""
    fallback_model: str = ""
    effort: str = ""
    timeout_seconds: int = 120


@dataclass
class Config:
    server: ServerConfig = field(default_factory=ServerConfig)
    brain: BrainConfig = field(default_factory=BrainConfig)


def load_config(path: Path = CONFIG_PATH) -> Config:
    if not path.exists():
        return Config()
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    return Config(
        server=ServerConfig(**raw.get("server", {})),
        brain=BrainConfig(**raw.get("brain", {})),
    )
