"""TikTok (Studio) okuma + iki platformlu oy/rapor testi. Tarayıcı açılmaz: Studio yanıtları sahte.

    uv run python tests/test_tiktok.py
"""
import json
import os
import sys
import tempfile
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

from jarvis.modules import social, tiktok, topics, youtube  # noqa: E402

youtube.get_secret = lambda key: None  # gerçek keyring'deki YouTube girişini kullanma (ağa çıkmasın)
topics.desktop = lambda: __import__("pathlib").Path(tempfile.mkdtemp())
bad = 0


def check(name, cond, extra=""):
    global bad
    bad += not cond
    print("OK  " if cond else "FAIL", name, "" if cond else extra)


now = datetime.now(timezone.utc).replace(microsecond=0)
t_new = int((now - timedelta(hours=30)).timestamp())
t_old = int((now - timedelta(days=3)).timestamp())


def item(i, t, views, vis=1, status=102, desc="Bölüm"):
    return {"item_id": i, "post_time": str(t), "create_time": str(t), "visibility": vis, "status": status,
            "play_count": str(views), "like_count": "256", "comment_count": "4", "share_count": "3",
            "desc": f"{desc} {i}\nA mı B mi? #hikaye"}


ITEMS = {"item_list": [item("111", t_old, 981), item("222", t_new, 17002),
                       item("333", int(now.timestamp()), 5, vis=2),          # gizli: atlanır
                       item("444", int(now.timestamp()), 0, status=1)]}      # yayında değil: atlanır
USER = {"userId": "900", "userBaseInfo": {"UserProfile": {"UserBase": {"NickName": "Seçim Sende",
                                                                        "UniqId": "secimsende"}}}}


def cm(cid, uid, text, likes=0, t=None):
    return {"commentId": cid, "createTime": t or t_new + 60, "likeCount": likes, "text": text,
            "user": {"uid": uid, "nickname": f"kişi{uid}", "uniqueId": f"k{uid}"}}


RAW = [cm("1", "1", "A"), cm("2", "2", "b"), cm("3", "3", "B kesin, teyze haklı", likes=9),
       cm("4", "900", "A")]  # hesap sahibi: beraberlik yoksa sayılmaz

# ── Saf ayrıştırma ──
u = tiktok.parse_user(USER)
check("kullanıcı", u == {"uid": "900", "nickname": "Seçim Sende", "unique_id": "secimsende"}, u)
v = tiktok.parse_latest(ITEMS, "secimsende")
check("son herkese açık + yayında video", v and v["id"] == "222" and v["views"] == 17002, v)
check("başlık ilk satır", v["title"] == "Bölüm 222", v["title"])
check("video linki", v["url"] == "https://www.tiktok.com/@secimsende/video/222", v["url"])
check("yayın zamanı ISO", v["published"].endswith("Z"))
check("hiç herkese açık yok → None", tiktok.parse_latest({"item_list": [item("9", t_new, 1, vis=2)]}) is None)
cl = tiktok.parse_comments(RAW, "900")
check("yorum biçimi", cl[0]["platform"] == "tiktok" and cl[0]["author_id"] == "1" and cl[2]["likes"] == 9, cl[0])
check("sahip işaretli", cl[3]["is_owner"] and not cl[0]["is_owner"])

# ── check_account / refresh (tarayıcı sahte) ──
evaluated = []


class FakePage:
    url = tiktok.SEL["content_url"]

    def evaluate(self, js, arg=None):
        evaluated.append(arg)
        if arg == tiktok.SEL["user_api"]:
            return USER
        assert arg[0] == tiktok.SEL["comments_api"] and arg[1] == "222", arg
        return RAW


@contextmanager
def fake_browser(slug, headless=None):
    yield object()


tiktok._browser = fake_browser
tiktok._open_studio = lambda ctx, slug: (FakePage(), ITEMS)
tiktok._pause = lambda *a, **k: None
tiktok.has_profile = lambda slug: True
tiktok._mark_connected("secim_sende", True)
check("bağlı hesap", tiktok.connected() == ["secim_sende"], tiktok.connected())
snap = tiktok.refresh()
e = snap.get("secim_sende") or {}
check("refresh: video + yorumlar", e.get("video", {}).get("id") == "222" and len(e.get("comment_list", [])) == 4, e)
vt = e.get("votes") or {}
check("TikTok oyu: A 1, B 2, sahip sayılmaz", (vt.get("a"), vt.get("b"), vt.get("platforms")) == (1, 2, ["tiktok"]), vt)
check("KV'ye yazıldı", tiktok.snapshot()["secim_sende"]["user"] == "secimsende")
n = len(evaluated)
tiktok.stats(max_age_min=180)
check("taze kayıt tarayıcı açmaz", len(evaluated) == n)
check("votes=false hesap yorum okumaz", tiktok.accounts()["nedenmis"]["votes"] is False)

# ── Birleşik oy: aynı bölüm (yayınlar 36 saat içinde) ──
yt_video = {"id": "vNew", "published": (now - timedelta(hours=29)).isoformat().replace("+00:00", "Z"),
            "title": "Bölüm 2", "url": "https://youtu.be/vNew", "views": 1234, "likes": 56, "comments": 7}
yt_comments = [{"platform": "youtube", "author_id": "1", "author": "ali", "text": "A", "likes": 0,
                "published": yt_video["published"], "is_owner": False},
               {"platform": "youtube", "author_id": "yt2", "author": "ayse", "text": "A tabii", "likes": 1,
                "published": yt_video["published"], "is_owner": False}]
comb = social.combined_votes("secim_sende", yt_video, yt_comments)
check("iki platform toplanır (YouTube 'ali' ile TikTok uid 1 ayrı hesap)",
      (comb["a"], comb["b"]) == (3, 2) and comb["platforms"] == ["youtube", "tiktok"], comb)
far = {**yt_video, "published": (now - timedelta(days=5)).isoformat().replace("+00:00", "Z")}
only_yt = social.combined_votes("secim_sende", far, yt_comments)
check("farklı bölüm → TikTok eklenmez", only_yt["platforms"] == ["youtube"] and only_yt["a"] == 2, only_yt)

# ── Rapor ──
yt_snap = {"secim_sende": {"video": yt_video, "votes": comb}}
sp, disp = social.report(yt_snap=yt_snap, now=now)
check("sesli: iki platform tek satırda", sp and sp[0].startswith(
    "Seçim Sende: YouTube son videosu 1234 izlenme, 56 beğeni, 7 yorum; TikTok son videosu 17002 izlenme"), sp)
check("ekranda TikTok satırı + link", disp and "- TikTok: [Bölüm 222](https://www.tiktok.com/@secimsende/video/222)"
      in disp[0] and "17.002 izlenme" in disp[0], disp)
check("oy satırı iki platform", "YouTube + TikTok" in disp[0] and "A önde, yüzde 60" in sp[0], (sp, disp))
sp2, disp2 = social.report(yt_snap={}, now=now)
check("YouTube yoksa TikTok tek başına + kendi oyu", sp2 and sp2[0].startswith("Seçim Sende: TikTok son videosu")
      and "B önde" in sp2[0], sp2)
check("youtube.report da TikTok'u gösterir", "TikTok son videosu" in youtube.report(yt_snap, now)[0][0])
check("platform süzgeci", social.report(yt_snap=yt_snap, now=now, platforms=("youtube",))[0][0].endswith("7 yorum."
      " Oylarda A önde, yüzde 60."), social.report(yt_snap=yt_snap, now=now, platforms=("youtube",)))
check("veri yoksa satır yok", social.report(yt_snap={}, tt_snap={}, now=now) == ([], []))

# ── Yönlendirici + özet (YouTube bağlı değil, TikTok bağlı) ──
from jarvis.router import intents  # noqa: E402

rep = intents.route("son videom kaç izlendi")
check("router video_stat TikTok'la", rep and "TikTok son videosu 17002 izlenme" in rep.speak, rep)
rep = intents.route("oylar ne durumda")
check("router oylar TikTok'la", rep and rep.intent == "oylar" and "B önde" in rep.speak and "TikTok" in rep.display, rep)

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
check("sabah özetinde TikTok satırı", "TikTok son videosu" in sp and "- TikTok:" in disp, sp)

# ── Giriş düşmüşse ──
def no_login(ctx, slug):
    raise tiktok.TikTokAuthError("giriş yok")


tiktok._open_studio = no_login
try:
    tiktok.refresh()
    check("giriş yoksa refresh hata yükseltir", False)
except tiktok.TikTokError:
    check("giriş yoksa refresh hata yükseltir, eski veri kalır", tiktok.snapshot()["secim_sende"]["video"]["id"] == "222")

print("\nHATALI:", bad)
sys.exit(1 if bad else 0)
