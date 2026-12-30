"""Periyodik görevler (APScheduler). Sunucu açılınca başlar; testlerde JARVIS_NO_SCHEDULER=1."""

from __future__ import annotations

from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler

from jarvis.brain import warmup
from jarvis.config import load_config
from jarvis.modules import app_update, briefing, school
from jarvis.storage.db import kv_get


def start_scheduler() -> BackgroundScheduler:
    cfg = load_config().school
    # Uykudan uyanınca kaçan işler bir kez (en çok 10 dk geç) çalışsın; aynı iş üst üste binmesin
    s = BackgroundScheduler(timezone="Europe/Istanbul",
                            job_defaults={"misfire_grace_time": 600, "coalesce": True, "max_instances": 1})
    # Okul (brief §5.1-5.2): gece yok
    if cfg.learn_minutes:  # ödevler çabuk haber verilsin (OBS'den sık; OBS güvenlik kodlu, seyrek kalır)
        s.add_job(lambda: school.checked("learn", school.check_learn), "cron", hour=cfg.active_hours,
                  minute=f"3-59/{cfg.learn_minutes}", id="learn", misfire_grace_time=600, coalesce=True)
    else:
        s.add_job(lambda: school.checked("learn", school.check_learn), "cron", hour=cfg.check_hours, minute=7,
                  id="learn")
    s.add_job(lambda: school.checked("obs", school.check_obs), "cron", hour=cfg.check_hours, minute=12, id="obs")
    # Veritabanı yedeği: günde bir (o günün yedeği yoksa); açılıştan 2 dk sonra ve 6 saatte bir bakılır
    from jarvis.storage import backup
    s.add_job(lambda: school._safe(backup.backup_if_needed), "interval", hours=6, id="db_backup",
              next_run_time=datetime.now() + timedelta(minutes=2))
    s.add_job(lambda: school._safe(school.obs_keep_alive), "cron", hour=cfg.active_hours,
              minute=f"*/{cfg.keepalive_minutes}", id="obs_keepalive")
    s.add_job(lambda: school._safe(school.check_reminders), "cron", hour=cfg.active_hours, minute="*/15",
              id="reminders")
    # Claude'a sabah selamı: kullanım penceresi erken başlasın (PC geç açıldıysa 2 saate kadar telafi)
    warm = load_config().brain.warmup_time
    if warm:
        wh, wm = (int(x) for x in warm.split(":"))
        s.add_job(lambda: school._safe(warmup.warmup), "cron", hour=wh, minute=wm, id="claude_warmup",
                  misfire_grace_time=7200, coalesce=True)
        now = datetime.now()
        start = now.replace(hour=wh, minute=wm, second=0, microsecond=0)
        if start <= now <= start + timedelta(hours=3) and not warmup.today_note(now):
            s.add_job(lambda: school._safe(warmup.warmup), id="claude_warmup_late")  # hemen, bir kez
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
        # PC özet saatinde uyuyor olup sonra uyandıysa (cron'un 1 saatlik toleransı da geçtiyse) briefing.son_an'a kadar telafi
        s.add_job(lambda: school._safe(briefing.catch_up), "interval", minutes=10, id="morning_catchup")
        # Servis özet saatinden SONRA başladıysa (PC soğuk açıldı) cron işi ertesi güne kurulur, misfire tolerans
        # işe yaramaz (16 Ara test raporu, hata 7). briefing.son_an'a kadar: önce takvim senkronu iste, 2 dk sonra gönder.
        now = datetime.now()
        start = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if start <= now <= briefing.son_an(start) and kv_get("briefing_sent") != now.date().isoformat():
            s.add_job(lambda: school._safe(briefing.request_calendar_sync), id="calendar_sync_late")
            s.add_job(lambda: school._safe(briefing.send_morning), "date", run_date=now + timedelta(minutes=2),
                      id="morning_late")
    # YouTube istatistik + oy (V1–V2). Bağlı hesap yoksa hiçbir şey yapmaz. Sabah özetinden önce de (07:40).
    from jarvis.modules import youtube
    yt = load_config().youtube
    if yt.enabled and yt.check_hours:
        s.add_job(lambda: youtube.connected() and school.checked("youtube", youtube.refresh), "cron",
                  hour=yt.check_hours, minute=40, id="youtube", misfire_grace_time=1800, coalesce=True)
    # TikTok (Studio, tarayıcı): YouTube'dan önce (dakika 20) ki birleşik oy taze TikTok yorumlarını görsün.
    from jarvis.modules import tiktok
    tt = load_config().tiktok
    if tt.enabled and tt.check_hours:
        s.add_job(lambda: tiktok.connected() and school.checked("tiktok", tiktok.refresh), "cron",
                  hour=tt.check_hours, minute=20, id="tiktok", misfire_grace_time=1800, coalesce=True)
    # Video üretimi (V4): sıradaki uygun iş (onaylı konu / 24 saati dolmuş kazanan oy). Kapalıysa hiçbir şey yapmaz;
    # hesap başına günde 1, aynı anda tek iş (production.run_due).
    from jarvis.modules import production
    pr = load_config().production
    if pr.check_hours:
        s.add_job(lambda: pr.enabled and school._safe(production.run_due), "cron", hour=pr.check_hours, minute=50,
                  id="production", misfire_grace_time=1800, coalesce=True)
    # Paylaşım (V5): vakti gelmiş bekleyen paylaşımı başlatır (iptal süresi bitince). Kapalıyken plan da olmaz.
    from jarvis.modules import publish
    s.add_job(lambda: school._safe(publish.tick), "interval", minutes=1, id="publish", coalesce=True,
              next_run_time=datetime.now() + timedelta(seconds=30))
    # Yeni APK derlendiyse telefona haber ver (yerel dosya kontrolü, ağa çıkmaz)
    s.add_job(app_update.announce_if_new, "interval", minutes=1, id="apk_update")
    # Telefona ulaşamayan bildirimler: kayıt yenilenince hemen (api_fcm), ayrıca 5 dakikada bir denenir
    from jarvis.modules import commands
    from jarvis.notify import outbox
    s.add_job(lambda: school._safe(outbox.flush), "interval", minutes=5, id="outbox")
    from jarvis.modules import ultron
    s.add_job(lambda: school._safe(ultron.aktif), "interval", minutes=1, id="ultron_sure")  # 30 dk dolunca Jarvis'e dön
    from jarvis.api.app import brain_tazele
    s.add_job(brain_tazele, "interval", minutes=1, id="brain_tazele")
    from jarvis.voice import stt
    s.add_job(lambda: school._safe(stt.bosta_bak), "interval", minutes=1, id="stt_bosta")
    s.add_job(lambda: school._safe(commands.tick_timers), "interval", minutes=1, id="timers")
    s.add_job(lambda: school._safe(_prune_logs), "interval", hours=24, id="prune",
              next_run_time=datetime.now() + timedelta(minutes=5))
    from jarvis.router.intents import ekler
    for e in ekler():
        e.isler(s)
    s.start()
    return s


KEEP_RUNS = 300


def _prune_logs() -> None:
    """Bilgisayar ajanının görev günlükleri sınırsız birikmesin: en yeni 300 kalır."""
    from jarvis.agent.core import RUNS_DIR

    files = sorted(RUNS_DIR.glob("*.jsonl"), key=lambda p: p.name)
    for p in files[:-KEEP_RUNS]:
        p.unlink(missing_ok=True)
