"""Okul: IEULearn + OBS kontrolü, değişiklik bildirimleri, hatırlatmalar (brief §5.1, §5.2).

Anlık görüntüler (snapshot) KV tablosunda JSON olarak tutulur; her kontrolde bir öncekiyle
karşılaştırılır. İlk kontrolde sadece temel alınır, bildirim gitmez.
"""

from __future__ import annotations

import json
import logging
import re
import threading
from datetime import datetime, timedelta

from jarvis.config import load_config
from jarvis.modules import learn as learn_mod
from jarvis.modules.obs import ObsClient, ObsError, ObsSessionExpired
from jarvis.storage.db import kv_get, kv_set

log = logging.getLogger("jarvis.school")
_lock = threading.Lock()
_obs = ObsClient()

GUN = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]
AY = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]
DONE_ASSIGNMENT = {"submitted", "graded", "expired"}
REMINDERS = [("3h", timedelta(hours=3)), ("1d", timedelta(days=1)), ("3d", timedelta(days=3))]


# ── yardımcılar ──────────────────────────────────────────────────────────────
def _load(key: str):
    raw = kv_get(key)
    return json.loads(raw) if raw else None


def _store(key: str, value) -> None:
    kv_set(key, json.dumps(value, ensure_ascii=False))


def fmt_due(iso: str | None) -> str:
    if not iso:
        return "tarih yok"
    d = datetime.fromisoformat(iso)
    return f"{d.day} {AY[d.month - 1]} {GUN[d.weekday()]} {d:%H:%M}"


def fmt_left(iso: str | None, now: datetime | None = None) -> str:
    if not iso:
        return ""
    left = datetime.fromisoformat(iso) - (now or datetime.now())
    if left.total_seconds() < 0:
        return "süresi geçti"
    h = int(left.total_seconds() // 3600)
    return f"{h // 24} gün {h % 24} saat kaldı" if h >= 24 else f"{h} saat {int(left.total_seconds() // 60) % 60} dk kaldı"


def _record(events: list[tuple[str, str]], now: datetime | None = None) -> None:
    """Olayları zaman damgasıyla saklar: sabah/açılış özeti "son 24 saatte ne oldu" diye buradan okur."""
    if not events:
        return
    now = now or datetime.now()
    cutoff = (now - timedelta(days=14)).isoformat()
    kept = [e for e in (_load("school_events") or []) if e["at"] >= cutoff]
    kept += [{"at": now.isoformat(timespec="seconds"), "title": t, "body": b} for t, b in events]
    _store("school_events", kept[-200:])


def recent_events(hours: int = 24, now: datetime | None = None) -> list[dict]:
    cutoff = ((now or datetime.now()) - timedelta(hours=hours)).isoformat()
    return [e for e in (_load("school_events") or []) if e["at"] >= cutoff]


def _notify(title: str, body: str, data: dict | None = None) -> None:
    try:
        from jarvis.notify.fcm import send
        send(title, body, "okul", data)
    except Exception as e:  # bildirim gitmese de kontrol devam etsin
        log.warning("Bildirim gönderilemedi: %s", e)


# ── IEULearn ─────────────────────────────────────────────────────────────────
def check_learn(notify: bool = True) -> dict:
    with _lock:
        new = learn_mod.fetch_snapshot()
        old = _load("learn_snapshot")
        events = diff_learn(old, new) if old else []
        _store("learn_snapshot", new)
        _record(events)
    if notify:
        for title, body in events:
            _notify(title, body)
    return {"events": events, "first_run": old is None}


def diff_learn(old: dict, new: dict) -> list[tuple[str, str]]:
    ev = []
    old_a = {a["id"] for a in old["assignments"]}
    for a in new["assignments"]:
        if a["id"] not in old_a:
            ev.append(("Yeni ödev", f"{a['title']} ({a['course']}) · son teslim {fmt_due(a['due'])}"))
    old_t = {t["id"]: t["status"] for t in old["tests"]}
    for t in new["tests"]:
        if t["status"] in ("open", "scheduled") and old_t.get(t["id"]) not in ("open", "scheduled"):
            ev.append(("Yeni test", f"{t['title']} ({t['course']}) · kapanış {fmt_due(t['closes'])}"))
    old_g = {g["key"]: g.get("score") for g in old["grades"]}
    for g in new["grades"]:
        if g.get("score") is not None and old_g.get(g["key"]) != g["score"]:
            ev.append(("Yeni not", f"{g['title']} ({g['course']}): {g['score']}/{g['max'] or '?'}"))
    return ev


def learn_snapshot(max_age_min: int = 30) -> dict | None:
    """Son görüntü; eskiyse tazeler (sohbet ve panel için)."""
    snap = _load("learn_snapshot")
    if snap is None or datetime.now() - datetime.fromisoformat(snap["fetched_at"]) > timedelta(minutes=max_age_min):
        try:
            check_learn()
            snap = _load("learn_snapshot")
        except Exception as e:
            log.warning("IEULearn tazelenemedi: %s", e)
    return snap


def pending_work(snap: dict, now: datetime | None = None) -> list[dict]:
    """Teslim bekleyen ödevler + henüz çözülmemiş açık testler, son tarihe göre sıralı."""
    now = now or datetime.now()
    done_tests = {g["key"] for g in snap["grades"] if g["status"] in ("graded", "submitted")}
    items = []
    for a in snap["assignments"]:
        if a["group"] not in DONE_ASSIGNMENT and a["due"] and datetime.fromisoformat(a["due"]) > now:
            items.append({"kind": "ödev", "id": f"a{a['id']}", "title": a["title"], "course": a["course"], "due": a["due"]})
    for t in snap["tests"]:
        if t["status"] == "open" and f"exam:{t['id']}" not in done_tests and t["closes"] \
                and datetime.fromisoformat(t["closes"]) > now:
            items.append({"kind": "test", "id": f"t{t['id']}", "title": t["title"], "course": t["course"], "due": t["closes"]})
    return sorted(items, key=lambda x: x["due"])


def solved_open_tests(snap: dict, now: datetime | None = None) -> int:
    """Hâlâ açık olan ama zaten çözülmüş (not defterinde exam:<id> notlanmış) test sayısı."""
    now = now or datetime.now()
    done = {g["key"] for g in snap["grades"] if g["status"] in ("graded", "submitted")}
    return sum(1 for t in snap["tests"] if t["status"] == "open" and f"exam:{t['id']}" in done
               and (not t["closes"] or datetime.fromisoformat(t["closes"]) > now))


def check_reminders(now: datetime | None = None) -> list[tuple[str, str]]:
    """Teslime 3 gün / 1 gün / 3 saat kala bir kez hatırlatır."""
    now = now or datetime.now()
    snap = _load("learn_snapshot")
    if not snap:
        return []
    sent = set(_load("reminders_sent") or [])
    out = []
    for it in pending_work(snap, now):
        left = datetime.fromisoformat(it["due"]) - now
        for i, (label, delta) in enumerate(REMINDERS):  # en küçük eşikten başla
            if left <= delta:
                key = f"{it['id']}:{label}"
                if key not in sent:
                    out.append((f"Teslime {fmt_left(it['due'], now)}",
                                f"{it['title']} ({it['course']}) · {fmt_due(it['due'])}"))
                # bu eşik ve daha büyükleri artık gönderilmiş sayılır (üst üste 3 bildirim olmasın)
                sent.update(f"{it['id']}:{lbl}" for lbl, _ in REMINDERS[i:])
                break
    _store("reminders_sent", sorted(sent))
    for title, body in out:
        _notify(title, body)
    return out


# ── OBS ──────────────────────────────────────────────────────────────────────
def apply_limits(attendance: list[dict]) -> list[dict]:
    """config'teki gerçek sınırları uygular ve dersi TOPLAM olarak değerlendirir.

    Bazı hocalar teorik/uygulamayı ayrı, bazıları toplu girdiği için ayrı saymak yanıltıcı:
    total_absent = teorik + uygulama, total_limit = sınırların toplamı (Deniz'in tercihi).
    config değeri: [teorik, uygulama] (toplanır), tek sayı (doğrudan toplam) veya "yok".
    Haftalık saati 0 olan türün sınırı toplama katılmaz (ör. 3+0 ders)."""
    limits = load_config().school.absence_limits
    out = []
    for a in attendance:
        a = dict(a, required=True)
        hours = re.match(r"(\d+)\+(\d+)", a.get("hours") or "")
        override = limits.get(a["code"])
        total_override = None
        if isinstance(override, str):
            a.update(required=False, theory_limit=None, practice_limit=None)
        elif isinstance(override, (int, float)):
            total_override = int(override)
        elif isinstance(override, (list, tuple)) and len(override) == 2:
            a["theory_limit"], a["practice_limit"] = int(override[0]), int(override[1])
        if hours:
            if hours.group(1) == "0":
                a["theory_limit"] = None
            if hours.group(2) == "0":
                a["practice_limit"] = None
        a["total_absent"] = a["theory_absent"] + a["practice_absent"]
        parts = [x for x in (a["theory_limit"], a["practice_limit"]) if x]
        a["total_limit"] = total_override or (sum(parts) if parts and a["required"] else None)
        out.append(a)
    return out


def obs_view() -> dict | None:
    """Kayıtlı OBS görüntüsü, güncel sınırlar uygulanmış halde (panel ve sohbet için)."""
    snap = _load("obs_snapshot")
    if snap:
        snap["attendance"] = apply_limits(snap["attendance"])
    return snap


def obs_session_state() -> str:
    state = kv_get("obs_session")
    if state is None:  # hiç bilinmiyorsa kayıtlı çerezle bir kez dene
        try:
            _obs.keep_alive()
            state = "ok"
        except (ObsSessionExpired, ObsError):
            state = "expired"
        kv_set("obs_session", state)
    return state


def _obs_expired() -> None:
    first_time = kv_get("obs_session") != "expired"
    kv_set("obs_session", "expired")
    if first_time:
        _notify("OBS oturumu kapandı", "Notları kontrol edebilmem için güvenlik kodunu gir: Jarvis → Panel.",
                {"action": "obs_login"})


def obs_start_login() -> tuple[bytes, str]:
    return _obs.start_login()


def obs_finish_login(code: str) -> None:
    _obs.finish_login(code)
    kv_set("obs_session", "ok")
    threading.Thread(target=lambda: _safe(check_obs), daemon=True).start()


def obs_keep_alive() -> None:
    if obs_session_state() != "ok":
        return
    try:
        _obs.keep_alive()
    except ObsSessionExpired:
        _obs_expired()


def check_obs(notify: bool = True) -> dict:
    if obs_session_state() != "ok":
        return {"skipped": "session"}
    try:
        with _lock:
            new = {"grades": _obs.fetch_grades(), "attendance": _obs.fetch_attendance(),
                   "fetched_at": datetime.now().isoformat(timespec="seconds")}
            old = _load("obs_snapshot")
            events = diff_obs(old, new) if old else []
            _store("obs_snapshot", new)
            _record(events)
    except ObsSessionExpired:
        _obs_expired()
        return {"skipped": "expired"}
    if notify:
        for title, body in events:
            _notify(title, body)
    return {"events": events, "first_run": old is None}


def diff_obs(old: dict, new: dict) -> list[tuple[str, str]]:
    ev = []
    warn = load_config().school.absence_warn_ratio
    old_g = {g["code"]: g for g in old["grades"]}
    for g in new["grades"]:
        og = old_g.get(g["code"], {"components": {}, "letter": None})
        for comp, val in g["components"].items():
            if val not in ("--", "") and og["components"].get(comp) != val:
                ev.append(("Yeni not", f"{g['code']} {g['name']} · {comp}: {val}"))
        if g.get("letter") and g["letter"] != og.get("letter"):
            ev.append(("Harf notu", f"{g['code']} {g['name']}: {g['letter']}"))
    old_a = {a["code"]: a for a in old["attendance"]}
    for a in apply_limits(new["attendance"]):
        oa = old_a.get(a["code"])
        if not oa or not a["required"]:
            continue
        now_h, limit = a["total_absent"], a["total_limit"]
        old_h = oa["theory_absent"] + oa["practice_absent"]
        if now_h <= old_h:
            continue
        name = f"{a['code']} {a['name']}"
        ev.append(("Devamsızlık", f"{name} · +{now_h - old_h} saat"
                   + (f" ({limit} saatlik haktan {now_h} saat kullanıldı)" if limit else f" (toplam {now_h} saat)")))
        if limit and now_h >= limit > old_h:
            ev.append(("Devamsızlık hakkı doldu", f"{name} · {limit} saatlik haktan {now_h} saat kullanıldı"))
        elif limit and now_h >= warn * limit > old_h:
            ev.append(("Devamsızlık hakkın azaldı", f"{name} · {limit - now_h} saat hakkın kaldı"))
    return ev


# ── zamanlanmış işler ────────────────────────────────────────────────────────
def _safe(fn) -> None:
    try:
        fn()
    except (ObsError, learn_mod.LearnError) as e:
        log.warning("%s: %s", fn.__name__, e)
    except Exception:
        log.exception("%s başarısız", fn.__name__)


# Zamanlama: jarvis/scheduler/jobs.py
