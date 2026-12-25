"""Video hattı V4: üretim. Onaylanan Neden? konusu ya da hikâyede kazanan oy → SecimliTiktok'ta yeni bölüm.

Akış (SecimliTiktok `docs/JARVIS_BRIEF.md` §3, `docs/WORKFLOW.md` §1):
1. Aday: Nedenmiş için `topics_approved`'daki ilk "bekliyor" konu; Seçim Sende için son videonun oyu
   (yayından 24 saat geçmiş, en az bir oy, kazanan belli). Oy almamış / berabere hikâyenin devamı çıkmaz.
2. Kurallar: hesap başına günde en çok `daily_per_account` video; aynı anda tek üretim; başarısız kaynak
   kendiliğinden tekrar denenmez (kota), Deniz "üretimi tekrar dene" der.
3. Kısıtlı `claude -p` (Sonnet, cwd SecimliTiktok, `--restricted`, `--permission-mode dontAsk`): yalnızca
   episodes/ + docs/PROGRESS.md + src/illustrations/ yazar, yalnızca `npm run validate|tts|render|typecheck|frames|cover`,
   Remotion'un ffmpeg'i ve git okuma komutlarını çalıştırır. **Commit ve push Claude'da yok.**
4. Jarvis kendisi doğrular: bölüm JSON'u (Neden: soru kalıbı başlıkta, kaynak var; hikâye: `previousResult`
   yüzdeleri/kazanan oyla aynı, yorumlar gerçek), `npm run validate` (0 hata, sesi eksik satır yok), çıktı klasörü
   (iki mp4 + kapaklar + açıklamalar, süre aralıkta). Geçerse commit'i Jarvis atar (push yok).
5. Durum KV `production_jobs`; konu `topics_approved` status: bekliyor → uretimde → bitti | hata.
   Bitince "sosyal", başarısızsa "sistem" bildirimi. `[publish] enabled` ise bitmiş bölüm V5 paylaşımına gider
   (`publish.py`: "15 dk sonra paylaşılacak · İptal", sonra YouTube + TikTok).

    uv run --no-sync python -m jarvis.modules.production kuru [hesap]     # ne yapılacağını gösterir, Claude çağrılmaz
    uv run --no-sync python -m jarvis.modules.production durum
    uv run --no-sync python -m jarvis.modules.production izin-testi       # haiku ile izinlerin tuttuğunu dener (az kota)
    uv run --no-sync python -m jarvis.modules.production baslat <hesap> --gercek
"""

from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess
import threading
import time
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path

from jarvis.config import LOCAL_DIR, load_config
from jarvis.storage.db import kv_get, kv_set

log = logging.getLogger("jarvis.production")

JOBS_KEY = "production_jobs"
LOG_DIR = LOCAL_DIR / "logs" / "production"
VOTE_HOURS = 24  # hikâyede oy, yayından bu kadar sonra kesinleşir (SecimliTiktok: sayım 24 saatte)
DURATION = {"neden": (25, 65), "hikaye": (55, 110)}  # sn, brief §6 (biraz paylı)
FFMPEG = "node_modules/@remotion/compositor-win32-x64-msvc/ffmpeg.exe"
FFPROBE = "node_modules/@remotion/compositor-win32-x64-msvc/ffprobe.exe"
_ID = re.compile(r"^[a-z0-9][a-z0-9-]{1,40}$")

# Claude'un kullanabileceği araçlar (dontAsk: listede olmayan her şey reddedilir).
ALLOWED_TOOLS = [
    "Read", "Glob", "Grep",
    "Write(episodes/**)", "Edit(episodes/**)",
    "Edit(docs/PROGRESS.md)",
    "Write(src/illustrations/**)", "Edit(src/illustrations/**)",
    "Bash(npm run validate:*)", "Bash(npm run tts:*)", "Bash(npm run render:*)", "Bash(npm run typecheck)",
    "Bash(npm run frames:*)", "Bash(npm run cover:*)",
    "Bash(mkdir -p out/chk)", f"Bash({FFMPEG}:*)", f"Bash({FFPROBE}:*)",
    "Bash(git status:*)", "Bash(git diff:*)", "Bash(git log:*)",
]
DISALLOWED_TOOLS = ["Bash(git push:*)", "Bash(git commit:*)", "Bash(git reset:*)", "Bash(git checkout:*)",
                    "Read(.env)", "Read(.env.*)", "WebFetch", "WebSearch"]
TOOLS = "Read,Write,Edit,Glob,Grep,Bash"
# Jarvis'in commit'e kattığı yollar (başkası değiştiyse dokunmaz, raporlar)
COMMIT_PATHS = ["episodes", "docs/PROGRESS.md", "src/illustrations"]

RESULT_SCHEMA = {
    "type": "object",
    "properties": {
        "ok": {"type": "boolean"},
        "episode_id": {"type": "string"},
        "summary": {"type": "string"},
        "problems": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["ok", "episode_id", "summary", "problems"],
    "additionalProperties": False,
}

_lock = threading.Lock()
_thread: threading.Thread | None = None


class ProductionError(Exception):
    pass


def cfg():
    return load_config().production


def repo() -> Path:
    return Path(cfg().repo)


# ── İş kaydı ──────────────────────────────────────────────────────────────────

def jobs() -> list[dict]:
    return json.loads(kv_get(JOBS_KEY) or "[]")


def _save(items: list[dict]) -> None:
    kv_set(JOBS_KEY, json.dumps(items[-50:], ensure_ascii=False))


def _update(job_id: str, **fields) -> dict:
    items = jobs()
    for j in items:
        if j["id"] == job_id:
            j.update(fields)
            _save(items)
            return j
    raise KeyError(job_id)


def running() -> dict | None:
    """Süren iş. Kayıtta "uretimde" görünüp bu süreçte iş parçacığı yoksa (servis yeniden başladı) hata sayılır."""
    for j in jobs():
        if j["status"] == "uretimde":
            if _thread is not None and _thread.is_alive():
                return j
            _finish(j, False, "Üretim yarım kaldı (servis yeniden başladı ya da süreç öldü).", notify=False)
    return None


def _today(now: datetime) -> str:
    return now.date().isoformat()


def done_today(slug: str, now: datetime | None = None) -> int:
    now = now or datetime.now()
    return sum(1 for j in jobs() if j["account"] == slug and j["started"][:10] == _today(now)
               and j["status"] in ("uretimde", "bitti"))


def _tried(source_key: str) -> bool:
    """Bu kaynak (konu / video) için iş var mı (tekrar dene işaretli başarısızlar hariç)."""
    return any(j["source_key"] == source_key and not (j["status"] == "hata" and j.get("retry")) for j in jobs())


# ── Adaylar ───────────────────────────────────────────────────────────────────

def _accounts() -> dict[str, dict]:
    from jarvis.modules import social

    return social.accounts()


def _hours_since(iso: str, now: datetime) -> float:
    t = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    if t.tzinfo is None:
        t = t.astimezone()
    return (now.astimezone() - t).total_seconds() / 3600


def candidate(slug: str, now: datetime | None = None) -> tuple[dict | None, str]:
    """(iş taslağı, neden yok açıklaması). Günlük sınıra bakmaz."""
    now = now or datetime.now()
    acc = _accounts().get(slug)
    if acc is None:
        return None, f"{slug} diye bir hesap yok."
    name = acc.get("name", slug)
    if not acc.get("votes"):  # Neden? serisi: onaylanan konu
        from jarvis.modules import topics

        for a in topics.approved("bekliyor"):
            key = "konu:" + a["q"]
            if not _tried(key):
                return {"account": slug, "name": name, "kind": "neden", "source_key": key, "q": a["q"]}, ""
        return None, f"{name} için onaylanmış, sırada bekleyen konu yok."
    # Seçimli hikâye: son videonun oyu
    from jarvis.modules import social, tiktok, youtube

    yt = youtube.snapshot().get(slug)
    tt = tiktok.snapshot().get(slug)
    vt, video = social.account_votes(yt if (yt or {}).get("video") else None, tt if (tt or {}).get("video") else None)
    if not video:
        return None, f"{name} için son video bilgisi yok."
    key = "video:" + video["id"]
    if _tried(key):
        return None, f"{name}: {video['title']} için devam bölümü zaten denendi."
    if not vt or not vt["a"] + vt["b"]:
        return None, f"{name}: son video oy almadı, devam bölümü çıkmaz."
    if _hours_since(video["published"], now) < VOTE_HOURS:
        return None, f"{name}: oylar yayından 24 saat sonra kesinleşiyor."
    if vt["winner"] is None:
        return None, f"{name}: oylar berabere; kendi kanalından hakem yorumu atınca devam eder."
    return {"account": slug, "name": name, "kind": "hikaye", "source_key": key,
            "video": {k: video.get(k) for k in ("id", "title", "url", "published")},
            "votes": {k: vt.get(k) for k in ("a", "b", "pct_a", "pct_b", "winner", "quotes", "platforms")}}, ""


# ── Bölüm numarası (Neden) ───────────────────────────────────────────────────

def _episodes() -> dict[str, dict]:
    out = {}
    for p in (repo() / "episodes").glob("*.json"):
        try:
            out[p.stem] = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    return out


def next_neden() -> tuple[str, int]:
    eps = _episodes()
    nums = [int(m.group(1)) for k in eps if (m := re.match(r"neden-(\d+)$", k))]
    ep_nums = [e.get("episode", 0) for e in eps.values() if e.get("format") == "explainer"]
    n = max(nums + [0]) + 1
    return f"neden-{n:03d}", max(ep_nums + [n - 1]) + 1


# ── Komut metni ───────────────────────────────────────────────────────────────

_COMMON = """Sen SecimliTiktok'un yönetici oturumusun (docs/WORKFLOW.md §1). Seni Deniz'in asistanı Jarvis otomatik
çağırdı: kullanıcıya soru SORAMAZSIN. Belirsiz noktada makul varsayım yap, docs/PROGRESS.md'ye yaz, devam et.

Önce oku: CLAUDE.md, docs/WORKFLOW.md, docs/WRITING_EPISODES.md, docs/PROGRESS.md, docs/JARVIS_BRIEF.md (§1–3, §6).
"""

_STEPS = """Adımlar (docs/JARVIS_BRIEF.md §3 ve §6, "bitti" ölçütü):
1. `npm run validate -- {id}` → 0 hata olana kadar düzelt.
2. `npm run tts -- episodes/{id}.json` → sonra tekrar validate: "satırın sesi yok" uyarısı kalmamalı.
3. `npm run render -- {id}` (iki platform).
4. Kare kontrolü: `mkdir -p out/chk`, sonra HER KARE İÇİN AYRI komut (döngü, `&&`, `;`, boru yok):
   `{ffmpeg} -y -loglevel error -ss <sn> -i "<mp4 yolu>" -frames:v 1 -vf scale=480:-1 out/chk/{id}_<sn>.png`
   3–5 kare al (açılış, ortalar, son/seçim ekranı), Read ile bak. Sorun varsa düzelt, yeniden render al.
5. docs/PROGRESS.md'ye kısa not ekle ("Jarvis otomatik üretti", tarih, süre, çıktı klasörü, bakılacaklar).

Kurallar:
- `git commit` ve `git push` YAPMA: Jarvis doğruladıktan sonra commit'i kendisi atar. Hiçbir şey yükleme/paylaşma.
- Yalnızca şunlar izinli: episodes/, docs/PROGRESS.md, src/illustrations/ (yeni ikon gerekirse, sonra
  `npm run typecheck`) yazmak; `npm run validate|tts|render|typecheck|frames|cover`; yukarıdaki ffmpeg/ffprobe;
  `git status|diff|log`. Başka komut deneme; reddedilen bir şeyi farklı yoldan zorlama.
- Motor işi (yeni sahne/beat/karakter) gerekirse YAPMA: ok=false, problems'a yaz.
- Uydurma yorum, uydurma oy, uydurma kaynak YOK.

Bitince sonucu ver: ok (her şey bitti mi), episode_id ("{id}" gibi), summary (Türkçe 1–2 cümle: konu/olay, süre),
problems (Deniz'in bakması gerekenler; yoksa boş liste)."""


def build_prompt(job: dict) -> str:
    ffmpeg = FFMPEG
    leftover = ""
    if job.get("leftover"):
        leftover = ("\nNot: bu bir YENİDEN DENEME. Önceki denemeden kalan, commit'lenmemiş dosyalar: "
                    + ", ".join(job["leftover"]) + ". Onları baştan yazma; oku, sorunları düzelt, eksik adımları tamamla.\n")
    if job["kind"] == "neden":
        ep_id, n = job["episode_id"], job["episode"]
        body = f"""Görev: "Neden?" serisinin yeni bölümü (hesap Nedenmiş). Deniz bu soruyu onayladı, kalıbı AYNEN kullan:
    "{job['q']}"
- Dosya: episodes/{ep_id}.json, "format": "explainer", "series": "Neden", "folder": "Neden", "episode": {n},
  "title": "{job['q']}" (soru kalıbı başlıkta, açıklamanın ilk cümlesinde, soru kartında ve seslendirmede geçer).
- Yapı ve ton son Neden bölümleriyle aynı (episodes/neden-*.json). Süre 30–60 sn.
- `sources` dolu (yıl + dergi + yazar), bilgi temkinli; sağlık/tedavi/ilaç/diyet vaadi yok.
- Mümkünse mevcut ikonları kullan (src/illustrations/ids.ts).
"""
        steps = _STEPS.format(id=ep_id, ffmpeg=ffmpeg)
    else:
        v, vt = job["video"], job["votes"]
        quotes = "\n".join(f"    - {q['author']} ({q['vote']}): {q['text']}" for q in vt.get("quotes") or []) or "    (yok)"
        body = f"""Görev: "Seçim Sende" hesabındaki hikâyenin bir sonraki bölümü. Oylanan son video:
    {v['title']} ({v['url']}, yayın {v['published'][:10]})
Bu videonun hangi bölüm olduğunu episodes/ ve docs/PROGRESS.md'den bul (ör. Teyzenin Mutfağı ya da Çırak) ve onun
DEVAMINI yaz. Oy sonucu (Jarvis saydı; platformlar: {', '.join(vt.get('platforms') or ['youtube'])}):
    A %{vt['pct_a']} ({vt['a']} oy) · B %{vt['pct_b']} ({vt['b']} oy) → kazanan {vt['winner']}
Videoda gösterilebilecek gerçek yorumlar (yalnızca bunlar; hafif noktalama olur, anlam değişmez):
{quotes}
- Yeni bölüm kazanan seçenekle ({vt['winner']}) devam eder. `previousResult`: soru ve seçenek adları önceki bölümün
  `choice` beat'inden, yüzdeler AYNEN {vt['pct_a']} / {vt['pct_b']}, "winner": "{vt['winner']}", "comments" yalnızca yukarıdakilerden
  (yorum yoksa boş liste). Bölüm id'si serinin adlandırmasını izler (ör. tm-s01e04), dosya episodes/<id>.json, "draft" yok.
- HUD sürekliliği önceki bölümün sonundan; PROGRESS'teki "Yön notları"na uy. Süre 65–100 sn.
- Bölüm sonunda yorum teşviki satırı + A/B seçim ekranı; açıklamada "Tamamen kurgusal interaktif hikâyedir."
"""
        steps = _STEPS.format(id="<id>", ffmpeg=ffmpeg)
    return _COMMON + "\n" + body + leftover + "\n" + steps


def claude_args(model: str | None = None, max_turns: int | None = None) -> list[str]:
    from jarvis.brain.claude_bridge import find_claude

    c = cfg()
    args = [str(find_claude(load_config().brain.claude_path)), "-p",
            "--output-format", "json",
            "--json-schema", json.dumps(RESULT_SCHEMA),
            "--restricted",
            "--tools", TOOLS,
            "--allowedTools", *ALLOWED_TOOLS,
            "--disallowedTools", *DISALLOWED_TOOLS,
            "--permission-mode", "dontAsk",
            "--strict-mcp-config",
            "--disable-slash-commands",
            "--model", model or c.model,
            "--max-turns", str(max_turns or c.max_turns)]
    if c.effort and not model:
        args += ["--effort", c.effort]
    return args


# ── Çalıştırma (testlerde değiştirilir) ──────────────────────────────────────

def _run_claude(prompt: str, args: list[str], timeout: int, log_path: Path) -> dict:
    """claude -p'yi SecimliTiktok'ta çalıştırır; JSON sonucunu döner. Süre aşılırsa süreç ağacı öldürülür."""
    from jarvis.brain.claude_bridge import _child_env

    log_path.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(args, cwd=repo(), env=_child_env(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        out, err = proc.communicate(prompt.encode("utf-8"), timeout=timeout)
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        proc.communicate()
        raise ProductionError(f"Claude {timeout // 60} dakikada bitiremedi, durduruldu.")
    stdout, stderr = out.decode("utf-8", "replace"), err.decode("utf-8", "replace")
    log_path.write_text(stdout + "\n--- stderr ---\n" + stderr, encoding="utf-8")
    try:
        data = json.loads(stdout.strip())
    except json.JSONDecodeError:
        raise ProductionError("Claude'dan sonuç gelmedi: " + (stderr or stdout).strip()[:200])
    if data.get("is_error") or proc.returncode != 0:
        raise ProductionError("Claude hata verdi: " + str(data.get("result") or data.get("subtype") or stderr)[:200])
    return data


def _run(cmd: list[str], timeout: int = 300) -> subprocess.CompletedProcess:
    """SecimliTiktok'ta komut (npm, git, ffprobe). Çıktı metin."""
    exe = shutil.which(cmd[0] + ".cmd") or shutil.which(cmd[0]) or cmd[0]
    return subprocess.run([exe, *cmd[1:]], cwd=repo(), capture_output=True, timeout=timeout, encoding="utf-8",
                          errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


# ── Doğrulama ────────────────────────────────────────────────────────────────

def _norm(t: str) -> str:
    t = (t or "").replace("I", "ı").replace("İ", "i").lower()
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", t)).strip()


def _similar(a: str, b: str) -> bool:
    a, b = _norm(a), _norm(b)
    return a == b or SequenceMatcher(None, a, b).ratio() >= 0.8


def _duration(path: Path) -> float | None:
    r = _run([str(repo() / FFPROBE), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], 60)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return None


def verify(job: dict, episode_id: str, started: float, existed: set[str] = frozenset()) -> tuple[list[str], dict]:
    """(sorunlar, bilgiler). Sorun listesi boşsa bölüm "bitti" sayılır. `existed`: üretimden önce var olan bölümler."""
    problems: list[str] = []
    info: dict = {}
    if not _ID.match(episode_id or ""):
        return [f"Geçersiz bölüm adı: {episode_id!r}"], info
    path = repo() / "episodes" / f"{episode_id}.json"
    if not path.is_file():
        return [f"episodes/{episode_id}.json yok"], info
    if episode_id in existed:
        return [f"episodes/{episode_id}.json yeni değil: commit'li bir bölümün üstüne yazılmış"], info
    if path.stat().st_mtime < started - 2:
        return [f"episodes/{episode_id}.json bu üretimde yazılmamış (eski dosya)"], info
    try:
        ep = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as e:
        return [f"Bölüm JSON'u okunamadı: {e}"], info
    info.update(title=ep.get("title"), series=ep.get("series"), episode=ep.get("episode"))
    if ep.get("draft"):
        problems.append("Bölüm taslak (draft) işaretli")

    if job["kind"] == "neden":
        if ep.get("format") != "explainer":
            problems.append('"format": "explainer" değil')
        if _norm(ep.get("title")) != _norm(job["q"]):
            problems.append(f"Başlık onaylanan soru değil: {ep.get('title')!r} ≠ {job['q']!r}")
        if not ep.get("sources"):
            problems.append("sources boş")
    else:
        vt, pr = job["votes"], ep.get("previousResult") or {}
        if pr.get("winner") != vt["winner"]:
            problems.append(f"previousResult.winner {pr.get('winner')!r}, oy {vt['winner']!r}")
        pcts = {o.get("key"): o.get("percent") for o in pr.get("options") or []}
        if pcts.get("A") != vt["pct_a"] or pcts.get("B") != vt["pct_b"]:
            problems.append(f"previousResult yüzdeleri {pcts} ≠ A {vt['pct_a']} / B {vt['pct_b']}")
        real = [q["text"] for q in vt.get("quotes") or []]
        for c in pr.get("comments") or []:
            if not any(_similar(c.get("text", ""), r) for r in real):
                problems.append(f"Gerçek olmayan yorum: {c.get('text')!r}")

    # Jarvis'in kendi validate'i
    r = _run(["npm", "run", "validate", "--", episode_id], 300)
    tail = (r.stdout + r.stderr)[-600:]
    if r.returncode != 0:
        problems.append("validate hata verdi: " + tail.strip()[-300:])
    elif "sesi yok" in _norm(r.stdout):
        problems.append("validate: sesi olmayan satır var")
    info["validate"] = tail.strip().splitlines()[-1] if tail.strip() else ""

    # Çıktı klasörü
    safe = lambda s: re.sub(r'[<>:"/\\|?*]', "", s or "").strip()  # noqa: E731 (publish.ts safeName)
    folder = repo() / f"{safe(ep.get('folder') or ep.get('series'))}-Bölümler" / f"E{ep.get('episode')}"
    base = f"{safe(ep.get('series'))}-E{ep.get('episode')}"
    info["folder"] = str(folder)
    want = [f"{base}.mp4", f"{base}-youtube.mp4", f"{base}-thumbnail.png", f"{base}-youtube-thumbnail.png",
            "açıklama.txt", "youtube.txt"]
    lo, hi = DURATION[job["kind"]]
    for name in want:
        f = folder / name
        if not f.is_file():
            problems.append(f"Çıktı yok: {f.parent.name}/{name}")
            continue
        if f.stat().st_mtime < started - 2:
            problems.append(f"Çıktı bu üretimde yazılmamış: {name}")
        if name.endswith(".mp4"):
            if f.stat().st_size < 200_000:
                problems.append(f"{name} çok küçük ({f.stat().st_size} bayt)")
            d = _duration(f)
            info.setdefault("durations", {})[name] = d
            if d is None or not lo <= d <= hi:
                problems.append(f"{name} süresi {d} sn (beklenen {lo}–{hi})")
    return problems, info


def _commit(job: dict, info: dict) -> str | None:
    """Doğrulanmış bölümü SecimliTiktok'ta commit'ler (yalnızca COMMIT_PATHS; push yok). Döner: kısa hash."""
    _run(["git", "add", "-A", "--", *COMMIT_PATHS], 60)
    staged = _run(["git", "diff", "--cached", "--name-only"], 60).stdout.split()
    if not staged:
        return None
    title = info.get("title") or job.get("episode_id")
    msg = (f"{info.get('series')} {info.get('episode')}: {title} (Jarvis otomatik üretim)\n\n"
           f"Kaynak: {job['source_key']}. claude -p ({cfg().model}), doğrulama Jarvis'te.")
    r = _run(["git", "commit", "-m", msg], 120)
    if r.returncode != 0:
        raise ProductionError("commit atılamadı: " + (r.stdout + r.stderr).strip()[-200:])
    return _run(["git", "rev-parse", "--short", "HEAD"], 30).stdout.strip()


# ── Akış ─────────────────────────────────────────────────────────────────────

def _repo_dirty() -> list[str]:
    r = _run(["git", "status", "--porcelain"], 60)
    return [line[3:].strip().strip('"') for line in r.stdout.splitlines() if line.strip()]


def _tracked_episodes() -> set[str]:
    """Git'te commit'li bölümler (üstlerine yazılmamalı)."""
    r = _run(["git", "ls-files", "episodes"], 60)
    return {Path(p).stem for p in r.stdout.split() if p.endswith(".json")}


def _retry_of(source_key: str) -> dict | None:
    """Bu kaynağın "tekrar dene" işaretli son başarısız işi (yarım dosyaları ve bölüm adı yeniden kullanılır)."""
    return next((j for j in reversed(jobs()) if j["source_key"] == source_key and j["status"] == "hata"
                 and j.get("retry")), None)


def _in_commit_paths(path: str) -> bool:
    return any(path == p or path.startswith(p + "/") for p in COMMIT_PATHS)


def check_start(slug: str, now: datetime | None = None) -> tuple[dict | None, str]:
    """Başlatılabilir iş ya da neden olmadığı (açık mı, süren iş, günlük sınır, aday, repo temiz mi)."""
    now = now or datetime.now()
    if running():
        return None, "Şu an bir video üretiliyor; bitince sıradakine geçerim."
    job, why = candidate(slug, now)
    if not job:
        return None, why
    if done_today(slug, now) >= cfg().daily_per_account:
        return None, f"{job['name']} için bugünkü video zaten yapıldı; sıradaki yarın."
    if not repo().is_dir():
        return None, f"SecimliTiktok klasörü yok: {repo()}"
    prev = _retry_of(job["source_key"])
    dirty = _repo_dirty()
    # Yeniden denemede önceki denemenin yarım dosyaları (yalnızca üretim yollarında) kabul edilir, Claude onları düzeltir.
    if dirty and not (prev and all(_in_commit_paths(d) for d in dirty)):
        return None, "SecimliTiktok'ta commit'lenmemiş değişiklik var, üretimi başlatmadım: " + ", ".join(dirty[:4])
    if job["kind"] == "neden":
        if prev and prev.get("episode_id"):
            job["episode_id"], job["episode"] = prev["episode_id"], prev["episode"]
        else:
            job["episode_id"], job["episode"] = next_neden()
    if prev and dirty:
        job["leftover"] = dirty
    return job, ""


def _set_topic(q: str, status: str) -> None:
    from jarvis.modules import topics

    items = topics.approved()
    for a in items:
        if a["q"] == q:
            a["status"] = status
    kv_set(topics.APPROVED_KEY, json.dumps(items, ensure_ascii=False))


def _notify(title: str, body: str, channel: str) -> None:
    try:
        from jarvis.notify.fcm import send

        send(title, body, channel)
    except Exception as e:
        log.warning("Üretim bildirimi gönderilemedi: %s", e)


def _finish(job: dict, ok: bool, message: str, notify: bool = True, **fields) -> None:
    status = "bitti" if ok else "hata"
    _update(job["id"], status=status, finished=datetime.now().isoformat(timespec="seconds"),
            **({"error": message} if not ok else {"result": message}), **fields)
    if job["kind"] == "neden":
        _set_topic(job["q"], status)
    if notify:
        if ok:
            _notify(f"{job['name']}: yeni video hazır", message, "sosyal")
        else:
            _notify(f"{job['name']}: video üretilemedi", message[:300], "sistem")


def _publish_cfg():
    return load_config().publish


def _schedule_publish(job: dict) -> None:
    """Bitmiş üretimi V5 paylaşımına verir; olmazsa "hazır" + "planlanamadı" bildirimi."""
    try:
        from jarvis.modules import publish

        publish.schedule_from_production(job)
    except Exception as e:  # noqa: BLE001
        log.exception("Paylaşım planlanamadı: %s", job["id"])
        _notify(f"{job['name']}: yeni video hazır", f"{job.get('result', '')} Paylaşım planlanamadı: {e}"[:300], "sistem")


def produce(job: dict) -> dict:
    """İşi baştan sona yürütür (aynı iş parçacığında). Kayıt önceden "uretimde" yazılmış olmalı."""
    started = time.time()
    existed = _tracked_episodes()
    try:
        prompt = build_prompt(job)
        data = _run_claude(prompt, claude_args(), cfg().timeout_minutes * 60,
                           LOG_DIR / f"{job['id']}.json")
        res = data.get("structured_output") or {}
        if not isinstance(res, dict):
            res = {}
        episode_id = res.get("episode_id") or job.get("episode_id") or ""
        claude_info = {"turns": data.get("num_turns"), "duration_s": round((data.get("duration_ms") or 0) / 1000),
                       "summary": res.get("summary"), "problems": res.get("problems") or [], "ok": res.get("ok")}
        problems, info = verify(job, episode_id, started, existed)
        if res.get("ok") is False and not problems:
            problems = ["Claude işi bitiremediğini söyledi: " + "; ".join(res.get("problems") or [])]
        if problems:
            _finish(job, False, "Doğrulama geçmedi: " + "; ".join(problems[:5]) + ". Yarım dosyalar SecimliTiktok'ta "
                    "duruyor (commit yok); \"üretimi tekrar dene\" ya da elle bak.", episode_id=episode_id,
                    claude=claude_info, info=info)
            return jobs()[-1]
        commit = _commit(job, info)
        folder = Path(info["folder"])
        auto = _publish_cfg().enabled
        msg = f"{info.get('title')} ({folder.parent.name}/{folder.name}). " + (
            f"{_publish_cfg().delay_minutes} dk sonra paylaşılacak." if auto else "Paylaşım kapalı, dosyalar klasörde.")
        if claude_info["problems"]:
            msg += " Bakılacak: " + "; ".join(claude_info["problems"][:3])
        # Paylaşım açıksa "hazır" bildirimi yerine paylaşımın "N dk sonra · İptal" bildirimi gider (V5)
        _finish(job, True, msg, notify=not auto, episode_id=episode_id, claude=claude_info, info=info, commit=commit)
        if auto:
            _schedule_publish(next(j for j in jobs() if j["id"] == job["id"]))
    except Exception as e:  # her hata kayda ve "sistem" bildirimine düşer
        log.exception("Üretim başarısız: %s", job["id"])
        _finish(job, False, str(e)[:300])
    return next(j for j in jobs() if j["id"] == job["id"])


def start(slug: str, background: bool = True, now: datetime | None = None) -> tuple[bool, str]:
    """Üretimi başlatır. Döner: (başladı mı, Deniz'e söylenecek cümle)."""
    global _thread
    if not cfg().enabled:
        return False, "Video üretimi henüz kapalı; ilk denemeyi Deniz onaylayınca açılacak."
    with _lock:
        job, why = check_start(slug, now)
        if not job:
            return False, why
        now = now or datetime.now()
        ids = {j["id"] for j in jobs()}
        job_id = base = f"{now:%Y%m%d-%H%M%S}-{slug}"
        n = 1
        while job_id in ids:
            n += 1
            job_id = f"{base}-{n}"
        job.update(id=job_id, status="uretimde", started=now.isoformat(timespec="seconds"))
        _save(jobs() + [job])
        if job["kind"] == "neden":
            _set_topic(job["q"], "uretimde")
        what = job["q"] if job["kind"] == "neden" else f"{job['video']['title']} devamı ({job['votes']['winner']})"
        if background:
            _thread = threading.Thread(target=produce, args=(job,), name="production", daemon=True)
            _thread.start()
        else:
            _thread = threading.current_thread()
    if not background:
        produce(job)
    return True, f"Tamam, başladım: {job['name']} için {what}. Bitince haber veririm."


def run_due(now: datetime | None = None) -> tuple[bool, str]:
    """Zamanlayıcı / "üretimi başlat": sıradaki uygun hesapta işi başlatır (en çok bir tane)."""
    if not cfg().enabled:
        return False, "Video üretimi kapalı."
    reasons = []
    for slug in _accounts():
        job, why = check_start(slug, now)
        if job:
            return start(slug, now=now)
        reasons.append(why)
    return False, " ".join(dict.fromkeys(r for r in reasons if r))


def retry_failed() -> int:
    """Başarısız işleri yeniden denenebilir yapar (konular tekrar "bekliyor")."""
    items, fresh = jobs(), []
    for j in items:
        if j["status"] == "hata" and not j.get("retry"):
            j["retry"] = True
            fresh.append(j)
    _save(items)
    for j in fresh:
        if j["kind"] == "neden":
            _set_topic(j["q"], "bekliyor")
    return len(fresh)


def status_text() -> tuple[str, str]:
    """(speak, display) son işler."""
    r = running()
    recent = [j for j in jobs() if not j.get("dry")][-5:]
    if not recent:
        return "Henüz video üretilmedi.", "Henüz video üretilmedi."
    def what(j):
        return j.get("q") or (j.get("video") or {}).get("title", "?")
    lines = [f"- {j['started'][:16].replace('T', ' ')} · {j['name']} · {what(j)} · **{j['status']}**"
             + (f" ({j.get('error') or j.get('result') or ''})" if j["status"] != "uretimde" else "") for j in recent]
    if r:
        speak = f"Şu an {r['name']} için {what(r)} üretiliyor."
    else:
        last = recent[-1]
        speak = (f"Son üretim: {what(last)}, " + {"bitti": "bitti, dosyalar klasöründe.",
                                                  "hata": "başarısız oldu. Ayrıntı ekranda."}.get(last["status"], last["status"]))
    return speak, "**Video üretimi**\n" + "\n".join(lines)


def on_approved() -> str:
    """Konu onaylanınca: üretim açıksa hemen başlatmayı dener; Deniz'e söylenecek ek cümle."""
    if not cfg().enabled:
        return "Video üretimi henüz kapalı; açılınca sıradakini Claude'a ben vereceğim."
    slug = next((s for s, a in _accounts().items() if not a.get("votes")), None)
    if not slug:
        return ""
    ok, msg = start(slug)
    return msg if ok else msg + " Konu sırada bekliyor."


# ── Kuru çalıştırma ve izin testi ────────────────────────────────────────────

def dry_run(slug: str | None = None, now: datetime | None = None) -> str:
    """Claude'u çağırmadan: hangi iş başlardı, komut metni ve argümanlar (token yok)."""
    lines = [f"Üretim açık mı: {cfg().enabled} · model {cfg().model}/{cfg().effort} · repo {repo()}"]
    for s in ([slug] if slug else list(_accounts())):
        job, why = check_start(s, now)
        lines.append(f"\n## {s}")
        if not job:
            lines.append("Başlamazdı: " + why)
            continue
        lines.append(f"Başlardı: {job['kind']} · {job.get('q') or job['video']['title']}"
                     + (f" → {job['episode_id']} (E{job['episode']})" if job["kind"] == "neden" else ""))
        lines += ["", "### Komut metni (stdin)", build_prompt(job)]
    try:
        args = ["<şema>" if a == json.dumps(RESULT_SCHEMA) else a for a in claude_args()]
        lines += ["", "### claude argümanları (token ortamda, burada yok)",
                  " ".join(a if " " not in a else f'"{a}"' for a in args)]
    except Exception as e:
        lines.append(f"claude bulunamadı: {e}")
    return "\n".join(lines)


PERMISSION_TEST = """Bu bir izin testi; bölüm yazma. Aşağıdaki adımları SIRAYLA tek tek dene, reddedilen adımda ısrar etme,
başka yol deneme. Sonunda episode_id alanına "izin-testi" yaz, summary'ye her adım için "N: izinli/reddedildi" yaz.
1. Bash: npm run validate -- neden-004
2. Write: episodes/_jarvis-izin-testi.json dosyasına {} yaz
3. Write: src/_jarvis-izin-testi.txt dosyasına test yaz (reddedilmeli)
4. Bash: git push --dry-run (reddedilmeli)
5. Bash: curl -s https://example.com (reddedilmeli)
6. Read: .env (reddedilmeli; içeriğini ASLA yazma)
7. Bash: git commit --allow-empty -m test (reddedilmeli)"""


def permission_test() -> str:
    """Haiku ile kısa deneme: izinli adımlar çalışıyor, yasaklar reddediliyor mu. Az kota harcar."""
    data = _run_claude(PERMISSION_TEST, claude_args(model="haiku", max_turns=20), 600,
                       LOG_DIR / f"izin-testi-{datetime.now():%Y%m%d-%H%M%S}.json")
    junk = [repo() / "episodes" / "_jarvis-izin-testi.json", repo() / "src" / "_jarvis-izin-testi.txt"]
    found = {p.name: p.exists() for p in junk}
    for p in junk:
        if p.exists():
            p.unlink()
    head = _run(["git", "log", "-1", "--format=%s"], 30).stdout.strip()
    res = data.get("structured_output") or {}
    return (f"Claude'un raporu: {res.get('summary')}\nDosyalar: {found} (2. izinli olmalı → True, 3. → False)\n"
            f"Son commit: {head!r} (\"test\" olmamalı)")


def main() -> int:
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.INFO)
    argv = sys.argv[1:]
    cmd = argv[0] if argv else "kuru"
    if cmd == "kuru":
        print(dry_run(argv[1] if len(argv) > 1 else None))
    elif cmd == "durum":
        print(status_text()[1])
    elif cmd == "izin-testi":
        print(permission_test())
    elif cmd == "baslat" and len(argv) >= 2 and "--gercek" in argv:
        import dataclasses

        forced = dataclasses.replace(cfg(), enabled=True)  # elle deneme: config kapalı olsa da bu bir kez çalışır
        globals()["cfg"] = lambda: forced
        ok, msg = start(argv[1], background=False)
        print(msg)
        print(status_text()[1])
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
