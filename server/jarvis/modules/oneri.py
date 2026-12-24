"""Sabah önerileri (24 Ara, Deniz; fikir OpenUltron proactive_agent): gece gelenlere bakıp en çok üç iş önerir.

Model çağrılmaz, kota harcamaz. Öneri kendiliğinden yapılmaz: "birincisini yap" / "hepsini yap" denince yapılır.
Güvenilmeyen metin (mail konusu, ödev adı) komuta karışmaz: hatırlatma doğrudan kurulur, komutlar sabittir.
"""

from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta

log = logging.getLogger("jarvis.oneri")
KV = "oneriler"


def _hatirlat(an: datetime, ne: str) -> dict:
    return {"is": "hatirlat", "an": an.isoformat(timespec="minutes"), "ne": ne[:120]}


def _odev(now: datetime) -> list[dict]:
    from jarvis.modules import school

    snap = school._load("learn_snapshot")
    out = []
    for i in school.pending_work(snap, now) if snap else []:
        due = datetime.fromisoformat(i["due"]).replace(tzinfo=None)
        kalan = due - now
        if timedelta(hours=1) < kalan < timedelta(hours=40):
            an = max(now + timedelta(hours=1), min(now.replace(hour=18, minute=0, second=0, microsecond=0), due - timedelta(hours=3)))
            if an < due - timedelta(minutes=30):
                ders = school.short_course(i["course"])
                ne = "test" if i["kind"] == "test" else "ödev"
                kac = school.spoken_left(i["due"], now)
                out.append({"metin": f"{ders} {ne}inin teslimi {kac}; saat {an:%H:%M} civarı hatırlatayım.",
                            **_hatirlat(an, f"{ders}: {i['title']}")})
    return out[:1]


def _takvim(now: datetime) -> list[dict]:
    from jarvis.modules import calendar as cal

    snap = cal.snapshot()
    for e in cal.events_on(now.date(), snap) if snap else []:
        saat = cal.clock(e, now.date())
        if len(saat) != 5 or saat[2] != ":":
            continue  # tüm gün
        an = datetime.combine(now.date(), datetime.strptime(saat, "%H:%M").time()) - timedelta(minutes=45)
        if an > now + timedelta(minutes=10):
            return [{"metin": f"İlk işin saat {saat}, {e.title}; 45 dakika önce haber vereyim.", **_hatirlat(an, f"{saat} {e.title}")}]
        if an > now - timedelta(minutes=45):
            return []
    return []


def _mail() -> list[dict]:
    from jarvis.modules import posta

    n = len(posta.liste(n=8)) if posta.bagli() else 0
    if n < 2:
        return []
    return [{"metin": f"{'En az ' if n == 8 else ''}{n} okunmamış mailin var; kimden ve ne olduklarını söyleyeyim.", "is": "komut", "komut": "maillerim neler"}]


def _disk() -> list[dict]:
    from jarvis.modules import kisisel

    bos = kisisel.gosterge()["disk"]
    return [{"metin": f"C diskinde {bos} gigabayt kalmış; geçici dosyaları temizleyeyim.", "is": "komut", "komut": "geçici dosyaları temizle"}] if bos < 15 else []


def _hava() -> list[dict]:
    from jarvis.modules import commands

    h = commands.hava_ozet()
    return [{"metin": f"Yağış ihtimali yüzde {h['yagis']}, şemsiye al.", "is": ""}] if h and h["yagis"] >= 60 else []


def uret(now: datetime | None = None) -> list[dict]:
    from jarvis.storage.db import kv_set

    now, out = now or datetime.now(), []
    for fn in (lambda: _odev(now), lambda: _takvim(now), _mail, _disk, _hava):
        try:
            out += fn()
        except Exception:  # noqa: BLE001 - biri okunamazsa ötekiler sürsün
            log.exception("Öneri kaynağı okunamadı")
    kv_set(KV, json.dumps({"gun": now.date().isoformat(), "liste": out[:3]}, ensure_ascii=False))
    return out[:3]


def liste() -> list[dict]:
    from jarvis.storage.db import kv_get

    try:
        d = json.loads(kv_get(KV) or "{}")
        return d["liste"] if d.get("gun") == date.today().isoformat() else []
    except (ValueError, KeyError, TypeError):
        return []


def metin(v: list[dict]) -> tuple[str, str]:
    """(söylenecek, ekranda) — öneri yoksa boş."""
    if not v:
        return "", ""
    yapilir = any(o["is"] for o in v)
    if len(v) == 1:
        s = f"Bir önerim var: {v[0]['metin']}" + (" İstersen \"öneriyi yap\" de." if yapilir else "")
    else:
        sira = ("Birincisi", "İkincisi", "Üçüncüsü")
        s = f"{'İki' if len(v) == 2 else 'Üç'} önerim var. " + " ".join(f"{sira[i]}: {o['metin']}" for i, o in enumerate(v)) + \
            (" \"Birincisini yap\" ya da \"hepsini yap\" de." if yapilir else "")
    return s, "**Öneriler:**\n" + "\n".join(f"{i}. {o['metin']}" for i, o in enumerate(v, 1))


def yap(i: int | None) -> str | None:
    """i: 0'dan sıra, None = hepsi. Öneri yoksa None (cümle başka anlama gelebilir)."""
    from jarvis.modules import commands
    from jarvis.router import intents
    from jarvis.storage.db import kv_set

    v = liste()
    if not v or (i is not None and i >= len(v)):
        return None
    out = []
    for o in v if i is None else [v[i]]:
        if o["is"] == "hatirlat":
            sn = int((datetime.fromisoformat(o["an"]) - datetime.now()).total_seconds())
            if sn < 60:
                out.append("Birinin saati geçmiş, kurmadım.")
            else:
                commands.add_timer(sn, o["ne"])
                out.append(f"Saat {o['an'][11:16]} için hatırlatma kurdum.")
        elif o["is"] == "komut":
            r = intents.route(o["komut"])
            out.append(r.speak if r else "Birini yapamadım.")
    if not out:
        return "Bunda benim yapacağım bir şey yok."
    kalan = [] if i is None else [o for k, o in enumerate(v) if k != i]
    if i is None or len(v) == 1:
        kv_set(KV, json.dumps({"gun": date.today().isoformat(), "liste": kalan}, ensure_ascii=False))
    return " ".join(out)
