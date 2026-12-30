"""Video hattı V1–V2 testi: A/B oy sayımı (saf) + YouTube modülü (HTTP, keyring ve OAuth sahte).

    uv run python tests/test_video.py
"""
import json
import os
import sys
import tempfile
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

from jarvis.modules import votes, youtube  # noqa: E402

bad = 0


def check(name, cond, extra=""):
    global bad
    bad += not cond
    print("OK  " if cond else "FAIL", name, "" if cond else extra)


def c(text, author="x", t="2026-11-13T10:00:00Z", likes=0, owner=False, platform="youtube"):
    return {"platform": platform, "author_id": author, "author": author, "text": text, "likes": likes,
            "published": t, "is_owner": owner}


# ── Oy ayrıştırma ──
for text, want in [("A", "A"), ("a", "A"), ("Aaaa", "A"), ("AAAAAAAAAA!!!", "A"), ("bence B", "B"),
                   ("b şıkkı kesin", "B"), ("🅰️", "A"), ("🅱", "B"), ("B!", "B"), ("A mı B mi", None),
                   ("A ama B de olur", None), ("çok güzel olmuş", None), ("ablam izledi", None),
                   ("bbb", "B"), ("ab", None), ("", None), ("Bİ ŞEY DİYECEM", None)]:
    got = votes.parse_vote(text)
    check(f"parse {text!r} → {want}", got == want, f"(gelen {got})")

# ── Sayım kuralları ──
cs = [
    c("A", "ali"), c("A", "ali", t="2026-11-13T10:01:00Z"),            # aynı kişi iki kez → tek oy
    c("AAAAAAA", "spam", t="2026-11-13T10:02:00Z"), c("AAAA", "spam", t="2026-11-13T10:03:00Z"),
    c("B", "veli"), c("A", "veli", t="2026-11-13T11:00:00Z"),          # fikir değiştirdi → son oy A
    c("B çünkü teyze haklı", "ayse", likes=5),
    c("bence B, para önemli", "fatma", likes=2),
    c("A mı B mi", "kanal", owner=True),                                 # belirsiz
    c("B", "kanal", owner=True, t="2026-11-13T12:00:00Z"),              # sahip: beraberlik yoksa sayılmaz, alıntı olmaz
    c("harika bölüm", "zeynep"),                                         # oy yok
    c("Kesinlikle A diyorum", "aile1"),                                  # aile oyu sayılır
]
r = votes.count_votes(cs)
check("A sayısı (ali, spam, veli, aile1)", r.a == 4, r)
check("B sayısı (ayse, fatma; sahip sayılmaz)", r.b == 2, r)
check("yüzdeler 67/33", (r.pct_a, r.pct_b) == (67, 33), r)
check("kazanan A", r.winner == "A")
check("sahibin oyu B", r.owner_vote == "B")
check("tekrar oylar 3 (ali, spam, veli)", r.duplicates == 3, r.duplicates)
check("belirsiz 1", r.ambiguous == 1, r.ambiguous)
check("alıntılar: sahibin değil, gerçek metin, beğeniye göre",
      [q["author"] for q in r.quotes] == ["ayse", "fatma"] and r.quotes[0]["text"] == "B çünkü teyze haklı",
      r.quotes)
tie = votes.count_votes([c("A", "1"), c("B", "2")])
check("eşitlik → kazanan yok", tie.winner is None and tie.summary().endswith("berabere"))
tb = votes.count_votes([c("A", "1"), c("B", "2"), c("B", "kanal", owner=True)])
check("eşitlikte sahibin oyu hakem", tb.winner == "B" and (tb.a, tb.b) == (1, 2) and tb.tiebreak, tb)
tb2 = votes.count_votes([c("A", "1"), c("A", "kanal", owner=True)])
check("beraberlik yoksa sahibin oyu sayılmaz", (tb2.a, tb2.b) == (1, 0) and not tb2.tiebreak and tb2.owner_vote == "A", tb2)
check("boş liste", votes.count_votes([]).summary() == "Henüz oy yok.")
mixed = votes.count_votes([c("A", "u1", platform="youtube"), c("A", "u1", platform="tiktok")])
check("farklı platformdaki aynı ad ayrı hesap", mixed.a == 2)
noauthor = votes.count_votes([{"text": "B"}, {"text": "B "}, {"text": "bence A"}])
check("yazarsız birebir kopya tek oy", (noauthor.a, noauthor.b) == (1, 1), noauthor)

# ── YouTube (sahte HTTP) ──
secrets_store = {"youtube_token_secim_sende": json.dumps({"refresh_token": "r1"})}
youtube.get_secret = secrets_store.get
youtube._client = lambda: {"client_id": "id", "client_secret": "sec"}
now = datetime.now(timezone.utc).replace(microsecond=0)
pub_old = (now - timedelta(days=2)).isoformat().replace("+00:00", "Z")
pub_new = (now - timedelta(hours=30)).isoformat().replace("+00:00", "Z")
requests = []


def fake_http(method, url, data=None, headers=None, timeout=30):
    requests.append((method, url))
    u = urllib.parse.urlparse(url)
    q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
    if url == youtube.TOKEN_URL:
        return 200, {}, json.dumps({"access_token": "tok", "expires_in": 3600}).encode()
    assert headers and headers.get("Authorization") == "Bearer tok"
    name = u.path.rsplit("/", 1)[-1]
    if name == "channels":
        body = {"items": [{"id": "UCsahip", "snippet": {"title": "Seçim Sende"},
                           "contentDetails": {"relatedPlaylists": {"uploads": "UUsahip"}},
                           "statistics": {"subscriberCount": "321"}}]}
    elif name == "playlistItems":
        body = {"items": [{"contentDetails": {"videoId": v}} for v in ("vPriv", "vNew", "vOld")]}
    elif name == "videos":
        def vid(i, pub, privacy, views):
            return {"id": i, "snippet": {"title": f"Bölüm {i}", "publishedAt": pub},
                    "status": {"privacyStatus": privacy},
                    "statistics": {"viewCount": str(views), "likeCount": "56", "commentCount": "7"}}
        body = {"items": [vid("vPriv", now.isoformat(), "private", 0), vid("vNew", pub_new, "public", 1234),
                          vid("vOld", pub_old, "public", 99)]}
    elif name == "commentThreads":
        assert q["videoId"] == "vNew"

        def top(i, author, text, likes=0):
            return {"id": i, "snippet": {"authorDisplayName": author, "authorChannelId": {"value": author},
                                         "textOriginal": text, "likeCount": likes, "publishedAt": pub_new}}
        if "pageToken" not in q:
            body = {"items": [{"snippet": {"topLevelComment": top("1", "ali", "A")},
                               "replies": {"comments": [top("1.1", "UCsahip", "B tabii")]}},
                              {"snippet": {"topLevelComment": top("2", "ayse", "B olsun lütfen", 3)}}],
                    "nextPageToken": "p2"}
        else:
            body = {"items": [{"snippet": {"topLevelComment": top("3", "veli", "aaaa")}}]}
    else:
        return 404, {}, b'{"error": {"message": "yok"}}'
    return 200, {}, json.dumps(body).encode()


youtube._http = fake_http
from jarvis.modules import topics  # noqa: E402
from jarvis.notify import fcm  # noqa: E402

fake_desktop = Path(tempfile.mkdtemp())
topics.desktop = lambda: fake_desktop  # gerçek masaüstüne yazma
notes = []
fcm.send = lambda title, body, channel="sistem", data=None: notes.append((title, body, channel))
check("bağlı hesap sadece secim_sende", youtube.connected() == ["secim_sende"], youtube.connected())
snap = youtube.refresh()
e = snap.get("secim_sende", {})
check("son public video seçildi (private atlandı)", (e.get("video") or {}).get("id") == "vNew", e.get("video"))
check("izlenme okundu", e["video"]["views"] == 1234)
vt = e.get("votes") or {}
check("oy: iki sayfa + yanıtlar, sahip sayılmaz", (vt.get("a"), vt.get("b")) == (2, 1), vt)
check("sahibin oyu işaretli", vt.get("owner_vote") == "B")
check("alıntı sahibin değil", all(q["author"] != "UCsahip" for q in vt.get("quotes", [])), vt.get("quotes"))
check("nedenmis bağlı değil → snapshot'ta yok", "nedenmis" not in snap)
check("KV'ye yazıldı", youtube.snapshot().get("secim_sende", {}).get("channel_id") == "UCsahip")
n_req = len(requests)
youtube.stats(max_age_min=30)
check("taze görüntü tekrar istek atmaz", len(requests) == n_req)

# refresh() yayından 30 saat geçmiş videonun oy dosyasını kendisi yazdı
files = sorted(fake_desktop.glob("Jarvis/oy-*.md"))
text = files[0].read_text(encoding="utf-8") if files else ""
check("30 saat → oy dosyası yazıldı", len(files) == 1 and "A kazandı" in text and "B olsun lütfen" in text
      and '"percent": 67' in text, text[:300])
young = {"secim_sende": {**e, "video": {**e["video"], "id": "genc",
                                         "published": (now - timedelta(hours=20)).isoformat()}}}
check("yayından 20 saat → oy dosyası yazılmaz", youtube.write_vote_files(young, now) == [])
n0 = len(notes)
tied = {"secim_sende": {**e, "video": {**e["video"], "id": "esit"},
                        "votes": {**e["votes"], "a": 2, "b": 2, "pct_a": 50, "pct_b": 50, "winner": None}}}
check("beraberlik → dosya yok, 'yorum at' bildirimi", youtube.write_vote_files(tied, now) == []
      and len(notes) == n0 + 1 and "berabere" in notes[-1][0], notes[-1:])
check("beraberlik bildirimi bir kez", youtube.write_vote_files(tied, now) == [] and len(notes) == n0 + 1)
results = lambda: [n for n in notes if n[0].endswith("oy sonucu")]
check("tek sonuç bildirimi (sosyal)", len(results()) == 1 and results()[0][2] == "sosyal", notes)
check("aynı video için ikinci kez yazılmaz", youtube.write_vote_files(snap, now) == [] and len(results()) == 1)

speak, display = youtube.report(snap, now)
check("sesli satır", speak and speak[0].startswith("Seçim Sende: YouTube son videosu 1234 izlenme, 56 beğeni, 7 yorum."),
      speak)
check("30 saat geçti → oy sesli söylenir", speak and "A önde, yüzde 67" in speak[0], speak)
check("ekranda binlik ayırıcı ve link", display and "1.234 izlenme" in display[0] and "youtu.be/vNew" in display[0],
      display)
sp2, _ = youtube.report(snap, now - timedelta(hours=15))
check("yayından 15 saat → oy sesli söylenmez", sp2 and "Oy" not in sp2[0], sp2)
check("verisi olmayan hesap satırsız", youtube.report({}, now) == ([], []))

# Yönlendirici: bağlı hesapla
from jarvis.router import intents  # noqa: E402

rep = intents.route("son videom kaç izlendi")
check("router video_stat", rep and rep.intent == "video_stat" and "1234 izlenme" in rep.speak, rep)
rep = intents.route("oylar ne durumda")
check("router oylar", rep and rep.intent == "oylar" and "A önde" in rep.speak, rep)

# "YouTube <arama>": bağlıyken ilk video doğrudan açılır
from jarvis.modules import pc  # noqa: E402

opened = []
pc.open_url = lambda u, monitor=None: opened.append(u) or True
_real_http = youtube._http
youtube._http = lambda m, url, data=None, headers=None, timeout=30: (
    (200, {}, json.dumps({"items": [{"id": {"videoId": "ilk1"}}]}).encode()) if "/search?" in url
    else _real_http(m, url, data, headers, timeout))
rep = intents.route("YouTube Dost Kayaoğlu")
check("arama: ilk video açıldı", opened == ["https://www.youtube.com/watch?v=ilk1"], opened)
youtube._http = _real_http

# Özet: hesap satırı selamdan hemen sonra
from jarvis.modules import briefing  # noqa: E402

briefing._calendar_part = lambda now, startup: ([], [])
briefing._school_part = lambda now: ([], [])
import jarvis.config as _jc  # noqa: E402
_real_load = _jc.load_config
def _cfg_social_on(*a, **k):  # yerel config'te video işi kapalı olabilir (16 Ara); test açık varsayar
    c = _real_load(*a, **k); c.youtube.enabled = c.tiktok.enabled = True; return c
_jc.load_config = _cfg_social_on
from jarvis.modules import oneri  # noqa: E402

oneri.uret = lambda now=None: []  # öneriler gerçek posta kutusuna bakıyordu
sp, disp = briefing.build("morning", datetime(2026, 11, 14, 8, 0))
check("sabah özetinde hesap satırı", "Seçim Sende: YouTube son videosu" in sp and "**Seçim Sende**" in disp, sp)

# Token geçersiz → YouTubeAuthError
youtube._access.clear()
youtube._http = lambda *a, **k: (400, {}, b'{"error": "invalid_grant"}')
try:
    youtube.channel("secim_sende")
    check("geçersiz token hata verir", False)
except youtube.YouTubeAuthError:
    check("geçersiz token hata verir", True)
try:
    youtube.refresh()
    check("refresh hatayı yükseltir (tek bildirim için)", False)
except youtube.YouTubeError:
    check("refresh hatayı yükseltir (tek bildirim için)",
          youtube.snapshot()["secim_sende"]["video"]["id"] == "vNew")  # eski veri korunur

# Yükleme: izinli olmayan gizlilik (unlisted) ve 100+ karakter başlık reddedilir, ağ çağrılmaz (public V5'te açık)
calls_before = []
youtube._http = lambda *a, **k: calls_before.append(a) or (500, {}, b"")
for kw in ({"title": "t", "privacy": "unlisted"}, {"title": "x" * 101, "privacy": "public"}):
    try:
        youtube.upload("secim_sende", Path(__file__), **kw)
        check(f"yükleme reddedilir {kw['privacy']}", False)
    except youtube.YouTubeError:
        check(f"yükleme reddedilir ({kw['privacy']}, başlık {len(kw['title'])})", calls_before == [])

print("\nHATALI:", bad)
sys.exit(1 if bad else 0)
