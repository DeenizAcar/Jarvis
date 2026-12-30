"""Bakım testi (ağ, ses ve bildirim sahte; geçici veri klasörü).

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
# ── Sabah özeti: servis özet saatinden sonra açılırsa (soğuk açılış) 18:00'e kadar telafi (16 Ara, hata 7) ──
from unittest import mock  # noqa: E402

import jarvis.scheduler.jobs as jobs  # noqa: E402


def _jobs_at(h, mi, sent=None, kadar="18:00"):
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
    cfg.briefing.morning_time, cfg.briefing.catch_up_until = "07:30", kadar
    school._store("briefing_sent", None)
    if sent:
        from jarvis.storage.db import kv_set as _kvs
        _kvs("briefing_sent", sent)
    with mock.patch.object(jobs, "datetime", FakeDT), mock.patch.object(jobs, "BackgroundScheduler", FakeSched), \
            mock.patch.object(jobs, "load_config", lambda: cfg), mock.patch.object(jobs.briefing, "load_config", lambda: cfg):
        jobs.start_scheduler()
    return ids


check("08:40 açılış: geç sabah özeti kurulur", "morning_late" in _jobs_at(8, 40))
check("07:00 açılış: geç özet yok (cron gönderir)", "morning_late" not in _jobs_at(7, 0))
check("bugün gönderildiyse geç özet yok", "morning_late" not in _jobs_at(8, 40, "2026-12-16"))
check("17:19 açılış: özet yine gider", "morning_late" in _jobs_at(17, 19))
check("18:01 açılış: yok", "morning_late" not in _jobs_at(18, 1))
check("ayar boş, 11:00 açılış: 3 saati geçti, yok", "morning_late" not in _jobs_at(11, 0, kadar=""))
check("model boşaltma işi kurulur", "stt_bosta" in _jobs_at(8, 40))

# ── OBS oturumu kapalı: günde bir hatırlatma (31 Ara; dört gün sessizce durmuştu) ──
from jarvis.modules import briefing, oneri, selfcheck  # noqa: E402
from jarvis.notify import outbox  # noqa: E402

giden = []


def _telefon_yok(title, body, *a):
    giden.append((title, body))
    return False


dun4 = datetime.now() - timedelta(days=4)
kv_set("obs_session", "expired")
kv_set("obs_hatirlatma", None)
school._store("obs_snapshot", {"grades": [], "attendance": [], "fetched_at": dun4.isoformat(timespec="seconds")})
outbox._store([])
with mock.patch.object(outbox, "_try_send", _telefon_yok):
    school.check_obs(notify=False)
    check("sessiz kontrolde hatırlatma yok", not giden)
    school.check_obs()
    school.check_obs()
    check("aynı gün iki kontrol, tek hatırlatma", len(giden) == 1 and giden[0][0] == "OBS oturumu kapalı")
    check("kaç gün olduğunu söyler", giden[0][1].startswith("4 gündür notlara bakamıyorum."))
    school._obs_hatirlat(datetime.now() + timedelta(days=1))
    check("ertesi gün bir tane daha", len(giden) == 2 and giden[1][1].startswith("5 gündür"))
    check("sırada tek hatırlatma durur", [i["title"] for i in outbox.pending()] == ["OBS oturumu kapalı"])
    with mock.patch.object(school, "learn_snapshot", lambda **k: None), mock.patch.object(briefing, "_social_part", lambda: ([], [])), \
            mock.patch.object(oneri, "uret", lambda now=None: []):  # posta, YouTube ve hava gerçek hesaba gider
        sp, _ = briefing.build("morning")
    check("özet sesli söyler, bir kez", sp.count("OBS oturumu kapalı, 4 gündür notlara bakamıyorum.") == 1 and sp.count("OBS oturumu") == 1)
    check("öz-kontrol sorun sayar", "OBS oturumu kapalı, 4 gündür notlara bakamıyorum" in selfcheck.problems())
    with mock.patch.object(school._obs, "finish_login", lambda c: None), mock.patch.object(school, "check_obs", lambda: {}):
        school.obs_finish_login("sahte")
    check("giriş yapılınca bekleyen hatırlatma silinir", not outbox.pending() and school.obs_kapali() is None)
    giden.clear()
    kv_set("obs_hatirlatma", None)
    school._obs_expired()
    school.check_obs()
    check("oturum bugün kapandıysa ikinci bildirim yok", [t for t, _ in giden] == ["OBS oturumu kapandı"])

print("\nHATALI:", bad)
sys.exit(1 if bad else 0)
