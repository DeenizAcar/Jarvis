"""Bakım + Güzin acil testi (ağ, ses ve bildirim sahte; geçici veri klasörü).

    uv run python tests/test_maintenance.py
"""
import os
import sys
import tempfile
import time
from datetime import date, datetime, timedelta

os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

from jarvis import config  # noqa: E402
from jarvis.storage import backup  # noqa: E402
from jarvis.storage.db import kv_get, kv_set  # noqa: E402

bad = 0


def check(name, cond):
    global bad
    bad += not cond
    print("OK  " if cond else "FAIL", name)


# ── Yedek ──
kv_set("x", "1")  # veritabanı oluşsun
d0 = date(2026, 11, 1)
for i in range(9):
    backup.backup_if_needed(d0 + timedelta(days=i))
files = sorted(p.name for p in backup.backup_dir().glob("jarvis-*.db"))
check("yedek: en fazla 7 dosya", len(files) == backup.KEEP)
check("yedek: en yenisi duruyor", files[-1] == "jarvis-2026-11-09.db")
check("yedek: aynı gün ikinci kez alınmaz", backup.backup_if_needed(d0 + timedelta(days=8)) is None)

# ── Okul kontrolü üst üste başarısız → tek bildirim ──
from jarvis.modules import school  # noqa: E402
from jarvis.notify import fcm  # noqa: E402

sent = []
fcm.send = lambda title, body, channel="sistem", data=None: sent.append(title)


def boom():
    raise school.learn_mod.LearnError("bağlantı yok")


for _ in range(7):
    school.checked("learn", boom)
check("learn: 15 dk'da bir kontrol, 7 hata henüz bildirimsiz", sent == [])
for _ in range(3):
    school.checked("learn", boom)
check("learn: 8 hatadan sonra tek bildirim", sent == ["IEULearn kontrol edilemiyor"])
school.checked("learn", lambda: None)
check("düzelince 'yine çalışıyor'", sent[-1] == "IEULearn yine çalışıyor")
check("sayaç sıfırlandı", '"count": 0' in (kv_get("check_fail_learn") or ""))
sent.clear()
school.checked("learn", boom)
school.checked("learn", lambda: None)
check("tek hata bildirimsiz düzelir", sent == [])
for _ in range(3):
    school.checked("obs", lambda: (_ for _ in ()).throw(school.ObsError("yok")))
check("obs: 3 hatada bildirim (eşik değişmedi)", len(sent) == 1)
school.checked("obs", lambda: None)
sent.clear()

# ── Güzin acil ──
from jarvis.modules import pc, watch  # noqa: E402

cfg = config.load_config()
cfg.watch.open_after_seconds = 1
cfg.watch.names = ["Güzin"]
watch.load_config = lambda *a, **k: cfg
opened, spoken = [], []
pc.open_url = lambda u, monitor=None: opened.append(u) or True
pc.windows_of = lambda exes: []
watch.speak_on_pc = lambda t: spoken.append(t) or True
watch.session_unlocked = lambda: True
watch.set_enabled(True)

check("başkası duyurulmaz", not watch.incoming("Ahmet")["alert"])
r = watch.incoming("GÜZİN")
check("Güzin → PC'de duyuru", r["alert"] and r["spoken_on"] == "pc" and spoken == ["Güzin yazdı."])
check("5 dk içinde tekrar duyurulmaz", not watch.incoming("Güzin")["alert"])
time.sleep(1.5)
check("bakılmazsa WhatsApp Web açılır", opened == [watch.WHATSAPP_WEB])
watch._last_alert.clear()
opened.clear()
watch.incoming("Güzin")
check("telefonda bakılınca iptal", watch.seen("Güzin"))
time.sleep(1.5)
check("iptalden sonra açılmaz", opened == [])
watch.session_unlocked = lambda: False
watch._last_alert.clear()
check("PC kilitliyse telefon söyler", watch.incoming("Güzin")["spoken_on"] == "phone")
watch.set_enabled(False)
watch._last_alert.clear()
check("kapalıyken duyuru yok", not watch.incoming("Güzin")["alert"])

# ── OBS: oturum düşünce gelen "Yönlendirme Yapılıyor" sayfası = oturum kapalı (14 Kas) ──
from jarvis.modules.obs import ObsClient  # noqa: E402

check("redirect.aspx oturum kapalı sayılır",
      ObsClient._is_login("https://obs.izmirekonomi.edu.tr/oibs/redirect.aspx", "<title>Yönlendirme Yapılıyor</title>"))
check("normal ana sayfa oturum açık", not ObsClient._is_login(
    "https://obs.izmirekonomi.edu.tr/oibs/std/index.aspx", "<title>OBS</title> menu_close(this,'/oibs/start.aspx?gkm=1')"))
sent.clear()
for _ in range(4):
    school.checked("obs", boom)
school.checked("obs", lambda: {"skipped": "session"})
check("oturum kapalıyken 'yine çalışıyor' denmez", sent == ["OBS kontrol edilemiyor"])

# ── Boş/bakım sayfası: görüntü saklanmaz, düzelince eski ödevler "yeni" diye bildirilmez (16 Ara, hata 13) ──
from jarvis.modules import learn as learn_mod  # noqa: E402

_full = {"assignments": [{"id": "a1", "title": "Ödev 1", "course": "MBP 205", "due": "2026-12-20T23:59"}],
         "tests": [], "grades": [{"key": "g1", "title": "Quiz", "course": "MBP 205", "score": 8, "max": 10}],
         "fetched_at": "2026-12-16T10:00:00"}
_empty = {"assignments": [], "tests": [], "grades": [], "fetched_at": "2026-12-16T10:15:00"}
_pages = [_full, _empty, _full]
learn_mod.fetch_snapshot = lambda client=None: _pages.pop(0)
school._store("learn_snapshot", None)
r1 = school.check_learn(notify=False)
try:
    school.check_learn(notify=False)
    empty_raised = False
except school.EmptyPage:
    empty_raised = True
r3 = school.check_learn(notify=False)
check("boş Learn sayfası hata sayılır", empty_raised)
check("boş sayfadan sonra eski ödev 'yeni' bildirilmez", r3["events"] == [])
# ── Sabah özeti: servis özet saatinden sonra açılırsa (soğuk açılış) 3 saate kadar telafi (16 Ara, hata 7) ──
from unittest import mock  # noqa: E402

import jarvis.scheduler.jobs as jobs  # noqa: E402


def _jobs_at(h, mi, sent=None):
    class FakeDT(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 16, h, mi)
    ids = []

    class FakeSched:
        def __init__(self, *a, **k):
            pass

        def add_job(self, fn, *a, **k):
            ids.append(k.get("id"))

        def start(self):
            pass
    cfg = jobs.load_config()
    cfg.briefing.morning_time = "07:30"
    school._store("briefing_sent", None)
    if sent:
        from jarvis.storage.db import kv_set as _kvs
        _kvs("briefing_sent", sent)
    with mock.patch.object(jobs, "datetime", FakeDT), mock.patch.object(jobs, "BackgroundScheduler", FakeSched), \
            mock.patch.object(jobs, "load_config", lambda: cfg):
        jobs.start_scheduler()
    return ids


check("08:40 açılış: geç sabah özeti kurulur", "morning_late" in _jobs_at(8, 40))
check("07:00 açılış: geç özet yok (cron gönderir)", "morning_late" not in _jobs_at(7, 0))
check("bugün gönderildiyse geç özet yok", "morning_late" not in _jobs_at(8, 40, "2026-12-16"))
check("11:00 açılış: 3 saati geçti, yok", "morning_late" not in _jobs_at(11, 0))

print("\nHATALI:", bad)
sys.exit(1 if bad else 0)
