"""Dayanıklılık testi (23 Ara denetimi): giden kutusu, kalıcı hatırlatma, bozuk ayar/veritabanı, okul boş sayfa koruması,
eşleştirme yarışı, gövde sınırı, Claude'un çevirdiği komutlar. Gerçek bildirim/ses/ağ yok.

    uv run python tests/test_outbox.py
"""
import json
import os
import pathlib
import sqlite3
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta

TMP = pathlib.Path(tempfile.mkdtemp())
os.environ["JARVIS_DATA_DIR"] = str(TMP)
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

from jarvis import auth, config  # noqa: E402
from jarvis.notify import fcm, outbox  # noqa: E402
from jarvis.storage import backup, db  # noqa: E402

bad = 0


def check(name, ok, info=""):
    global bad
    bad += not ok
    print("OK  " if ok else "FAIL", name, info)


sent, online = [], [False]


def fake_send(title, body, channel="sistem", data=None):
    if not online[0]:
        raise fcm.NotifyError("telefon yok")
    sent.append((title, body, channel, data))


fcm.send = fake_send

# 1) Giden kutusu
ok = outbox.push("Yeni ödev", "MATH 153", "okul")
check("gidemeyen bildirim sıraya girer", not ok and len(outbox.pending()) == 1)
outbox.push("Yeni ödev", "MATH 153", "okul")
check("aynısı iki kez birikmez", len(outbox.pending()) == 1)
outbox.push("Güncelleme", "0.5.4", replace=True)
outbox.push("Güncelleme", "0.5.5", replace=True)
check("aynı başlıkta yenisi eskisinin yerine geçer", [i["body"] for i in outbox.pending() if i["title"] == "Güncelleme"] == ["0.5.5"])
outbox.push("Eski", "geçti", ttl_hours=0)
check("süresi geçen düşer", not any(i["title"] == "Eski" for i in outbox.pending()))
outbox.drop("Güncelleme")
check("drop başlığı siler", not any(i["title"] == "Güncelleme" for i in outbox.pending()))
online[0] = True
registered, outbox.phone_registered = outbox.phone_registered, lambda: True
outbox.flush()
check("telefon gelince gider ve kutu boşalır", len(sent) == 1 and sent[0][2] == "okul" and not outbox.pending(), str(sent))
online[0] = False
for i in range(12):
    outbox.push(f"Bildirim {i}", "x", "okul")
online[0] = True
sent.clear()
outbox.flush()
check("çok birikince telefon bildirim yağmuruna tutulmaz", 1 <= len(sent) <= 6 and not outbox.pending(), f"{len(sent)} bildirim")

outbox.phone_registered = registered

# 2) Kalıcı hatırlatma
from jarvis.modules import commands, pc, pc_voice  # noqa: E402

spoken = []
pc.user_away = lambda: True
pc_voice.session_unlocked = lambda: True
pc_voice.speak_on_pc = lambda t: spoken.append(t)
sent.clear()
commands.add_timer(3600, "Hatırlatma: çay.")
check("hatırlatma diske yazılır", "çay" in (db.kv_get("timers") or ""))
for t in commands._timers:
    t["timer"].cancel()
commands._timers.clear()  # servis öldü
check("yeniden açılınca geri gelir", commands.restore_timers() == 1 and len(commands.timers()) == 1)
commands.cancel_timers()
check("iptal kalıcı kaydı da siler", not db.kv_get("timers"))
db.kv_set("timers", json.dumps([{"at": (datetime.now() - timedelta(minutes=30)).isoformat(), "text": "ilaç"},
                                {"at": (datetime.now() - timedelta(days=2)).isoformat(), "text": "çok eski"}, {"bozuk": 1}]))
n = commands.restore_timers()
time.sleep(0.5)
check("kapalıyken vakti geçen söylenir, çok eskisi söylenmez", n == 1 and len(spoken) == 1 and "ilaç" in spoken[0] and "kapalıydım" in spoken[0], str(spoken))
spoken.clear()
commands.add_timer(3600, "bir kez")
item = commands._timers[0]
item["at"] = datetime.now() - timedelta(minutes=1)
ts = [threading.Thread(target=f) for f in (commands.tick_timers, lambda: commands._fire(item), commands.tick_timers)]
[t.start() for t in ts]
[t.join() for t in ts]
check("aynı hatırlatma iki kez çalmaz", len(spoken) == 1, str(spoken))

# 3) Ayar dosyası
p = TMP / "c.toml"
p.write_bytes("﻿[brain]\nmodel = \"sonnet\"\nyanlis_ayar = 3\n[agent]\nenabled = true\n".encode())
c = config.load_config(p)
check("BOM ve bilinmeyen ayar servisi düşürmez", c.brain.model == "sonnet")
check("test modunda ajan/üretim/paylaşım kapalı", not (c.agent.enabled or c.production.enabled or c.publish.enabled))
c.brain.model = "bozdum"
check("çağıranın değişikliği önbelleğe sızmaz", config.load_config(p).brain.model == "sonnet")
time.sleep(0.02)
p.write_text("[brain\nmodel = ", encoding="utf-8")
check("yarım kaydedilmiş dosyada son ayarlar sürer", config.load_config(p).brain.model == "sonnet")
p2 = TMP / "yeni.toml"
p2.write_text("= bozuk", encoding="utf-8")
c2 = config.load_config(p2)
check("hiç okunamadıysa tehlikeli parçalar kapalı", not (c2.agent.enabled or c2.youtube.enabled or c2.tiktok.enabled or c2.publish.enabled))
t0 = time.perf_counter()
p.write_text('[brain]\nmodel = "opus"\n', encoding="utf-8")
config.load_config(p)
for _ in range(200):
    config.load_config(p)
print("     load_config:", round((time.perf_counter() - t0) * 5, 3), "ms/çağrı")

# 4) Yedek: bozuk veritabanı sağlam yedekleri silmez
from datetime import date  # noqa: E402

d0 = date(2026, 1, 1)
for i in range(3):
    backup.backup_if_needed(d0 + timedelta(days=i))
good = sorted(x.name for x in backup.backup_dir().glob("jarvis-*.db"))
con = sqlite3.connect(TMP / "jarvis.db")
mode = con.execute("PRAGMA journal_mode").fetchone()[0]
con.close()
check("veritabanı WAL kipinde, yedek tek dosya", mode == "wal" and len(good) == 3 and not list(backup.backup_dir().glob("*-wal")), mode)
broken = TMP / "bozuk.db"
raw = bytearray((backup.backup_dir() / good[0]).read_bytes())
for k in range(4096, min(len(raw), 40000)):
    raw[k] = 0xAA
broken.write_bytes(raw)
real, backup.DB_PATH = backup.DB_PATH, broken
folder = backup.backup_dir
backup.backup_dir = lambda: folder().parent / "backups"
sent.clear()
online[0] = True
r = backup.backup_if_needed(d0 + timedelta(days=9))
backup.DB_PATH, backup.backup_dir = real, folder
left = sorted(x.name for x in backup.backup_dir().glob("jarvis-*.db"))
check("bozuk kopya yedek sayılmaz, eskiler durur, haber verir", r is None and left == good and len(sent) == 1, str((r, left, sent)))

# 5) Okul: boş gelen sayfa
from jarvis.modules import school  # noqa: E402

now = datetime(2026, 12, 23, 10)
old = {"assignments": [1, 2], "exams": [3], "grades": [4]}
new = {"assignments": [], "exams": [3], "grades": [4]}
school._guard_empty("learn", old, new, ("assignments", "exams", "grades"), now)
check("tek liste boş gelirse eskisi korunur (sonra hepsi 'yeni' olmaz)", new["assignments"] == [1, 2])
try:
    school._guard_empty("learn", old, {"assignments": [], "exams": [], "grades": []}, ("assignments", "exams", "grades"), now)
    r = False
except school.EmptyPage:
    r = True
check("hepsi boşsa görüntü saklanmaz", r)
new = {"assignments": [], "exams": [], "grades": []}
school._guard_empty("learn", old, new, ("assignments", "exams", "grades"), now + timedelta(hours=37))
check("36 saat boş kalırsa yeni dönem sayılır (kontrol donmaz)", new["assignments"] == [])

# 6) Eşleştirme yarışı: 5 deneme sınırı paralel isteklerle aşılamaz, kod tek kullanımlık
code = auth.create_pair_code() if hasattr(auth, "create_pair_code") else auth.new_pairing_code()
res = []
ts = [threading.Thread(target=lambda: res.append(auth.pair(code, "x"))) for _ in range(8)]
[t.start() for t in ts]
[t.join() for t in ts]
check("aynı kodla tek cihaz eşleşir", sum(1 for x in res if x) == 1, str([bool(x) for x in res]))

# 7) Bekleyen soru: aynı anda iki "evet"ten yalnız biri alır
from jarvis.router import intents, pending  # noqa: E402

twice = 0
for _ in range(40):
    pending.ask("power", action="uyut")
    got = []
    ts = [threading.Thread(target=lambda: got.append(pending.take())) for _ in range(3)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    twice += sum(1 for g in got if g) != 1
check("soru tek kez alınır", twice == 0, f"{twice}/40")

# 8) API: gövde sınırı, telefonun kaydı, Claude'un çevirdiği komut
from fastapi.testclient import TestClient  # noqa: E402

from jarvis.api import app as api  # noqa: E402
from jarvis.brain.claude_bridge import BrainReply  # noqa: E402

cl = TestClient(api.app)
check("dev gövde kimlikten önce reddedilir", cl.post("/api/chat", content=b"x" * (3 * 1024 * 1024)).status_code == 413)
check("normal istek kimlik ister", cl.post("/api/chat", json={"text": "selam"}).status_code == 401)
tok = next(x for x in res if x)
H = {"Authorization": f"Bearer {tok}"}
online[0] = False
outbox.push("Bekleyen", "b", "okul")
online[0] = True
sent.clear()
check("durum: telefon kaydı yok", cl.get("/api/status", headers=H).json()["push"] is False)
cl.post("/api/devices/fcm", headers=H, json={"fcm_token": "t" * 140})
time.sleep(0.5)
check("telefon kaydolunca bekleyenler gider", cl.get("/api/status", headers=H).json()["push"] is True and [s[0] for s in sent] == ["Bekleyen"], str(sent))

done = []
pc.power = lambda a: done.append(a) or True


class FakeBridge:
    reply = None

    async def ask(self, text, sid):
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


fb = FakeBridge()
api.bridge = lambda: fb


def say(text, **kw):
    fb.reply = BrainReply(ok=True, speak="Tamam.", display="Tamam.", **kw) if kw else fb.reply
    return cl.post("/api/chat", headers=H, json={"text": text}).json()


r = say("yatıyorum ben artık gerisi sende olsun", isler=[{"ad": "pc_uyut"}])
check("Claude'un çevirdiği güç komutu önce sorulur", not done and "uyutayım mı" in r["speak"], r["speak"])
r = cl.post("/api/chat", headers=H, json={"text": "evet"}).json()
check("evet deyince yapılır", done == ["uyut"], str(done))
r = say("kahve makinesini çalıştırıver bakalım orada", isler=[{"ad": "uygulama_ac", "a": "kahve makinesi"}])
check("yapamadığı komuta 'Tamam' demez", "yapamadım" in r["speak"], r["speak"])
fb.reply = FileNotFoundError("claude.exe")
r = cl.post("/api/chat", headers=H, json={"text": "evrenin yaşı kaçtır söyler misin bana"})
check("claude yoksa 500 değil, anlaşılır cevap", r.status_code == 200 and "ulaşamıyorum" in r.json()["speak"], str(r.status_code))
r = cl.post("/api/agent/confirm", headers=H, json={"answer": True})
check("kimliksiz ajan onayı reddedilir", r.status_code == 422)

print("HATALI:", bad)
sys.exit(1 if bad else 0)
