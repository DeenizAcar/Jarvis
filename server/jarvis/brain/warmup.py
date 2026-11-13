"""Claude kullanım penceresini erken başlatma ("Claude'a selam").

Pro planın 5 saatlik kullanım penceresi o penceredeki İLK mesajla başlar ve CLI ile claude.ai ortaktır.
Sabah erken en ucuz modelle tek kısa mesaj atılırsa pencere erken başlar, Deniz gün içinde çalışırken
limit işin ortasında yenilenir (yol haritası, "Kararlar"). Yerleşik araç yok, oturum kaydedilmez.
"""

from __future__ import annotations

import json
import logging
import subprocess
from datetime import datetime, timedelta

from jarvis.brain.claude_bridge import _child_env, find_claude
from jarvis.config import BRAIN_WORKDIR, load_config
from jarvis.storage.db import kv_get, kv_set

log = logging.getLogger("jarvis.warmup")
KEY = "claude_warmup"
WINDOW = timedelta(hours=5)


def warmup() -> bool:
    cfg = load_config().brain
    BRAIN_WORKDIR.mkdir(parents=True, exist_ok=True)
    args = [str(find_claude(cfg.claude_path)), "-p", "--output-format", "json",
            "--model", cfg.warmup_model or "haiku",
            "--system-prompt", "Tek kelimeyle cevap ver.",
            "--tools", "", "--strict-mcp-config", "--permission-mode", "dontAsk",
            "--disable-slash-commands", "--setting-sources", "project"]
    try:
        proc = subprocess.run(args, input="selam".encode("utf-8"), capture_output=True, cwd=BRAIN_WORKDIR,
                              env=_child_env(), timeout=90,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        data = json.loads(proc.stdout.decode("utf-8", "replace") or "{}")
    except (subprocess.TimeoutExpired, OSError, json.JSONDecodeError) as e:
        log.warning("Claude'a selam gönderilemedi: %s", e)
        return False
    if proc.returncode != 0 or data.get("is_error"):
        log.warning("Claude'a selam başarısız: %s", str(data.get("result") or proc.stderr[:300]))
        return False
    kv_set(KEY, datetime.now().isoformat(timespec="minutes"))
    log.info("Claude'a selam yazıldı; pencere ~%s'de yenilenecek.", (datetime.now() + WINDOW).strftime("%H:%M"))
    return True


def today_note(now: datetime | None = None) -> str | None:
    """Bugün selam yazıldıysa özet cümlesi; yoksa None."""
    now = now or datetime.now()
    raw = kv_get(KEY)
    if not raw:
        return None
    at = datetime.fromisoformat(raw)
    if at.date() != now.date():
        return None
    reset = at + WINDOW
    # Saatten sonra ek yok ("07:30'de" yanlış olurdu): "saat 12:30 civarı" ekten bağımsız.
    if reset <= now:
        return f"Claude'a sabah selam yazıldı, limit saat {reset:%H:%M} civarı yenilendi."
    return f"Claude'a selam yazıldı, limit penceresi saat {reset:%H:%M} civarı yenilenecek."
