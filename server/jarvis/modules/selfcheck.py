"""'Kendini kontrol et' (test raporu §4 madde 11, öz-bakım): Jarvis'in parçaları çalışıyor mu.

Sadece yerel, hızlı kontroller; gizli değerler okunur ama ASLA söylenmez/loglanmaz (yalnız var/yok).
Sorunlar listesi sabah özetine tek satır olarak da eklenebilir (`problems()`).
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta

log = logging.getLogger(__name__)


def _checks() -> list[tuple[str, bool, str]]:
    """(ad, iyi mi, kısa açıklama)."""
    out: list[tuple[str, bool, str]] = []

    from jarvis.voice import stt
    dev = stt._device
    out.append(("Whisper", dev == "cuda", ("Whisper ekran kartında" if stt._yuklu() else "Whisper boşta, konuşunca yüklenir") if dev == "cuda"
                else "Whisper işlemcide (yavaş)" if dev else "Whisper henüz yüklenmedi"))

    from jarvis.secrets import get_secret
    n = sum(1 for k in ("claude_oauth_token", "claude_oauth_token_2") if get_secret(k))
    out.append(("Claude", n >= 1, f"Claude hesabı: {n}/2 bağlı" if n < 2 else "iki Claude hesabı bağlı"))

    try:
        from jarvis.agent import gemini
        g = bool(gemini.api_key())
    except Exception:  # noqa: BLE001
        g = False
    out.append(("Gemini", g, "Gemini anahtarı var" if g else "Gemini anahtarı yok (bilgisayar ajanı çalışmaz)"))

    try:
        from jarvis.config import load_config
        fcm = load_config().notify.service_account_path().exists()
    except Exception:  # noqa: BLE001
        fcm = False
    from jarvis.notify import outbox

    # Anahtar dosyasının varlığı yetmez: 18-22 Ara'da telefonun kaydı düşmüştü, burada "hazır" yazıyordu
    reg, wait = outbox.phone_registered(), len(outbox.pending())
    if not fcm:
        text = "Firebase anahtarı yok: bildirim gitmez"
    elif not reg:
        text = "telefonun bildirim kaydı yok: telefonda Tailscale'i ve Jarvis'i aç" + \
            (f" ({wait} bildirim bekliyor)" if wait else "")
    else:
        text = f"{wait} bildirim telefona ulaşamadı, sırada" if wait else "telefon bildirimi hazır"
    out.append(("Bildirim", fcm and reg and not wait, text))

    from sqlmodel import Session, select

    from jarvis.storage.db import Device, engine
    with Session(engine()) as s:
        seen = [d.last_seen for d in s.exec(select(Device)).all() if d.last_seen]
    if seen:
        last = max(d.replace(tzinfo=None) if d.tzinfo is None else d.astimezone().replace(tzinfo=None) for d in seen)
        ago = datetime.now() - last
        ok = ago < timedelta(hours=24)
        out.append(("Telefon", ok, "telefon son 24 saatte görüldü" if ok
                    else f"telefon {ago.days or 1} gündür görünmüyor (Tailscale kopuk olabilir)"))
    else:
        out.append(("Telefon", False, "eşleşmiş telefon yok"))

    from jarvis.modules import school
    from jarvis.storage.db import kv_get
    for name, label in (("learn", "IEULearn"), ("obs", "OBS")):
        try:
            st = json.loads(kv_get(f"check_fail_{name}") or "{}")
        except ValueError:
            st = {}
        if name == "obs" and (kapali := school.obs_kapali()):
            out.append((label, False, kapali))
            continue
        c = st.get("count", 0)
        out.append((label, c < 3, f"{label} kontrolü çalışıyor" if c < 3 else f"{label} {c} kez üst üste okunamadı"))

    from jarvis.storage import backup
    files = sorted(backup.backup_dir().glob("jarvis-*.db"))
    if files:
        age = datetime.now() - datetime.fromtimestamp(files[-1].stat().st_mtime)
        ok = age < timedelta(days=2)
        out.append(("Yedek", ok, "veritabanı yedeği güncel" if ok else f"son yedek {age.days} gün önce"))
    else:
        out.append(("Yedek", False, "hiç veritabanı yedeği yok"))
    return out


def problems() -> list[str]:
    try:
        return [text for _n, ok, text in _checks() if not ok]
    except Exception as e:  # noqa: BLE001
        log.warning("Öz-kontrol yapılamadı: %s", e)
        return []


def report() -> tuple[str, str]:
    """(söylenecek, ekranda gösterilecek)."""
    rows = _checks()
    bad = [t for _n, ok, t in rows if not ok]
    display = "**Öz-kontrol**\n" + "\n".join(f"- {'✓' if ok else '✗'} {t}" for _n, ok, t in rows)
    if not bad:
        return f"Her şey yolunda: {len(rows)} kontrolün hepsi tamam.", display
    return f"{len(rows)} kontrolden {len(bad)} sorun var: " + "; ".join(bad) + ".", display
