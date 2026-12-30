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


def _notify_all(events: list[tuple[str, str]], data: dict | None = None, ttl_hours: float = 24 * 7) -> None:
    """Telefona gider; gidemeyen kaybolmaz (giden kutusunda bekler, PC'de de görünür)."""
    if events:
        from jarvis.notify import outbox

        outbox.push_many(events, "okul", data, ttl_hours)


class EmptyPage(RuntimeError):
    """Sayfa boş/bakımda geldi: görüntü saklanmaz (yoksa düzelince her şey "yeni" diye bildirilirdi)."""


EMPTY_ACCEPT = timedelta(hours=36)  # liste bu kadar süre boş kalırsa gerçekten boştur (yeni dönem)


def _guard_empty(source: str, old: dict | None, new: dict, keys: tuple[str, ...], now: datetime | None = None) -> None:
    """Önceden dolu olan listeler birden boşaldıysa (bakım, yarım sayfa) eskisini korur.

    - Hepsi boşsa: EmptyPage (görüntü saklanmaz).
    - Sadece biri boşsa: o liste eski haliyle taşınır; yoksa düzelince hepsi "Yeni ödev" diye bildirilirdi.
    - Boşluk 36 saat sürerse kabul edilir: dönem değişince notlar gerçekten boşalıyor ve eski kural
      kontrolü sonsuza dek "sayfa boş" diye durduruyordu (23 Ara denetimi)."""
    now = now or datetime.now()
    since: dict = _load("empty_since") or {}
    before = dict(since)
    empty = [k for k in keys if old and old.get(k) and not new.get(k)]
    for k in keys:
        if k not in empty:
            since.pop(f"{source}:{k}", None)
    fresh = []
    for k in empty:
        at = since.setdefault(f"{source}:{k}", now.isoformat(timespec="seconds"))
        if now - datetime.fromisoformat(at) < EMPTY_ACCEPT:
            fresh.append(k)
        else:
            log.info("%s: %s listesi %s'den beri boş, artık böyle kabul ediliyor", source, k, at)
            since.pop(f"{source}:{k}", None)
    if since != before:
        _store("empty_since", since)
    if fresh and not any(new.get(k) for k in keys):
        raise EmptyPage(f"{source}: sayfa boş geldi")
    for k in fresh:
        log.warning("%s: %s listesi boş geldi, öncekini koruyorum (%d öğe)", source, k, len(old[k]))
        new[k] = old[k]


# ── IEULearn ─────────────────────────────────────────────────────────────────
def check_learn(notify: bool = True) -> dict:
    with _lock:
        new = learn_mod.fetch_snapshot()
        old = _load("learn_snapshot")
        _guard_empty("IEULearn", old, new, ("assignments", "tests", "grades"))
        events = diff_learn(old, new) if old else []
        _store("learn_snapshot", new)
        _record(events)
    if notify:
        _notify_all(events)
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
    from jarvis.testguard import testing

    snap = _load("learn_snapshot")
    if testing() and learn_mod.fetch_snapshot.__module__ == learn_mod.__name__:
        return snap  # testler gerçek IEULearn'e bağlanmasın (23 Ara: boş test veritabanı gerçek ödevleri çekti)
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
            items.append({"kind": "ödev", "id": f"a{a['id']}", "title": a["title"], "course": a["course"], "due": a["due"],
                          "url": a.get("url") or f"{learn_mod.BASE}/student/assignment/{a['id']}"})
    for t in snap["tests"]:
        if t["status"] == "open" and f"exam:{t['id']}" not in done_tests and t["closes"] \
                and datetime.fromisoformat(t["closes"]) > now:
            items.append({"kind": "test", "id": f"t{t['id']}", "title": t["title"], "course": t["course"], "due": t["closes"],
                          "url": t.get("url") or f"{learn_mod.BASE}/student/exam-view?id={t['id']}"})
    return sorted(items, key=lambda x: x["due"])


# Takvimde IEULearn'de olmayan teslimler (sunum, sınav, proje…): "ödevlerim ne durumda" bunları da söyler.
DEADLINE_WORDS = re.compile(r"\b(sunum|proje|sınav|sinav|vize|final|quiz|teslim|ödev|odev|rapor|bütünleme|ara sınav|"
                            r"presentation|exam|midterm|deadline|project)", re.IGNORECASE)


def calendar_deadlines(now: datetime | None = None, days: int = 14) -> list[dict]:
    from jarvis.modules import calendar as cal
    from jarvis.router.intents import tr_lower

    now = now or datetime.now()
    snap = cal.snapshot()
    if not snap:
        return []
    out, seen = [], set()
    for d in range(days + 1):
        day = (now + timedelta(days=d)).date()
        for ev in cal.events_on(day, snap):
            key = (ev.title, ev.start)
            if key in seen or not DEADLINE_WORDS.search(tr_lower(ev.title)):
                continue
            if not ev.all_day and ev.start < now:
                continue
            seen.add(key)
            out.append({"title": ev.title, "due": ev.start.isoformat(timespec="minutes"), "all_day": ev.all_day})
    return out


def short_course(course: str) -> str:
    """'MBP 207 Görsel Programlama II' → 'Görsel Programlama II' (sesli okumada kod gereksiz)."""
    return re.sub(r"^[A-ZÇĞİÖŞÜ]{2,5}\s*\d{2,3}[A-Z]?\s+", "", course).strip() or course


def spoken_left(iso: str, now: datetime | None = None, all_day: bool = False) -> str:
    now = now or datetime.now()
    due = datetime.fromisoformat(iso)
    days = (due.date() - now.date()).days
    if all_day or days >= 1:
        return "bugün" if days <= 0 else "yarın" if days == 1 else f"{days} gün var"
    h = int((due - now).total_seconds() // 3600)
    return f"{h} saat kaldı" if h >= 1 else "bir saatten az kaldı"


def open_on_pc(urls: list[str], limit: int = 6) -> int:
    """Linkleri PC'nin varsayılan tarayıcısında açar (servis kullanıcının oturumunda çalışıyor)."""
    import os

    if os.environ.get("JARVIS_NO_SCHEDULER"):  # testler gerçek tarayıcı açmasın (16 Ara: testler Learn sekmesi biriktirdi)
        return len([u for u in urls[:limit] if u and u.startswith(learn_mod.BASE + "/")])
    n = 0
    for url in urls[:limit]:
        if url and url.startswith(learn_mod.BASE + "/"):  # sadece IEULearn linkleri
            try:
                os.startfile(url)  # noqa: S606
                n += 1
            except OSError as e:
                log.warning("Link açılamadı (%s): %s", url, e)
    return n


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
    _notify_all(out, ttl_hours=24)  # hatırlatma bir günden eskiyse anlamı kalmaz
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


def obs_kapali(now: datetime | None = None) -> str | None:
    """OBS oturumu kapalıysa kaç gündür bakılamadığını söyleyen cümle (noktasız)."""
    if kv_get("obs_session") != "expired":
        return None
    try:
        gun = ((now or datetime.now()).date() - datetime.fromisoformat(_load("obs_snapshot")["fetched_at"]).date()).days
    except (TypeError, KeyError, ValueError):  # hiç bakılmamış
        gun = 0
    return "OBS oturumu kapalı, " + (f"{gun} gündür notlara bakamıyorum" if gun > 0 else "notlara bakamıyorum")


def _obs_hatirlat(now: datetime | None = None) -> None:
    """Oturum kapalı kaldıkça günde bir hatırlatma (26-30 Ara: tek bildirim kaçınca denetim dört gün sessizce durdu)."""
    now = now or datetime.now()
    bugun = now.date().isoformat()
    cumle = obs_kapali(now)
    if not cumle or kv_get("obs_hatirlatma") == bugun:
        return
    from jarvis.notify import outbox

    kv_set("obs_hatirlatma", bugun)
    metin = cumle.removeprefix("OBS oturumu kapalı, ")
    outbox.push("OBS oturumu kapalı", f"{metin[0].upper()}{metin[1:]}. Jarvis → Panel → güvenlik kodu.", "okul",
                {"action": "obs_login"}, replace=True)


def _obs_expired() -> None:
    first_time = kv_get("obs_session") != "expired"
    kv_set("obs_session", "expired")
    if first_time:
        kv_set("obs_hatirlatma", datetime.now().date().isoformat())  # bugünkü haber bu; hatırlatma yarından itibaren
        _notify_all([("OBS oturumu kapandı", "Notları kontrol edebilmem için güvenlik kodunu gir: Jarvis → Panel.")],
                    {"action": "obs_login"})


def obs_start_login() -> tuple[bytes, str]:
    return _obs.start_login()


def obs_finish_login(code: str) -> None:
    _obs.finish_login(code)
    kv_set("obs_session", "ok")
    from jarvis.notify import outbox

    for baslik in ("OBS oturumu kapandı", "OBS oturumu kapalı"):
        outbox.drop(baslik)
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
        if notify:
            _obs_hatirlat()
        return {"skipped": "session"}
    try:
        with _lock:
            new = {"grades": _obs.fetch_grades(), "attendance": _obs.fetch_attendance(),
                   "fetched_at": datetime.now().isoformat(timespec="seconds")}
            old = _load("obs_snapshot")
            _guard_empty("OBS", old, new, ("grades", "attendance"))
            events = diff_obs(old, new) if old else []
            _store("obs_snapshot", new)
            _record(events)
    except ObsSessionExpired:
        _obs_expired()
        return {"skipped": "expired"}
    if notify:
        _notify_all(events)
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


FAIL_LIMIT = 3  # üst üste bu kadar başarısız kontrol → tek bildirim
# Sık kontrol edilenlerde kısa kesinti uyarı vermesin (learn 15 dk'da bir → ~2 saat)
FAIL_LIMITS = {"learn": 8}
_SITE = {"learn": "IEULearn", "obs": "OBS", "youtube": "YouTube", "tiktok": "TikTok"}


def checked(name: str, fn) -> None:
    """Zamanlanmış okul kontrolü. Üst üste FAIL_LIMIT kez başarısız olursa telefona BİR kez haber verir;
    ilk başarılı kontrolde sayaç sıfırlanır ve (bildirim gittiyse) "düzeldi" denir."""
    key = f"check_fail_{name}"
    state = _load(key) or {"count": 0, "notified": False}
    try:
        res = fn()
    except Exception as e:
        state["count"] += 1
        state["last_error"] = str(e)[:200]
        from jarvis.modules.tiktok import TikTokError
        from jarvis.modules.youtube import YouTubeError

        (log.warning if isinstance(e, (ObsError, learn_mod.LearnError, YouTubeError, TikTokError, EmptyPage))
         else log.exception)(
            "%s kontrolü başarısız (%d. kez): %s", name, state["count"], e)
        if state["count"] >= FAIL_LIMITS.get(name, FAIL_LIMIT) and not state["notified"]:
            from jarvis.notify import outbox

            outbox.push(f"{_SITE[name]} kontrol edilemiyor",
                        f"Üst üste {state['count']} kontrol başarısız oldu. Son hata: {state['last_error'][:120]}",
                        "sistem", ttl_hours=48, replace=True)
            state["notified"] = True
        _store(key, state)
        return
    if isinstance(res, dict) and res.get("skipped"):  # ör. OBS oturumu kapalı: ne hata ne düzelme sayılır
        return
    if state["count"]:
        if state["notified"]:
            from jarvis.notify import outbox

            outbox.drop(f"{_SITE[name]} kontrol edilemiyor")  # hiç ulaşmadıysa ikisini birden yollamanın anlamı yok
            outbox.push(f"{_SITE[name]} yine çalışıyor", "Kontroller tekrar başarılı.", "sistem", ttl_hours=24,
                        replace=True)
        _store(key, {"count": 0, "notified": False})


# Zamanlama: jarvis/scheduler/jobs.py
