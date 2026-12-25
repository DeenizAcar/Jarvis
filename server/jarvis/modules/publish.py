"""Video hattı V5: otomatik paylaşım. Üretim bitince (production "bitti") → "15 dk sonra paylaşılacak · İptal" bildirimi →
iptal edilmezse YouTube (Data API, public) ve TikTok (Studio, Playwright) yüklemesi → ilk yorum → "sosyal" bildirimi.

Kararlar (Deniz, 13–14 Kas): onaylı konudan / oyla üretilen video ayrıca sorulmadan PUBLIC paylaşılır (brief §2.3 bu akış
için kalktı); öncesinde iptal bildirimi; paylaşımdan sonra ilk yorum yazılıp sabitlenir; hesap başına günde 1 video
(üretimde sınırlanır). YouTube API yorum sabitlemeye izin vermez → YouTube'da sabitleme Deniz'de (bildirimde yazar).

Durum KV `publish_jobs`: bekliyor → paylasiliyor → bitti | kismen | hata | iptal. Platform başına
{status: bekliyor|yukleniyor|bitti|hata|atlandi, id, url, error, comment}. Bir platform "bitti" ise asla tekrar
yüklenmez; yükleme ortasında servis ölürse o platform "hata (yüklenmiş olabilir)" olur ve kendiliğinden denenmez.

    uv run --no-sync python -m jarvis.modules.publish kuru [<klasör>|<üretim-işi>]   # ne paylaşılırdı (ağ yok)
    uv run --no-sync python -m jarvis.modules.publish durum
    uv run --no-sync python -m jarvis.modules.publish prova-tiktok <hesap> <klasör>  # Studio'da doldurur, Paylaş'a BASMAZ
    uv run --no-sync python -m jarvis.modules.publish paylas <hesap> <klasör> --platform youtube|tiktok --gercek
    uv run --no-sync python -m jarvis.modules.publish iptal
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
from datetime import datetime, timedelta
from pathlib import Path

from jarvis.config import load_config
from jarvis.storage.db import kv_get, kv_set

log = logging.getLogger("jarvis.publish")

JOBS_KEY = "publish_jobs"
PLATFORMS = ("youtube", "tiktok")
LABEL = {"youtube": "YouTube", "tiktok": "TikTok"}

_lock = threading.Lock()
_thread: threading.Thread | None = None


class PublishError(Exception):
    pass


def cfg():
    return load_config().publish


# ── Paket: bölüm klasöründeki dosyalar ───────────────────────────────────────

def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").strip()


def parse_youtube_txt(text: str) -> tuple[str, str]:
    """`youtube.txt` → (başlık, açıklama). Biçim: "BAŞLIK:\\n…\\n\\nAÇIKLAMA:\\n…"."""
    m = re.search(r"BAŞLIK:\s*\n(?P<t>.*?)\n\s*AÇIKLAMA:\s*\n(?P<d>.*)", text.lstrip("﻿"), re.S)
    if not m:
        raise PublishError("youtube.txt biçimi tanınmadı (BAŞLIK: / AÇIKLAMA: yok).")
    return re.sub(r"\s+", " ", m.group("t")).strip(), m.group("d").strip()


def package(folder: Path, kind: str | None = None, episode: int | None = None) -> dict:
    """Klasördeki paylaşım dosyaları + metinler. Eksik varsa PublishError."""
    folder = Path(folder)
    if not folder.is_dir():
        raise PublishError(f"Klasör yok: {folder}")
    mp4 = sorted(folder.glob("*.mp4"))
    yt_mp4 = [p for p in mp4 if p.stem.endswith("-youtube")]
    tt_mp4 = [p for p in mp4 if not p.stem.endswith("-youtube")]
    pngs = sorted(folder.glob("*-thumbnail.png"))
    yt_png = [p for p in pngs if p.stem.endswith("-youtube-thumbnail")]
    tt_png = [p for p in pngs if not p.stem.endswith("-youtube-thumbnail")]
    missing = [n for n, v in (("*-youtube.mp4", yt_mp4), ("TikTok mp4", tt_mp4), ("youtube.txt", (folder / "youtube.txt").is_file()),
                              ("açıklama.txt", (folder / "açıklama.txt").is_file())) if not v]
    if missing:
        raise PublishError(f"{folder.name}: eksik dosya: {', '.join(missing)}")
    if len(yt_mp4) > 1 or len(tt_mp4) > 1:
        raise PublishError(f"{folder.name}: birden çok mp4 var, hangisi belli değil.")
    title, desc = parse_youtube_txt(_read(folder / "youtube.txt"))
    caption = _read(folder / "açıklama.txt")
    if kind is None:
        kind = "neden" if folder.parent.name.startswith("Neden") else "hikaye"
    if episode is None:
        m = re.match(r"E(\d+)$", folder.name)
        episode = int(m.group(1)) if m else None
    c = cfg()
    first = c.comment_neden if kind == "neden" else c.comment_story.format(next=(episode or 0) + 1)
    return {"folder": str(folder), "kind": kind, "episode": episode,
            "youtube": {"video": str(yt_mp4[0]), "thumbnail": str(yt_png[0]) if yt_png else None,
                        "title": title, "description": desc},
            "tiktok": {"video": str(tt_mp4[0]), "cover": str(tt_png[0]) if tt_png else None, "caption": caption},
            "first_comment": first}


# ── İş kaydı ──────────────────────────────────────────────────────────────────

def jobs() -> list[dict]:
    return json.loads(kv_get(JOBS_KEY) or "[]")


def _save(items: list[dict]) -> None:
    kv_set(JOBS_KEY, json.dumps(items[-50:], ensure_ascii=False))


def _get(job_id: str) -> dict | None:
    return next((j for j in jobs() if j["id"] == job_id), None)


def _update(job_id: str, fn) -> dict:
    """fn(job) iş üzerinde değişiklik yapar; kaydedilmiş hali döner."""
    with _lock:
        items = jobs()
        for j in items:
            if j["id"] == job_id:
                fn(j)
                _save(items)
                return j
    raise KeyError(job_id)


def _set_platform(job_id: str, platform: str, **fields) -> dict:
    return _update(job_id, lambda j: j["platforms"][platform].update(fields))


def _alive() -> bool:
    return _thread is not None and _thread.is_alive()


def _pid_alive(pid: int | None) -> bool:
    """Başka bir süreç (ör. terminalden `publish paylas`) hâlâ çalışıyor mu. Windows: OpenProcess + çıkış kodu."""
    if not pid or pid == os.getpid():
        return False
    import ctypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    h = k32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    try:
        code = ctypes.c_ulong()
        return bool(k32.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == 259  # STILL_ACTIVE
    finally:
        k32.CloseHandle(h)


def _recover() -> None:
    """Kayıtta "paylasiliyor" görünüp iş parçacığı yoksa (servis yeniden başladı): yarım platformlar hata.
    14 Kas: terminalden çalışan paylaşımı (başka süreç) yarım sanıp yanlış alarm vermişti → süreç yaşıyorsa dokunma."""
    if _alive():
        return
    for j in jobs():
        if j["status"] != "paylasiliyor" or _pid_alive(j.get("pid")):
            continue

        def fix(job):
            for p, st in job["platforms"].items():
                if st["status"] == "yukleniyor":
                    st.update(status="hata", maybe_posted=True,
                              error="Yükleme yarım kaldı (servis yeniden başladı); paylaşılmış olabilir, kontrol et.")
            _finalize(job)

        _update(j["id"], fix)
        _notify(f"{j['name']}: paylaşım yarım kaldı",
                f"{j['title']}: servis yeniden başladı. Kanalda var mı bak; yoksa \"paylaşımı tekrar dene\" de.", "sistem")


def _finalize(job: dict) -> None:
    sts = [s["status"] for s in job["platforms"].values()]
    if all(s in ("bitti", "atlandi") for s in sts):
        job["status"] = "bitti"
    elif any(s == "bitti" for s in sts):
        job["status"] = "kismen"
    else:
        job["status"] = "hata"
    job["finished"] = datetime.now().isoformat(timespec="seconds")


# ── Planlama ve iptal ────────────────────────────────────────────────────────

def _notify(title: str, body: str, channel: str, data: dict | None = None) -> None:
    try:
        from jarvis.notify import fcm

        if data:  # görünmez mesaj: uygulama bildirimi kendisi gösterir ("İptal" düğmesiyle)
            fcm.send_data({"title": title, "body": body, "channel": channel, **data})
        else:
            fcm.send(title, body, channel)
    except Exception as e:  # noqa: BLE001
        log.warning("Paylaşım bildirimi gönderilemedi: %s", e)


def _platforms_for(slug: str) -> list[str]:
    """Bu hesapta paylaşılabilecek platformlar (config + bağlı olanlar)."""
    from jarvis.modules import tiktok, youtube

    ok = {"youtube": slug in youtube.connected(), "tiktok": slug in tiktok.connected()}
    return [p for p in cfg().platforms if p in PLATFORMS and ok.get(p)]


def schedule(account: str, name: str, folder: str | Path, title: str, kind: str | None = None,
             episode: int | None = None, production_id: str | None = None, delay_minutes: int | None = None,
             platforms: list[str] | None = None, now: datetime | None = None, notify: bool = True) -> dict:
    """Paylaşımı `delay_minutes` sonrasına planlar ve iptal bildirimini gönderir. Döner: iş kaydı."""
    now = now or datetime.now()
    pkg = package(Path(folder), kind, episode)
    plats = platforms if platforms is not None else _platforms_for(account)
    if not plats:
        raise PublishError(f"{name}: paylaşılacak bağlı platform yok (YouTube/TikTok girişi).")
    delay = cfg().delay_minutes if delay_minutes is None else delay_minutes
    if any(j.get("folder") == pkg["folder"] and j["status"] in ("bekliyor", "paylasiliyor", "bitti", "kismen", "elle")
           for j in jobs()):
        raise PublishError(f"{Path(folder).name} için paylaşım zaten var.")
    ids = {j["id"] for j in jobs()}
    job_id = base = f"{now:%Y%m%d-%H%M%S}-{account}"
    n = 1
    while job_id in ids:
        n += 1
        job_id = f"{base}-{n}"
    job = {"id": job_id, "account": account, "name": name, "title": title, "kind": pkg["kind"],
           "episode": pkg["episode"], "folder": pkg["folder"], "production_id": production_id,
           "created": now.isoformat(timespec="seconds"),
           "due": (now + timedelta(minutes=delay)).isoformat(timespec="seconds"), "status": "bekliyor",
           "platforms": {p: {"status": "bekliyor"} for p in plats}, "first_comment": pkg["first_comment"]}
    with _lock:
        _save(jobs() + [job])
    if notify:
        where = " + ".join(LABEL[p] for p in plats)
        _notify(f"{name}: {delay} dk sonra paylaşılacak",
                f"{title} · {where}. İptal için \"İptal\"e dokun ya da \"paylaşımı iptal et\" de.", "sosyal",
                {"action": "publish_cancel", "publish_id": job_id})
    log.info("Paylaşım planlandı: %s (%s, %s)", job_id, title, job["due"])
    return job


def schedule_from_production(prod: dict) -> dict | None:
    """production "bitti" işinden paylaşım planlar (açıksa). Döner: iş ya da None."""
    if not cfg().enabled:
        return None
    info = prod.get("info") or {}
    return schedule(prod["account"], prod["name"], info["folder"], info.get("title") or prod.get("episode_id"),
                    kind=prod["kind"], episode=info.get("episode"), production_id=prod["id"])


def pending() -> list[dict]:
    return [j for j in jobs() if j["status"] == "bekliyor"]


def cancel(job_id: str | None = None) -> tuple[bool, str]:
    """Bekleyen paylaşımı (verilmezse en son bekleyeni) iptal eder. Paylaşım sürüyorsa başlamamış platformlar iptal."""
    target = _get(job_id) if job_id else next(iter(reversed([j for j in jobs() if j["status"] in
                                                             ("bekliyor", "paylasiliyor")])), None)
    if not target:
        return False, "İptal edilecek bir paylaşım yok."
    if target["status"] == "bekliyor":
        _update(target["id"], lambda j: j.update(status="iptal", cancelled=datetime.now().isoformat(timespec="seconds")))
        return True, f"Tamam, {target['title']} paylaşılmayacak. Dosyalar klasöründe duruyor."
    if target["status"] == "paylasiliyor":
        left = [p for p, s in target["platforms"].items() if s["status"] == "bekliyor"]
        if not left:
            return False, "Paylaşım zaten yapılıyor, artık durduramam."

        def stop(j):
            for p in left:
                j["platforms"][p].update(status="atlandi", error="İptal edildi")
            j["cancel_requested"] = True
        _update(target["id"], stop)
        return True, f"{' ve '.join(LABEL[p] for p in left)} paylaşımı iptal edildi; başlamış olan sürüyor."
    return False, f"O paylaşım zaten {target['status']}."


# ── Paylaşım ────────────────────────────────────────────────────────────────

def _youtube(job: dict, pkg: dict) -> dict:
    from jarvis.modules import youtube

    y = pkg["youtube"]
    info: dict = {}
    ch = youtube.channel(job["account"])  # doğru kanal mı: token hesaba özel; adı kayda
    vid = youtube.upload(job["account"], Path(y["video"]), y["title"], y["description"], privacy="public",
                         thumbnail=Path(y["thumbnail"]) if y["thumbnail"] else None,
                         synthetic=cfg().youtube_synthetic, category="27" if job["kind"] == "neden" else "24",
                         info=info)
    out = {"id": vid, "url": f"https://youtube.com/shorts/{vid}", "channel": ch["title"],
           "thumbnail": info.get("thumbnail")}
    try:
        cid = youtube.comment(job["account"], vid, job["first_comment"])
        out["comment"] = {"id": cid, "pinned": False}
    except Exception as e:  # noqa: BLE001  (video paylaşıldı; yorum ikincil)
        log.warning("YouTube ilk yorum yazılamadı: %s", e)
        out["comment"] = {"error": str(e)[:200]}
    return out


def _tiktok(job: dict, pkg: dict) -> dict:
    from jarvis.modules import tiktok_upload

    t = pkg["tiktok"]
    res = tiktok_upload.post_video(job["account"], Path(t["video"]), t["caption"],
                                   cover=Path(t["cover"]) if t["cover"] else None)
    out = {"id": res.get("item_id"), "url": res.get("url"), "ai_label": res.get("ai_label"), "cover": res.get("cover")}
    if not res.get("item_id"):
        out["warning"] = "Paylaş'a basıldı ama video listede görülmedi; Studio'dan kontrol et."
        return out
    # Yeni video birkaç dakika incelemede olabilir: yorum için bekle, 3 deneme
    for wait_s in (90, 240, 480):
        _sleep(wait_s)
        try:
            c = tiktok_upload.comment_and_pin(job["account"], res["url"], job["first_comment"])
        except Exception as e:  # noqa: BLE001
            c = {"commented": False, "pinned": False, "error": str(e)[:200]}
        out["comment"] = c
        if c.get("commented"):
            break
    return out


def _sleep(seconds: float) -> None:  # testlerde değiştirilir
    import time

    time.sleep(seconds)


RUNNERS = {"youtube": _youtube, "tiktok": _tiktok}


def run(job_id: str, only: list[str] | None = None) -> dict:
    """İşi yürütür (aynı iş parçacığında): sırayla YouTube, TikTok. Döner: son kayıt."""
    job = _get(job_id)
    if job is None:
        raise KeyError(job_id)
    _update(job_id, lambda j: j.update(status="paylasiliyor", started=datetime.now().isoformat(timespec="seconds"),
                                       pid=os.getpid()))
    try:
        pkg = package(Path(job["folder"]), job["kind"], job.get("episode"))
    except PublishError as e:
        def fail(j):
            for st in j["platforms"].values():
                if st["status"] == "bekliyor":
                    st.update(status="hata", error=str(e))
            _finalize(j)
        job = _update(job_id, fail)
        _notify(f"{job['name']}: paylaşılamadı", str(e)[:300], "sistem")
        return job
    for p in PLATFORMS:
        cur = _get(job_id)
        st = cur["platforms"].get(p)
        if not st or st["status"] != "bekliyor" or (only and p not in only):
            continue
        _set_platform(job_id, p, status="yukleniyor", started=datetime.now().isoformat(timespec="seconds"))
        try:
            res = RUNNERS[p](cur, pkg)
            _set_platform(job_id, p, status="bitti", **res)
            log.info("Paylaşıldı: %s %s %s", job_id, p, res.get("url"))
        except Exception as e:  # noqa: BLE001
            log.exception("Paylaşım başarısız: %s %s", job_id, p)
            maybe = bool(getattr(e, "posted", False))
            _set_platform(job_id, p, status="hata", error=str(e)[:300], maybe_posted=maybe)
    if only:  # elle tek platform: kalanlar bekliyor kalır, iş "kismen"/"bitti" değil, bekliyor'a döner
        cur = _get(job_id)
        if any(s["status"] == "bekliyor" for s in cur["platforms"].values()):
            job = _update(job_id, lambda j: j.update(status="elle", due=None))
            _report(job, partial=True)
            return job
    job = _update(job_id, _finalize)
    _report(job)
    return job


def _report(job: dict, partial: bool = False) -> None:
    ok = {p: s for p, s in job["platforms"].items() if s["status"] == "bitti"}
    bad = {p: s for p, s in job["platforms"].items() if s["status"] == "hata"}
    if ok:
        lines = []
        for p, s in ok.items():
            c = s.get("comment") or {}
            if p == "youtube":
                note = "ilk yorum yazıldı, sabitlemeyi YouTube uygulamasından sen yap" if c.get("id") else "ilk yorum yazılamadı"
            else:
                note = ("ilk yorum yazıldı ve sabitlendi" if c.get("pinned") else
                        "ilk yorum yazıldı, sabitlenemedi" if c.get("commented") else "ilk yorum yazılamadı")
            lines.append(f"{LABEL[p]}: {s.get('url') or s.get('warning') or 'paylaşıldı'} ({note})")
        _notify(f"{job['name']}: video paylaşıldı", f"{job['title']}. " + " · ".join(lines), "sosyal")
    if bad:
        _notify(f"{job['name']}: paylaşım hatası",
                " · ".join(f"{LABEL[p]}: {s.get('error')}" for p, s in bad.items())[:300]
                + " Düzeltince \"paylaşımı tekrar dene\" de.", "sistem")


def tick(now: datetime | None = None) -> str | None:
    """Zamanlayıcı (dakikada bir): vakti gelmiş ilk bekleyen işi arka planda başlatır."""
    global _thread
    if _alive():
        return None
    _recover()
    now = now or datetime.now()
    due = next((j for j in jobs() if j["status"] == "bekliyor" and j.get("due")
                and datetime.fromisoformat(j["due"]) <= now), None)
    if not due:
        return None
    _thread = threading.Thread(target=run, args=(due["id"],), name="publish", daemon=True)
    _thread.start()
    return due["id"]


def retry_failed() -> int:
    """Hata veren platformları yeniden "bekliyor" yapar (hemen). "paylaşılmış olabilir" olanlar dahil: Deniz
    istediği için; bildirimde uyarı vardı."""
    n = 0

    def fix(j):
        nonlocal n
        for st in j["platforms"].values():
            if st["status"] == "hata":
                st.clear()
                st["status"] = "bekliyor"
                n += 1
        j.update(status="bekliyor", due=datetime.now().isoformat(timespec="seconds"))

    for j in jobs():
        if j["status"] in ("hata", "kismen") and any(s["status"] == "hata" for s in j["platforms"].values()):
            _update(j["id"], fix)
    return n


# ── Durum ve kuru çalıştırma ─────────────────────────────────────────────────

def status_text() -> tuple[str, str]:
    items = jobs()[-5:]
    if not items:
        return "Henüz paylaşım yok.", "Henüz paylaşım yok."
    names = {"bekliyor": "bekliyor", "paylasiliyor": "paylaşılıyor", "bitti": "paylaşıldı", "kismen": "kısmen paylaşıldı",
             "hata": "başarısız", "iptal": "iptal edildi", "elle": "elle, yarım"}
    lines = []
    for j in items:
        plats = ", ".join(f"{LABEL[p]} {s['status']}" + (f" ({s.get('url')})" if s.get("url") else "")
                          for p, s in j["platforms"].items())
        when = f" · {j['due'][11:16]}'de" if j["status"] == "bekliyor" and j.get("due") else ""
        lines.append(f"- {j['created'][:16].replace('T', ' ')} · {j['name']} · {j['title']} · **{names.get(j['status'], j['status'])}**"
                     f"{when} · {plats}")
    last = items[-1]
    speak = f"Son paylaşım: {last['title']}, {names.get(last['status'], last['status'])}."
    if last["status"] == "bekliyor" and last.get("due"):
        speak = f"{last['title']} saat {last['due'][11:16]} civarı paylaşılacak. İptal için paylaşımı iptal et de."
    return speak, "**Paylaşım**\n" + "\n".join(lines)


def dry_run(folder: str | Path, account: str | None = None) -> str:
    """Ağ yok: hangi dosyalar, hangi metinler, hangi hesaplar (bağlantı durumu kayıtlı bilgiden)."""
    from jarvis.modules import social, tiktok, youtube

    pkg = package(Path(folder))
    account = account or ("nedenmis" if pkg["kind"] == "neden" else "secim_sende")
    acc = social.accounts().get(account, {})
    ytsnap = youtube.snapshot().get(account) or {}
    c = cfg()
    y, t = pkg["youtube"], pkg["tiktok"]
    size = lambda p: f"{Path(p).stat().st_size / 1e6:.1f} MB" if p else "-"  # noqa: E731
    lines = [f"# Kuru paylaşım: {Path(folder)}",
             f"Otomatik paylaşım açık mı: {c.enabled} · gecikme {c.delay_minutes} dk · platformlar {c.platforms}",
             f"Hesap: {account} ({acc.get('name', '?')}) · tür {pkg['kind']} · bölüm {pkg['episode']}", "",
             "## YouTube", f"- Bağlı: {account in youtube.connected()} · kanal: {ytsnap.get('channel_title', '?')}",
             f"- Video: {Path(y['video']).name} ({size(y['video'])}) · kapak: {Path(y['thumbnail']).name if y['thumbnail'] else '-'}",
             f"- Gizlilik: public · containsSyntheticMedia: {c.youtube_synthetic} · kategori {'27' if pkg['kind'] == 'neden' else '24'}",
             f"- Başlık ({len(y['title'])}/100): {y['title']}", "- Açıklama:", "", y["description"], "",
             "## TikTok", f"- Bağlı: {account in tiktok.connected()} · pencere {'gizli' if c.tiktok_headless else 'görünür'}",
             f"- Video: {Path(t['video']).name} ({size(t['video'])}) · kapak: {Path(t['cover']).name if t['cover'] and c.tiktok_cover else '-'}",
             "- AI-generated content: açılacak", "- Açıklama:", "", t["caption"], "",
             f"## İlk yorum (iki platform)\n{pkg['first_comment']}",
             "(YouTube API sabitlemeye izin vermez → YouTube'da sabitleme elle; TikTok'ta Jarvis dener.)"]
    return "\n".join(lines)


def _resolve_folder(arg: str) -> Path:
    p = Path(arg)
    if p.is_dir():
        return p
    from jarvis.modules import production

    j = next((j for j in production.jobs() if j["id"] == arg), None)
    if j and (j.get("info") or {}).get("folder"):
        return Path(j["info"]["folder"])
    raise SystemExit(f"Klasör ya da üretim işi bulunamadı: {arg}")


def main() -> int:
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.INFO)
    argv = sys.argv[1:]
    cmd = argv[0] if argv else "durum"
    if cmd == "kuru" and len(argv) >= 2:
        print(dry_run(_resolve_folder(argv[1]), argv[2] if len(argv) > 2 else None))
    elif cmd == "durum":
        print(status_text()[1])
    elif cmd == "iptal":
        print(cancel(argv[1] if len(argv) > 1 else None)[1])
    elif cmd == "prova-tiktok" and len(argv) >= 3:
        from jarvis.modules import tiktok_upload

        pkg = package(_resolve_folder(argv[2]))
        t = pkg["tiktok"]
        print(tiktok_upload.post_video(argv[1], Path(t["video"]), t["caption"],
                                       cover=Path(t["cover"]) if t["cover"] else None, rehearse=True))
    elif cmd == "paylas" and len(argv) >= 3 and "--gercek" in argv:
        from jarvis.modules import social

        slug, folder = argv[1], _resolve_folder(argv[2])
        only = [argv[argv.index("--platform") + 1]] if "--platform" in argv else None
        existing = next((j for j in reversed(jobs()) if j.get("folder") == str(folder) and j["account"] == slug
                         and j["status"] in ("elle", "bekliyor")), None)
        if existing is None:
            name = social.accounts().get(slug, {}).get("name", slug)
            title = parse_youtube_txt(_read(folder / "youtube.txt"))[0].split(" | ")[-1]
            existing = schedule(slug, name, folder, title, delay_minutes=0, notify=False,
                                platforms=[p for p in cfg().platforms if p in PLATFORMS])
        print(json.dumps(run(existing["id"], only=only), ensure_ascii=False, indent=2))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
