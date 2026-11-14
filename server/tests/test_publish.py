"""Video hattı V5 testi: otomatik paylaşım. YouTube HTTP'si, TikTok Studio (Playwright) ve bildirimler SAHTE.

    uv run python tests/test_publish.py
"""
import dataclasses
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

from jarvis.config import PublishConfig  # noqa: E402
from jarvis.modules import publish as PB  # noqa: E402
from jarvis.modules import tiktok, tiktok_upload, youtube  # noqa: E402
from jarvis.storage.db import kv_get  # noqa: E402

bad = 0


def check(name, cond, extra=""):
    global bad
    bad += not cond
    print("OK  " if cond else "FAIL", name, "" if cond else extra)


# ── Sahte ortam ──
ROOT = Path(tempfile.mkdtemp())


def make_episode(series_dir: str, n: int, base: str) -> Path:
    f = ROOT / series_dir / f"E{n}"
    f.mkdir(parents=True)
    (f / f"{base}-E{n}.mp4").write_bytes(b"tiktok" * 100)
    (f / f"{base}-E{n}-youtube.mp4").write_bytes(b"youtube" * 100)
    (f / f"{base}-E{n}-thumbnail.png").write_bytes(b"png")
    (f / f"{base}-E{n}-youtube-thumbnail.png").write_bytes(b"png")
    # Gerçek dosyalar gibi: BOM + CRLF
    (f / "youtube.txt").write_bytes("﻿BAŞLIK:\r\nMahalle jürisi berabere kaldı! | Teyzenin Mutfağı 4\r\n\r\n"
                                    "AÇIKLAMA:\r\nNermin Teyze yarış teklif etti.\r\nA: Kör tadım\r\n#shorts #hikaye\r\n"
                                    .encode("utf-8"))
    (f / "açıklama.txt").write_bytes("﻿Nermin Teyze yemek yarışı teklif etti! 😱\r\n🅰️ Kör tadım\r\n"
                                     "#seçimlihikaye #keşfet\r\n".encode("utf-8"))
    return f


E4 = make_episode("Mutfak-Bölümler", 4, "Teyzenin Mutfağı")
E5 = make_episode("Mutfak-Bölümler", 5, "Teyzenin Mutfağı")
N7 = make_episode("Neden-Bölümler", 7, "Neden")

CFG = {"c": PublishConfig(enabled=True)}
PB.cfg = lambda: CFG["c"]
PB._sleep = lambda s: None
youtube.connected = lambda: ["secim_sende", "nedenmis"]
tiktok.connected = lambda: ["secim_sende", "nedenmis"]
youtube._access_token = lambda slug: "tok-" + slug

SENT = []
import jarvis.notify.fcm as fcm  # noqa: E402

fcm.send = lambda title, body, channel="sistem", data=None: SENT.append(("send", channel, title, body, data))
fcm.send_data = lambda data: SENT.append(("data", data.get("channel"), data.get("title"), data.get("body"), data))

HTTP = []
YT = {"fail_upload": False}


def fake_http(method, url, data=None, headers=None, timeout=30):
    HTTP.append((method, url, data, headers))
    if "channels" in url:
        return 200, {}, json.dumps({"items": [{"id": "UCx", "snippet": {"title": "Seçim Sende"},
                                               "contentDetails": {"relatedPlaylists": {"uploads": "UUx"}},
                                               "statistics": {}}]}).encode()
    if "upload/youtube/v3/videos" in url:
        if YT["fail_upload"]:
            return 403, {}, b'{"error": {"message": "quotaExceeded"}}'
        return 200, {"Location": "https://upload.example/session1"}, b"{}"
    if url.startswith("https://upload.example/"):
        return 200, {}, b'{"id": "vid123"}'
    if "thumbnails/set" in url:
        return 403, {}, b'{"error": {"message": "channel not verified"}}'
    if "commentThreads" in url and method == "POST":
        return 200, {}, b'{"id": "c1"}'
    return 404, {}, b"{}"


youtube._http = fake_http

TT = {"posts": [], "comments": [], "fail": None}


def fake_post(slug, video, caption, cover=None, rehearse=False, headless=None):
    if TT["fail"]:
        raise tiktok.TikTokError(TT["fail"])
    TT["posts"].append({"slug": slug, "video": video.name, "caption": caption, "cover": cover and cover.name})
    return {"item_id": "7300", "url": f"https://www.tiktok.com/@kanal/video/7300", "ai_label": True, "cover": True}


def fake_comment(slug, url, text, headless=None):
    TT["comments"].append((slug, url, text))
    return {"commented": True, "pinned": True}


tiktok_upload.post_video = fake_post
tiktok_upload.comment_and_pin = fake_comment


def wait():
    if PB._thread is not None:
        PB._thread.join(10)


# ── 1. Paket ──
t, d = PB.parse_youtube_txt((E4 / "youtube.txt").read_text(encoding="utf-8"))
check("youtube.txt: BOM'lu dosyadan başlık", t == "Mahalle jürisi berabere kaldı! | Teyzenin Mutfağı 4", repr(t))
pkg = PB.package(E4)
check("paket: hikâye, bölüm 4", pkg["kind"] == "hikaye" and pkg["episode"] == 4, pkg)
check("paket: YouTube videosu -youtube.mp4", pkg["youtube"]["video"].endswith("Teyzenin Mutfağı-E4-youtube.mp4"))
check("paket: TikTok videosu ve kapağı", pkg["tiktok"]["video"].endswith("E4.mp4") and pkg["tiktok"]["cover"].endswith("E4-thumbnail.png"))
check("paket: açıklama BOM'suz ve CRLF'siz", pkg["tiktok"]["caption"].startswith("Nermin") and "\r" not in pkg["tiktok"]["caption"])
check("ilk yorum: hikâyede sonraki bölüm", pkg["first_comment"] == "A mı B mi? Kazanan seçenekle 5. bölüm geliyor 👇",
      pkg["first_comment"])
check("ilk yorum: Neden", PB.package(N7)["first_comment"] == "Sıradaki soruyu yorumlara yaz 👇")
broken = make_episode("Bozuk-Bölümler", 1, "Bozuk")
(broken / "youtube.txt").unlink()
try:
    PB.package(broken)
    check("eksik dosya reddedilir", False)
except PB.PublishError as e:
    check("eksik dosya reddedilir", "youtube.txt" in str(e), str(e))

# ── 2. Kuru çalıştırma (ağ yok) ──
HTTP.clear()
dry = PB.dry_run(E4)
check("kuru: başlık, açıklama, ilk yorum görünür", "Mahalle jürisi" in dry and "Nermin Teyze yemek" in dry
      and "5. bölüm geliyor" in dry, dry[:300])
check("kuru: ağa çıkmaz", HTTP == [] and TT["posts"] == [])

# ── 3. Planlama: iptal bildirimi, süre ──
SENT.clear()
now = datetime(2026, 11, 15, 14, 0)
j = PB.schedule("secim_sende", "Seçim Sende", E4, "Mahalle Jürisi", now=now)
check("plan: 15 dk sonrası", j["due"] == "2026-11-15T14:15:00", j["due"])
check("plan: iki platform", list(j["platforms"]) == ["youtube", "tiktok"])
n = SENT[-1] if SENT else None
check("plan: görünmez mesaj + İptal eylemi", n and n[0] == "data" and n[4]["action"] == "publish_cancel"
      and n[4]["publish_id"] == j["id"] and n[1] == "sosyal" and "15 dk" in n[2], n)
try:
    PB.schedule("secim_sende", "Seçim Sende", E4, "Mahalle Jürisi", now=now)
    check("aynı klasör iki kez planlanmaz", False)
except PB.PublishError:
    check("aynı klasör iki kez planlanmaz", True)
check("vakti gelmeden başlamaz", PB.tick(now + timedelta(minutes=10)) is None)

# ── 4. İptal ──
from jarvis.modules import pc  # noqa: E402
from jarvis.router.intents import route  # noqa: E402

pc.take_pending = lambda: None
pc.cancel_shutdown = lambda: False
r = route("iptal")
check("çıplak 'iptal' bekleyen paylaşımı durdurur", r and r.intent == "paylasim_iptal" and "paylaşılmayacak" in r.speak,
      r and r.speak)
check("iptal edilen iş kayıtta", PB._get(j["id"])["status"] == "iptal")
check("iptal edilen başlamaz", PB.tick(now + timedelta(minutes=20)) is None and HTTP == [])
r = route("paylaşımı iptal et")
check("bekleyen yokken iptal", r and "yok" in r.speak, r and r.speak)
r = route("iptal")
check("bekleyen yokken çıplak 'iptal' Claude'a", r is None, r and r.intent)

# ── 5. Paylaşım: YouTube + TikTok + ilk yorum ──
SENT.clear()
j = PB.schedule("secim_sende", "Seçim Sende", E5, "Ödül Töreni", now=now)
started = PB.tick(now + timedelta(minutes=16))
wait()
job = PB._get(j["id"])
check("vakti gelince başlar", started == j["id"])
check("iş bitti", job["status"] == "bitti", job)
init = next((h for h in HTTP if "upload/youtube/v3/videos" in h[1]), None)
meta = json.loads(init[2]) if init else {}
check("YouTube: public", meta.get("status", {}).get("privacyStatus") == "public", meta)
check("YouTube: containsSyntheticMedia", meta.get("status", {}).get("containsSyntheticMedia") is True)
check("YouTube: başlık youtube.txt'den", meta.get("snippet", {}).get("title", "").endswith("Teyzenin Mutfağı 4"))
check("YouTube: doğru hesabın token'ı", init and init[3]["Authorization"] == "Bearer tok-secim_sende")
put = next((h for h in HTTP if h[0] == "PUT"), None)
check("YouTube: -youtube.mp4 gönderildi", put and put[2] == b"youtube" * 100)
com = next((h for h in HTTP if "commentThreads" in h[1]), None)
check("YouTube: ilk yorum", com and json.loads(com[2])["snippet"]["topLevelComment"]["snippet"]["textOriginal"]
      == "A mı B mi? Kazanan seçenekle 6. bölüm geliyor 👇", com)
yt = job["platforms"]["youtube"]
check("YouTube: kapak hatası paylaşımı durdurmaz", yt["status"] == "bitti" and "verified" in (yt.get("thumbnail") or ""), yt)
check("YouTube: shorts adresi", yt.get("url") == "https://youtube.com/shorts/vid123")
p = TT["posts"][-1] if TT["posts"] else {}
check("TikTok: TikTok videosu + açıklama + kapak", p.get("video") == "Teyzenin Mutfağı-E5.mp4"
      and p.get("caption", "").startswith("Nermin") and p.get("cover") == "Teyzenin Mutfağı-E5-thumbnail.png", p)
check("TikTok: ilk yorum videoya", TT["comments"][-1:] == [("secim_sende", "https://www.tiktok.com/@kanal/video/7300",
                                                            "A mı B mi? Kazanan seçenekle 6. bölüm geliyor 👇")])
last = SENT[-1] if SENT else ()
check("sonuç: 'sosyal' bildirimi, iki adres, YouTube sabitleme notu",
      last and last[1] == "sosyal" and "youtube.com/shorts/vid123" in last[3] and "tiktok.com" in last[3]
      and "sabitlemeyi" in last[3], last)

# ── 6. TikTok hatası → kısmen; tekrar dene YouTube'u yeniden yüklemez ──
SENT.clear()
TT["fail"] = "AI anahtarı bulunamadı"
j2 = PB.schedule("nedenmis", "Nedenmiş", N7, "Süt neden kesilir?", now=now, delay_minutes=0)
PB.tick(now + timedelta(minutes=1))
wait()
job = PB._get(j2["id"])
check("TikTok hata → kısmen", job["status"] == "kismen" and job["platforms"]["tiktok"]["status"] == "hata", job)
check("hata 'sistem' bildirimi", any(s[1] == "sistem" and "AI anahtarı" in s[3] for s in SENT), SENT)
check("Neden: YouTube kategorisi 27", json.loads(next(h for h in reversed(HTTP) if "upload/youtube/v3/videos" in h[1])[2])
      ["snippet"]["categoryId"] == "27")
uploads_before = sum(1 for h in HTTP if h[0] == "PUT")
TT["fail"] = None
r = route("paylaşımı tekrar dene")
check("tekrar dene: 1 platform", r and "1" in r.speak, r and r.speak)
PB.tick(datetime.now() + timedelta(seconds=5))
wait()
job = PB._get(j2["id"])
check("tekrar: bitti", job["status"] == "bitti", job)
check("tekrar: YouTube yeniden yüklenmedi", sum(1 for h in HTTP if h[0] == "PUT") == uploads_before)

# ── 7. YouTube yükleme hatası ──
YT["fail_upload"] = True
E6 = make_episode("Çırak-Bölümler", 6, "Çırak")
j3 = PB.schedule("secim_sende", "Seçim Sende", E6, "Çırak 6", now=now, delay_minutes=0)
PB.tick(now + timedelta(minutes=1))
wait()
job = PB._get(j3["id"])
check("YouTube kota hatası kayda düşer", job["platforms"]["youtube"]["status"] == "hata"
      and "quotaExceeded" in job["platforms"]["youtube"]["error"], job["platforms"]["youtube"])
check("YouTube hatası TikTok'u durdurmaz", job["platforms"]["tiktok"]["status"] == "bitti")
YT["fail_upload"] = False

# ── 8. Servis yarıda öldü → "paylaşılmış olabilir", kendiliğinden denenmez ──
E7 = make_episode("Çırak-Bölümler", 7, "Çırak")
j4 = PB.schedule("secim_sende", "Seçim Sende", E7, "Çırak 7", now=now, delay_minutes=0)
PB._update(j4["id"], lambda j: (j.update(status="paylasiliyor"), j["platforms"]["youtube"].update(status="yukleniyor")))
PB._thread = None
SENT.clear()
PB.tick(now + timedelta(minutes=1))
job = PB._get(j4["id"])
check("yarım iş: hata + paylaşılmış olabilir", job["platforms"]["youtube"].get("maybe_posted") is True
      and job["status"] == "hata", job)
check("yarım iş: bildirim", any("yarım" in s[2] for s in SENT), SENT)

# ── 9. Paylaşım sürerken iptal: başlamamış platform atlanır ──
E8 = make_episode("Çırak-Bölümler", 8, "Çırak")
j5 = PB.schedule("secim_sende", "Seçim Sende", E8, "Çırak 8", now=now, delay_minutes=0, notify=False)
PB._update(j5["id"], lambda j: (j.update(status="paylasiliyor"), j["platforms"]["youtube"].update(status="yukleniyor")))
ok, msg = PB.cancel()
check("sürerken iptal: TikTok atlandı", ok and PB._get(j5["id"])["platforms"]["tiktok"]["status"] == "atlandi", msg)

# ── 10. Üretimden planlama ──
prod = {"id": "p1", "account": "secim_sende", "name": "Seçim Sende", "kind": "hikaye",
        "info": {"folder": str(make_episode("Mutfak-Bölümler", 9, "Teyzenin Mutfağı")), "title": "Dokuz", "episode": 9}}
CFG["c"] = dataclasses.replace(CFG["c"], enabled=False)
check("kapalıyken üretim paylaşım planlamaz", PB.schedule_from_production(prod) is None)
CFG["c"] = dataclasses.replace(CFG["c"], enabled=True)
pj = PB.schedule_from_production(prod)
check("açıkken planlar", pj and pj["production_id"] == "p1" and pj["title"] == "Dokuz" and pj["status"] == "bekliyor")
tiktok.connected = lambda: []
E10 = make_episode("Mutfak-Bölümler", 10, "Teyzenin Mutfağı")
j6 = PB.schedule("secim_sende", "Seçim Sende", E10, "On", now=now)
check("TikTok bağlı değilse yalnız YouTube", list(j6["platforms"]) == ["youtube"])

# ── 11. Durum ──
r = route("paylaşım ne durumda")
check("durum cevabı", r and r.intent == "paylasim_durum" and "**Paylaşım**" in (r.display or ""), r and r.display)
check("KV'de iş listesi", len(json.loads(kv_get(PB.JOBS_KEY))) >= 5)

print("\nHATALI:", bad)
sys.exit(1 if bad else 0)
