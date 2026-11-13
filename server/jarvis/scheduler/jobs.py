"""Periyodik görevler (APScheduler). Sunucu açılınca başlar; testlerde JARVIS_NO_SCHEDULER=1."""

from __future__ import annotations

from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler

from jarvis.config import load_config
from jarvis.modules import app_update, briefing, school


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
    # Takvim + sabah özeti (Aşama 4)
    b = load_config().briefing
    if b.calendar_sync_hours:
        s.add_job(briefing.request_calendar_sync, "cron", hour=b.calendar_sync_hours, minute=2, id="calendar_sync")
    if b.morning_time:
        h, m = (int(x) for x in b.morning_time.split(":"))
        before = datetime(2000, 1, 1, h, m) - timedelta(minutes=10)
        s.add_job(briefing.request_calendar_sync, "cron", hour=before.hour, minute=before.minute,
                  id="calendar_sync_morning")
        # PC sabah biraz geç açıldıysa da (1 saate kadar) gönder; günde bir kez.
        s.add_job(lambda: school._safe(briefing.send_morning), "cron", hour=h, minute=m, id="morning",
                  misfire_grace_time=3600, coalesce=True)
    # Yeni APK derlendiyse telefona haber ver (yerel dosya kontrolü, ağa çıkmaz)
    s.add_job(app_update.announce_if_new, "interval", minutes=1, id="apk_update")
    s.start()
    return s
