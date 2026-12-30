"""Bilgisayar sabah kapalıyken günün özeti (31 Ara): ilk açılışta, 18:00'e kadar, günde bir kez. Bildirim sahte.

    uv run python tests/test_ozet_telafi.py
"""
import os
import sys
import tempfile
from datetime import datetime
from unittest import mock

os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

from jarvis.modules import briefing, oneri, school  # noqa: E402
from jarvis.notify import outbox  # noqa: E402
from jarvis.storage.db import kv_set  # noqa: E402

bad = 0
giden: list = []
cfg = briefing.load_config()
cfg.briefing.morning_time, cfg.briefing.catch_up_until = "08:00", "18:00"


def check(ad, kosul):
    global bad
    bad += not kosul
    print("OK  " if kosul else "FAIL", ad)


def an(gun, saat):
    """O anda telafi denenir; giden bildirimlerin başlıkları döner."""
    giden.clear()
    msg = briefing.catch_up(datetime.fromisoformat(f"2026-12-{gun} {saat}"))
    return [b for b, _ in giden], msg


# Takvim dışındaki kaynaklar kapalı: YouTube, posta ve hava gerçek hesaba ya da ağa gider
for p in (mock.patch.object(briefing, "load_config", lambda: cfg), mock.patch.object(school, "learn_snapshot", lambda **k: None),
          mock.patch.object(briefing, "_social_part", lambda: ([], [])), mock.patch.object(oneri, "uret", lambda now=None: []),
          mock.patch.object(outbox, "push_many", lambda olay, *a, **k: giden.extend(olay) or 0)):
    p.start()

kv_set("briefing_sent", "2026-12-29")
basliklar, msg = an(30, "14:40")
check("dün gönderildi, bugün 14:40'ta açıldı: bir özet", basliklar == ["Günün özeti"])
check("metin öğleden sonraya uygun", msg.speak.startswith("Merhaba Deniz.") and "**Günün özeti**" in msg.text and "Günaydın" not in msg.speak)
check("selam bildirimde yinelenmez", "Merhaba" not in giden[0][1])
check("telefon için mesaj türü aynı", msg.intent == "ozet_morning")
check("aynı gün ikinci açılış: yok", an(30, "16:00")[0] == [])

kv_set("briefing_sent", "2026-12-29")
check("18:01: yok", an(30, "18:01")[0] == [])
check("18:00: gider", an(30, "18:00")[0] == ["Günün özeti"])

kv_set("briefing_sent", "2026-12-29")
check("00:46, özet saatinden önce: yok", an(30, "00:46")[0] == [])
check("aynı gün 13:37: bir özet", an(30, "13:37")[0] == ["Günün özeti"] and an(30, "13:47")[0] == [])
check("17:19'da selam yine Merhaba", (kv_set("briefing_sent", None), an(30, "17:19"))[1][1].speak.startswith("Merhaba Deniz."))

kv_set("briefing_sent", None)
giden.clear()
msg = briefing.send_morning(now=datetime(2026, 12, 30, 8, 0))
check("08:00'de açıkken eskisi gibi", giden[0][0] == "Günaydın Deniz ☀️" and msg.speak.startswith("Günaydın Deniz.") and "**Sabah özeti**" in msg.text)

for deger in ("", "bozuk"):
    cfg.briefing.catch_up_until = deger
    kv_set("briefing_sent", None)
    check(f"ayar {deger!r}: eski 3 saat", an(30, "11:01")[0] == [] and an(30, "10:59")[0] == ["Günaydın Deniz ☀️"])

print("\nHATALI:", bad)
sys.exit(1 if bad else 0)
