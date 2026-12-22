"""Android uygulaması güncellemeleri.

APK bu PC'de derlenir ve servis tarafından Tailscale üzerinden dağıtılır (/apk). Repo private
olduğu için GitHub'dan dağıtım telefona bir GitHub token'ı koymayı gerektirirdi; ayrıca
google-services.json repoda yok. Yeni derleme fark edilince telefona bildirim gider.
"""

from __future__ import annotations

import json
import logging

from jarvis.config import SERVER_DIR
from jarvis.storage.db import kv_get, kv_set

log = logging.getLogger("jarvis.update")
APK_DIR = SERVER_DIR.parent / "android/app/build/outputs/apk/debug"
APK_PATH = APK_DIR / "app-debug.apk"
META_PATH = APK_DIR / "output-metadata.json"


def latest() -> dict | None:
    """Derlenmiş son APK'nın sürümü: {"version_code", "version_name", "size"} veya None."""
    try:
        el = json.loads(META_PATH.read_text(encoding="utf-8"))["elements"][0]
        return {"version_code": int(el["versionCode"]), "version_name": el["versionName"],
                "size": APK_PATH.stat().st_size}
    except (OSError, KeyError, IndexError, ValueError):
        return None


def announce_if_new() -> None:
    """Yeni bir APK derlendiyse telefona bir kez "güncelleme hazır" bildirimi gönderir."""
    info = latest()
    if not info:
        return
    last = kv_get("apk_announced")
    if last is None:  # ilk çalıştırma: mevcut sürüm zaten telefonda kabul edilir
        kv_set("apk_announced", str(info["version_code"]))
        return
    if info["version_code"] <= int(last):
        return
    from jarvis.notify import outbox

    # Telefona ulaşılamıyorsa sırada bekler (eskiden her dakika yeniden deneyip log dolduruyordu)
    outbox.push("Jarvis güncellemesi hazır", f"Sürüm {info['version_name']}. Dokun ve güncelle.", "sistem",
                {"action": "update"}, ttl_hours=24 * 30, replace=True)
    kv_set("apk_announced", str(info["version_code"]))
