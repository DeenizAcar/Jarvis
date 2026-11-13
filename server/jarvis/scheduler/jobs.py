"""Periyodik görevler (APScheduler). Sunucu açılınca başlar; testlerde JARVIS_NO_SCHEDULER=1."""

from __future__ import annotations

from apscheduler.schedulers.background import BackgroundScheduler

from jarvis.config import load_config
from jarvis.modules import app_update, school


def start_scheduler() -> BackgroundScheduler:
    cfg = load_config().school
    s = BackgroundScheduler(timezone="Europe/Istanbul")
    # Okul (brief §5.1-5.2): gece yok
    s.add_job(lambda: school._safe(school.check_learn), "cron", hour=cfg.check_hours, minute=7, id="learn")
    s.add_job(lambda: school._safe(school.check_obs), "cron", hour=cfg.check_hours, minute=12, id="obs")
    s.add_job(lambda: school._safe(school.obs_keep_alive), "cron", hour=cfg.active_hours,
              minute=f"*/{cfg.keepalive_minutes}", id="obs_keepalive")
    s.add_job(lambda: school._safe(school.check_reminders), "cron", hour=cfg.active_hours, minute="*/15",
              id="reminders")
    # Yeni APK derlendiyse telefona haber ver (yerel dosya kontrolü, ağa çıkmaz)
    s.add_job(app_update.announce_if_new, "interval", minutes=1, id="apk_update")
    s.start()
    return s
