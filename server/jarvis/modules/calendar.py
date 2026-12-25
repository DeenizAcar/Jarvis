"""Takvim (brief §5.3): telefon CalendarContract ile TÜM takvimleri okur ve buraya senkronlar.

PC takvimi kendisi okumaz; telefonun gönderdiği son pencere (dünden ~2 hafta sonrasına)
KV'de `calendar_snapshot` olarak tutulur. "Bugün/yarın/bu hafta ne var" ve sabah özeti
buradan okunur. Senkron eskiyse cevaba not düşülür.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone

from jarvis.storage.db import kv_get, kv_set

log = logging.getLogger("jarvis.calendar")
KEY = "calendar_snapshot"
GUN = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
AY = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos",
      "Eylül", "Ekim", "Kasım", "Aralık"]
STALE_AFTER = timedelta(hours=12)
MAX_EVENTS = 2000


@dataclass
class Event:
    title: str
    start: datetime  # yerel saat (naive); tüm gün etkinlikte gece yarısı
    end: datetime    # tüm gün etkinlikte bitiş günü HARİÇ (ertesi gece yarısı)
    all_day: bool
    location: str = ""
    calendar: str = ""
    id: int = 0            # telefondaki etkinlik kimliği (APK 0.8.3+; eskide 0)
    repeats: bool = False

    def on(self, day: date) -> bool:
        a, b = datetime.combine(day, time()), datetime.combine(day + timedelta(days=1), time())
        return self.start < b and (self.end > a or (self.end == self.start and self.start >= a))

    def to_dict(self) -> dict:
        return {"title": self.title, "start": self.start.isoformat(timespec="minutes"),
                "end": self.end.isoformat(timespec="minutes"), "all_day": self.all_day,
                "location": self.location, "calendar": self.calendar, "id": self.id, "repeats": self.repeats}


def _from_phone(e: dict) -> Event | None:
    """Telefon: begin/end epoch milisaniye. Tüm gün etkinlikler UTC gece yarısında saklanır."""
    try:
        begin, end = int(e["begin"]), int(e.get("end") or e["begin"])
        all_day = bool(e.get("all_day"))
        if all_day:
            s = datetime.fromtimestamp(begin / 1000, timezone.utc).replace(tzinfo=None)
            t = datetime.fromtimestamp(end / 1000, timezone.utc).replace(tzinfo=None)
        else:  # PC'nin yerel saatine (İstanbul) çevir
            s = datetime.fromtimestamp(begin / 1000)
            t = datetime.fromtimestamp(end / 1000)
        title = (str(e.get("title") or "").strip() or "(başlıksız)")[:200]
        return Event(title, s, max(t, s), all_day, str(e.get("location") or "")[:200],
                     str(e.get("calendar") or "")[:100], int(e.get("id") or 0), bool(e.get("repeats")))
    except (KeyError, TypeError, ValueError, OSError):
        return None


def store(events: list[dict], range_start: int | None = None, range_end: int | None = None) -> int:
    parsed = [ev for ev in (_from_phone(e) for e in events[:MAX_EVENTS]) if ev]
    parsed.sort(key=lambda ev: (ev.start, not ev.all_day))
    snap = {
        "synced_at": datetime.now().isoformat(timespec="milliseconds"),
        "range_start": datetime.fromtimestamp(range_start / 1000).isoformat(timespec="minutes") if range_start else None,
        "range_end": datetime.fromtimestamp(range_end / 1000).isoformat(timespec="minutes") if range_end else None,
        "events": [ev.to_dict() for ev in parsed],
    }
    kv_set(KEY, json.dumps(snap, ensure_ascii=False))
    log.info("Takvim senkronlandı: %d etkinlik", len(parsed))
    return len(parsed)


def snapshot() -> dict | None:
    raw = kv_get(KEY)
    return json.loads(raw) if raw else None


def _events(snap: dict) -> list[Event]:
    return [Event(e["title"], datetime.fromisoformat(e["start"]), datetime.fromisoformat(e["end"]),
                  e["all_day"], e.get("location", ""), e.get("calendar", ""), e.get("id", 0), e.get("repeats", False)) for e in snap["events"]]


def events_on(day: date, snap: dict | None = None) -> list[Event]:
    snap = snap if snap is not None else snapshot()
    return [ev for ev in _events(snap) if ev.on(day)] if snap else []


def covers(day: date, snap: dict) -> bool:
    """Telefonun gönderdiği pencere bu günü kapsıyor mu?"""
    end = snap.get("range_end")
    return end is None or datetime.fromisoformat(end).date() >= day


def stale_note(snap: dict, now: datetime | None = None) -> str | None:
    age = (now or datetime.now()) - datetime.fromisoformat(snap["synced_at"])
    if age <= STALE_AFTER:
        return None
    h = int(age.total_seconds() // 3600)
    when = f"{h // 24} gün" if h >= 48 else f"{h} saat"
    return f"Takvim en son {when} önce telefondan alındı; uygulamayı açınca güncellenir."


# ── metin ────────────────────────────────────────────────────────────────────
def fmt_day(day: date, today: date) -> str:
    if day == today:
        return "Bugün"
    if day == today + timedelta(days=1):
        return "Yarın"
    return f"{day.day} {AY[day.month - 1]} {GUN[day.weekday()]}"


def clock(ev: Event, day: date) -> str:
    if ev.all_day:
        return "tüm gün"
    s = ev.start.strftime("%H:%M") if ev.start.date() == day else "önceki günden"
    return s if ev.end <= ev.start else f"{s}–{ev.end:%H:%M}"


def _spoken_time(ev: Event, day: date) -> str:
    if ev.all_day:
        return "tüm gün"
    if ev.start.date() != day:
        return "önceki günden devam eden"
    return f"saat {ev.start:%H:%M}" if ev.start.minute else f"saat {ev.start.hour}"


def line(ev: Event, day: date) -> str:
    loc = f" · {ev.location}" if ev.location else ""
    return f"- {clock(ev, day)}  {ev.title}{loc}"


def speak_day(events: list[Event], day: date, today: date, limit: int = 4) -> str:
    label = fmt_day(day, today)
    if not events:
        return f"{label} takviminde bir şey yok."
    timed = [ev for ev in events if not ev.all_day]
    allday = [ev for ev in events if ev.all_day]
    parts = [f"{_spoken_time(ev, day)} {ev.title}" for ev in timed[:limit]]
    parts += [ev.title for ev in allday[:max(0, limit - len(parts))]]
    rest = len(events) - len(parts)
    text = f"{label} {len(events)} etkinlik var: " + ", ".join(parts)
    return text + (f", ve {rest} tane daha." if rest > 0 else ".")


def answer_days(days: list[date], now: datetime | None = None) -> tuple[str, str]:
    """(speak, display): bir ya da birkaç gün için takvim cevabı."""
    now = now or datetime.now()
    today = now.date()
    snap = snapshot()
    if not snap:
        msg = ("Takvimi henüz telefondan almadım. Jarvis uygulamasını açıp takvim iznini verirsen "
               "birkaç saniyede gelir.")
        return msg, msg
    shown, spoken, empty = [], [], []
    for day in days:
        evs = events_on(day, snap)
        if not covers(day, snap):
            shown.append(f"**{fmt_day(day, today)}:** telefonun gönderdiği aralığın dışında.")
            continue
        if evs or len(days) == 1:
            shown.append(f"**{fmt_day(day, today)}**\n" + ("\n".join(line(e, day) for e in evs) or "- boş"))
        else:
            empty.append(fmt_day(day, today))
        if len(days) == 1:
            spoken.append(speak_day(evs, day, today))
    if empty:
        shown.append(("Boş günler: " if len(empty) < len(days) else "Hepsi boş: ") + ", ".join(empty))
    if len(days) > 1:
        busy = [(d, events_on(d, snap)) for d in days if covers(d, snap)]
        busy = [(d, evs) for d, evs in busy if evs]
        total = sum(len(evs) for _, evs in busy)
        if not total:
            spoken.append("Bu aralıkta takviminde bir şey yok.")
        else:
            first_d, first_evs = busy[0]
            label = fmt_day(first_d, today)
            label = label.lower() if first_d <= today + timedelta(days=1) else label
            spoken.append(f"Toplam {total} etkinlik var, {len(busy)} güne yayılmış. İlki {label}: "
                          f"{first_evs[0].title}.")
    note = stale_note(snap, now)
    display = "\n\n".join(shown) + (f"\n\n_{note}_" if note else "")
    speak = " ".join(spoken) + (" Not: takvim bir süredir güncellenmedi." if note else "")
    return speak, display


def week_days(today: date, which: str) -> list[date]:
    if which == "bu hafta":  # bugünden pazar gününe kadar
        return [today + timedelta(days=i) for i in range(7 - today.weekday())]
    if which == "hafta sonu":
        if today.weekday() == 6:  # Pazar: sadece bugün (eskiden Pazartesi'yi de getiriyordu)
            return [today]
        sat = today + timedelta(days=5 - today.weekday())
        return [d for d in (sat, sat + timedelta(days=1)) if d >= today]
    if which == "haftaya":  # gelecek hafta pazartesi–pazar
        mon = today + timedelta(days=7 - today.weekday())
        return [mon + timedelta(days=i) for i in range(7)]
    return [today + timedelta(days=i) for i in range(7)]  # önümüzdeki 7 gün
