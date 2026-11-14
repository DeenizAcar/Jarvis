"""Video hattı V4 testi: üretim akışı. `claude -p`, npm, git, ffprobe ve bildirim SAHTE; SecimliTiktok geçici klasörde.

    uv run python tests/test_production.py
"""
import dataclasses
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

from jarvis.config import ProductionConfig  # noqa: E402
from jarvis.modules import production as P  # noqa: E402
from jarvis.modules import tiktok, topics, youtube  # noqa: E402
from jarvis.storage.db import kv_get, kv_set  # noqa: E402

bad = 0


def check(name, cond, extra=""):
    global bad
    bad += not cond
    print("OK  " if cond else "FAIL", name, "" if cond else extra)


# ── Sahte ortam ──
REPO = Path(tempfile.mkdtemp()) / "SecimliTiktok"
(REPO / "episodes").mkdir(parents=True)
(REPO / "docs").mkdir()
(REPO / "episodes" / "neden-004.json").write_text(json.dumps(
    {"format": "explainer", "series": "Neden", "folder": "Neden", "episode": 4, "title": "Tokken tatlıya neden yer var?"}),
    encoding="utf-8")
(REPO / "episodes" / "tm-s01e03a.json").write_text(json.dumps(
    {"series": "Teyzenin Mutfağı", "folder": "Mutfak", "episode": 3, "title": "Fiyat Savaşı"}), encoding="utf-8")
topics.desktop = lambda: REPO.parent  # konu dosyası notu geçici klasöre

CFG = {"c": ProductionConfig(enabled=True, repo=str(REPO), check_hours="")}
P.cfg = lambda: CFG["c"]
P.LOG_DIR = REPO.parent / "logs"
P._accounts = lambda: {"secim_sende": {"name": "Seçim Sende", "votes": True},
                       "nedenmis": {"name": "Nedenmiş", "votes": False}}
P.claude_args = lambda model=None, max_turns=None: ["claude.exe", "-p"]
from jarvis.config import PublishConfig  # noqa: E402

PUB = {"c": PublishConfig(enabled=False)}  # yerel config.toml'dan bağımsız; V5 bağlantısı sonda denenir
P._publish_cfg = lambda: PUB["c"]

SENT = []
import jarvis.notify.fcm as fcm  # noqa: E402

fcm.send = lambda title, body, channel="sistem", data=None: SENT.append((channel, title, body))

STATE = {"dirty": [], "validate_rc": 0, "validate_out": "Hata yok, 1 uyarı.", "commits": [], "duration": 45.0,
         "claude_calls": 0}


def fake_run(cmd, timeout=300):
    out, rc = "", 0
    if cmd[0] == "npm":
        rc, out = STATE["validate_rc"], STATE["validate_out"]
    elif cmd[0] == "git":
        if cmd[1] == "status":
            out = "\n".join(STATE["dirty"])
        elif cmd[1] == "ls-files":
            out = "episodes/neden-004.json\nepisodes/tm-s01e03a.json\n"
        elif cmd[1] == "diff":
            out = "episodes/x.json\n"
        elif cmd[1] == "commit":
            STATE["commits"].append(cmd[3])
        elif cmd[1] == "rev-parse":
            out = "abc1234"
    elif cmd[0].endswith("ffprobe.exe"):
        out = str(STATE["duration"])
    return subprocess.CompletedProcess(cmd, rc, out, "")


P._run = fake_run


def write_outputs(ep_id, ep, mp4_size=300_000):
    (REPO / "episodes" / f"{ep_id}.json").write_text(json.dumps(ep, ensure_ascii=False), encoding="utf-8")
    folder = REPO / f"{ep.get('folder') or ep['series']}-Bölümler" / f"E{ep['episode']}"
    folder.mkdir(parents=True, exist_ok=True)
    base = f"{ep['series']}-E{ep['episode']}"
    for name in [f"{base}.mp4", f"{base}-youtube.mp4"]:
        (folder / name).write_bytes(b"0" * mp4_size)
    for name in [f"{base}-thumbnail.png", f"{base}-youtube-thumbnail.png", "açıklama.txt", "youtube.txt"]:
        (folder / name).write_text("x", encoding="utf-8")


BEHAVIOR = {"fn": None}


def fake_claude(prompt, args, timeout, log_path):
    STATE["claude_calls"] += 1
    STATE["last_prompt"] = prompt
    ep_id, ok, problems = BEHAVIOR["fn"](prompt)
    return {"is_error": False, "num_turns": 30, "duration_ms": 600_000,
            "structured_output": {"ok": ok, "episode_id": ep_id, "summary": "yazıldı", "problems": problems}}


P._run_claude = fake_claude


def approve_topic(q):
    items = topics.approved()
    items.append({"q": q, "approved": "2026-11-14T10:00:00", "status": "bekliyor"})
    kv_set(topics.APPROVED_KEY, json.dumps(items, ensure_ascii=False))


def topic_status(q):
    return next(a["status"] for a in topics.approved() if a["q"] == q)


D1 = datetime(2026, 11, 14, 12, 0)
D2 = D1 + timedelta(days=1)
D3 = D1 + timedelta(days=2)

# ── Komut satırı argümanları (gerçek claude_args) ──
import importlib  # noqa: E402

real = importlib.reload(P) if False else None  # noqa: F841 (gerçek fonksiyonu aşağıda modülden okuyoruz)
from jarvis.modules.production import ALLOWED_TOOLS, DISALLOWED_TOOLS  # noqa: E402

check("izinlerde commit/push yok", not any("commit" in t or "push" in t for t in ALLOWED_TOOLS))
check("push/commit/.env açıkça yasak", {"Bash(git push:*)", "Bash(git commit:*)", "Read(.env)"} <= set(DISALLOWED_TOOLS))
check("serbest Bash yok", "Bash" not in ALLOWED_TOOLS and not any(t in ("Bash(*)", "Bash(npm:*)") for t in ALLOWED_TOOLS))

# ── Kapalıyken hiçbir şey olmaz ──
approve_topic("Süt neden kesilir?")
CFG["c"] = dataclasses.replace(CFG["c"], enabled=False)
ok, msg = P.start("nedenmis", background=False, now=D1)
check("kapalı: başlamaz", not ok and "kapalı" in msg, msg)
check("kapalı: on_approved açıklar", "kapalı" in P.on_approved())
check("kapalı: run_due bir şey yapmaz", not P.run_due(D1)[0])
check("kapalı: Claude çağrılmadı", STATE["claude_calls"] == 0)
CFG["c"] = dataclasses.replace(CFG["c"], enabled=True)

# ── Kuru çalıştırma: Claude çağrılmaz ──
dry = P.dry_run("nedenmis", now=D1)
check("kuru: başlardı + yeni id", "Başlardı" in dry and "neden-005" in dry and "(E5)" in dry, dry[:300])
check("kuru: komut metninde soru aynen", '"Süt neden kesilir?"' in dry)
check("kuru: komut metni commit'i yasaklıyor", "`git commit` ve `git push` YAPMA" in dry)
check("kuru: Claude çağrılmadı, iş kaydı yok", STATE["claude_calls"] == 0 and P.jobs() == [])


# ── Neden: başarılı üretim ──
def good_neden(prompt):
    write_outputs("neden-005", {"format": "explainer", "series": "Neden", "folder": "Neden", "episode": 5,
                                "title": "Süt neden kesilir?", "sources": ["Fox, P. F. (2015) Dairy Chemistry."]})
    return "neden-005", True, []


BEHAVIOR["fn"] = good_neden
ok, msg = P.start("nedenmis", background=False, now=D1)
j = P.jobs()[-1]
check("neden: başladı", ok and "başladım" in msg, msg)
check("neden: bitti", j["status"] == "bitti", j)
check("neden: konu bitti", topic_status("Süt neden kesilir?") == "bitti")
check("neden: commit Jarvis'ten", len(STATE["commits"]) == 1 and "Jarvis otomatik üretim" in STATE["commits"][0],
      STATE["commits"])
check("neden: sosyal bildirimi", SENT and SENT[-1][0] == "sosyal" and "hazır" in SENT[-1][1], SENT)
check("neden: paylaşım kapalıyken mesajda yazar", "Paylaşım kapalı" in j["result"], j.get("result"))

# ── Günde 1 video hesap başına ──
approve_topic("Deniz neden tuzlu?")
_, why = P.check_start("nedenmis", D1)
check("günlük sınır: aynı gün ikinci Neden yok", "bugünkü video zaten" in why, why)
check("günlük sınır: başka hesap etkilenmez", P.done_today("secim_sende", D1) == 0)


# ── Neden: başlık onaylanan soru değil → hata, sistem bildirimi, kendiliğinden tekrar yok ──
def wrong_title(prompt):
    write_outputs("neden-006", {"format": "explainer", "series": "Neden", "folder": "Neden", "episode": 6,
                                "title": "Denizler neden mavi?", "sources": ["x"]})
    return "neden-006", True, []


BEHAVIOR["fn"] = wrong_title
calls = STATE["claude_calls"]
ok, _ = P.start("nedenmis", background=False, now=D2)
j = P.jobs()[-1]
check("yanlış başlık: hata", j["status"] == "hata" and "Başlık onaylanan soru değil" in j["error"], j.get("error"))
check("yanlış başlık: konu hata", topic_status("Deniz neden tuzlu?") == "hata")
check("yanlış başlık: sistem bildirimi", SENT[-1][0] == "sistem", SENT[-1])
check("yanlış başlık: commit yok", len(STATE["commits"]) == 1)
ok2, why = P.check_start("nedenmis", D2)
check("hata kendiliğinden tekrar denenmez", ok2 is None and "bekleyen konu yok" in why, why)
check("başarısız iş günlük sınırı doldurmaz", P.done_today("nedenmis", D2) == 0)

# ── Tekrar dene ──
check("tekrar dene: 1 iş", P.retry_failed() == 1)
check("tekrar dene: konu yine bekliyor", topic_status("Deniz neden tuzlu?") == "bekliyor")
STATE["dirty"] = ["?? episodes/neden-006.json"]  # önceki denemenin yarım dosyası
job, why = P.check_start("nedenmis", D2)
check("tekrar dene: aday yine var (yarım dosya kabul)", job and job["q"] == "Deniz neden tuzlu?", why)
check("tekrar dene: aynı bölüm adı", job and job["episode_id"] == "neden-006", job)
check("tekrar dene: komut metni yarım dosyayı söyler", job and "YENİDEN DENEME" in P.build_prompt(job))
STATE["dirty"] = ["?? episodes/neden-006.json", " M package.json"]
check("tekrar dene: üretim dışı değişiklik varsa başlamaz", P.check_start("nedenmis", D2)[0] is None)
STATE["dirty"] = []
check("tekrar dene ikinci kez: yeni iş yok", P.retry_failed() == 0)


# ── validate hatası ──
def good_tuzlu(prompt):
    write_outputs("neden-006", {"format": "explainer", "series": "Neden", "folder": "Neden", "episode": 6,
                                "title": "Deniz neden tuzlu?", "sources": ["x"]})
    return "neden-006", True, []


BEHAVIOR["fn"] = good_tuzlu
STATE["validate_rc"], STATE["validate_out"] = 1, "2 hata, 0 uyarı."
P.start("nedenmis", background=False, now=D2)
check("validate hatası → hata", "validate hata verdi" in P.jobs()[-1].get("error", ""), P.jobs()[-1])
STATE["validate_rc"], STATE["validate_out"] = 0, "⚠ satırın sesi yok (ses 9/10)\nHata yok, 2 uyarı."
P.retry_failed()
P.start("nedenmis", background=False, now=D2)
check("sesi eksik satır → hata", "sesi olmayan" in P.jobs()[-1].get("error", ""), P.jobs()[-1].get("error"))
STATE["validate_out"] = "Hata yok, 1 uyarı."

# ── Süre aralık dışı + eksik dosya ──
P.retry_failed()
STATE["duration"] = 120.0
P.start("nedenmis", background=False, now=D2)
check("süre dışı → hata", "süresi 120.0" in P.jobs()[-1].get("error", ""), P.jobs()[-1].get("error"))
STATE["duration"] = 45.0
P.retry_failed()


def overwrite(prompt):
    write_outputs("neden-004", {"format": "explainer", "series": "Neden", "folder": "Neden", "episode": 4,
                                "title": "Deniz neden tuzlu?", "sources": ["x"]})
    return "neden-004", True, []


BEHAVIOR["fn"] = overwrite
P.start("nedenmis", background=False, now=D2)
check("commit'li bölümün üstüne yazma reddedilir", "yeni değil" in P.jobs()[-1].get("error", ""),
      P.jobs()[-1].get("error"))
BEHAVIOR["fn"] = good_tuzlu
P.retry_failed()
P.start("nedenmis", background=False, now=D2)
check("sonunda bitti", P.jobs()[-1]["status"] == "bitti" and topic_status("Deniz neden tuzlu?") == "bitti",
      P.jobs()[-1])

# ── Claude "bitiremedim" derse ──
approve_topic("Köpekler neden uluyor?")


def gave_up(prompt):
    return "neden-007", False, ["yeni ikon gerekiyor (motor işi)"]


BEHAVIOR["fn"] = gave_up
P.start("nedenmis", background=False, now=D3)
check("Claude bitiremedi → hata", P.jobs()[-1]["status"] == "hata", P.jobs()[-1])

# ── Repo kirliyse başlamaz ──
P.retry_failed()
STATE["dirty"] = [" M package.json"]
_, why = P.check_start("nedenmis", D3)
check("kirli repo: başlamaz", "commit'lenmemiş" in why and "package.json" in why, why)
STATE["dirty"] = []

# ── Yarım kalan iş (servis yeniden başladı) ──
items = P.jobs()
items.append({"id": "eski", "account": "nedenmis", "name": "Nedenmiş", "kind": "neden", "source_key": "konu:Köpekler neden uluyor?",
              "q": "Köpekler neden uluyor?", "status": "uretimde", "started": D3.isoformat()})
P._save(items)
P._thread = None
check("yarım kalan iş: running() None", P.running() is None)
check("yarım kalan iş: hata oldu", next(j for j in P.jobs() if j["id"] == "eski")["status"] == "hata")

# ── Hikâye: oy kuralları ──
now = datetime.now(timezone.utc)
VID = {"id": "vid9", "title": "Fiyat Savaşı | Teyzenin Mutfağı 3", "url": "https://youtu.be/vid9",
       "published": (now - timedelta(hours=30)).isoformat()}


def set_votes(votes, published=None):
    v = {**VID, "published": published or VID["published"]}
    youtube.snapshot = lambda: {"secim_sende": {"video": v, "votes": votes}}
    tiktok.snapshot = lambda: {}


QUOTES = [{"author": "zuluwyz", "text": "Bence A, yarışma olursa mahalle karışır!", "vote": "A", "platform": "youtube", "likes": 3}]
WIN = {"a": 7, "b": 3, "pct_a": 70, "pct_b": 30, "winner": "A", "quotes": QUOTES, "platforms": ["youtube", "tiktok"]}

set_votes({**WIN, "a": 0, "b": 0, "pct_a": 0, "pct_b": 0, "winner": None, "quotes": []})
check("hikâye: oy yok → devam yok", "oy almadı" in P.candidate("secim_sende")[1])
set_votes({**WIN, "a": 3, "b": 3, "pct_a": 50, "pct_b": 50, "winner": None})
check("hikâye: berabere → bekler", "berabere" in P.candidate("secim_sende")[1])
set_votes(WIN, published=(now - timedelta(hours=5)).isoformat())
check("hikâye: 24 saat dolmadı → bekler", "24 saat" in P.candidate("secim_sende")[1])
set_votes(WIN)
job, why = P.check_start("secim_sende")
check("hikâye: aday var", job and job["kind"] == "hikaye", why)
prompt = P.build_prompt(job)
check("hikâye: komut metninde yüzdeler ve gerçek yorum", "A %70 (7 oy)" in prompt and "zuluwyz" in prompt
      and "AYNEN 70 / 30" in prompt, prompt[:400])


def story(comment_text):
    def fn(prompt):
        write_outputs("tm-s01e04", {"series": "Teyzenin Mutfağı", "folder": "Mutfak", "episode": 4, "title": "Yemek Yarışı",
                                    "previousResult": {"question": "Nermin Teyze ne yapmalı?", "winner": "A",
                                                       "options": [{"key": "A", "label": "Yarış", "percent": 70},
                                                                   {"key": "B", "label": "Barış", "percent": 30}],
                                                       "comments": [{"user": "zuluwyz", "text": comment_text}]}})
        return "tm-s01e04", True, []
    return fn


STATE["duration"] = 82.0
BEHAVIOR["fn"] = story("Hiç kimse B demesin, A en iyisi!!")  # uydurma yorum
P.start("secim_sende", background=False)
check("hikâye: uydurma yorum → hata", "Gerçek olmayan yorum" in P.jobs()[-1].get("error", ""), P.jobs()[-1].get("error"))
check("hikâye: başarısız video kendiliğinden tekrar denenmez", "zaten denendi" in P.candidate("secim_sende")[1])
(REPO / "episodes" / "tm-s01e04.json").unlink()
P.retry_failed()
BEHAVIOR["fn"] = story("Bence A yarışma olursa mahalle karışır")  # hafif noktalama farkı: kabul
P.start("secim_sende", background=False)
check("hikâye: bitti", P.jobs()[-1]["status"] == "bitti", P.jobs()[-1].get("error"))
check("hikâye: aynı video için ikinci devam yok", "zaten denendi" in P.candidate("secim_sende")[1])

# ── V5: paylaşım açıksa bitmiş üretim paylaşıma gider, "hazır" bildirimi yerine paylaşımınki ──
from jarvis.modules import publish  # noqa: E402

PUB["c"] = PublishConfig(enabled=True, delay_minutes=15)
scheduled = []
publish.schedule_from_production = lambda job: scheduled.append(job) or {"id": "x"}


def good_gok(prompt):
    j = P.jobs()[-1]
    write_outputs(j["episode_id"], {"format": "explainer", "series": "Neden", "folder": "Neden", "episode": j["episode"],
                          "title": j["q"], "sources": ["Bohren (2006) Atmospheric Optics."]})
    return j["episode_id"], True, []


approve_topic("Gök neden mavi?")
STATE["duration"] = 45.0
BEHAVIOR["fn"] = good_gok
SENT.clear()
P.start("nedenmis", background=False, now=D1 + timedelta(days=5))
j = P.jobs()[-1]
check("V5: üretim bitti ve paylaşıma verildi", j["status"] == "bitti" and scheduled and scheduled[-1]["id"] == j["id"]
      and scheduled[-1]["info"]["folder"], j)
check("V5: mesajda '15 dk sonra paylaşılacak'", "15 dk sonra paylaşılacak" in j["result"], j["result"])
check("V5: ayrıca 'hazır' bildirimi yok", not any("hazır" in s[1] for s in SENT), SENT)
publish.schedule_from_production = lambda job: (_ for _ in ()).throw(publish.PublishError("eksik dosya"))
P._schedule_publish(j)
check("V5: planlanamazsa 'sistem' bildirimi", SENT and SENT[-1][0] == "sistem" and "eksik dosya" in SENT[-1][2], SENT)
PUB["c"] = PublishConfig(enabled=False)

# ── Yönlendirici ──
from jarvis.router.intents import route  # noqa: E402

speak = route("üretim ne durumda").speak
check("router: üretim durumu", "Son üretim" in speak or "üretiliyor" in speak, speak)
started_with = []
P.start = lambda slug, background=True, now=None: (started_with.append(slug) or True,
                                                   "Tamam, başladım: Nedenmiş için X. Bitince haber veririm.")
topics.mark_shown(["Kar neden beyaz?", "Ay neden parlar?"])
r = route("ikinciyi yap")
check("router: onay → üretim başlar", r.intent == "konu_sec" and "başladım" in r.speak and started_with == ["nedenmis"],
      r.speak)
check("router: sıradaki videoyu yap", route("sıradaki videoyu yap").intent == "uretim_baslat")
check("router: üretimi tekrar dene", route("üretimi tekrar dene").intent == "uretim_tekrar")
check("router: 'video hazır mı'", route("video hazır mı").intent == "uretim_durum")

print("\n" + ("Hepsi geçti." if not bad else f"{bad} hata."))
sys.exit(1 if bad else 0)
