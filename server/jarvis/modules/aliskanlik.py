"""Alışkanlıklar (24 Ara, Deniz: "alışkanlık olarak kaydettiği şeyleri hep yapsın, emin değilse sorsun").

Yeni kayıt tutulmaz: Deniz'in verdiği komutlar (`message` tablosu) yerelde taranır, Claude çağrılmaz. Aynı komut farklı günlerde
aynı saatlerde verildiyse alışkanlıktır. Belirginse kendiliğinden yapılır; kararsızsa ya da PC'yi kapatmak gibi bir işse sorulur.
Yalnız IZINLI ve SOR listesindeki işler: mail, silme, ajan görevi, paylaşım, alışveriş hiçbir zaman alışkanlık olmaz.
"""

from __future__ import annotations

import ctypes
import json
import logging
import threading
from collections import defaultdict
from datetime import datetime, time as saat_, timedelta, timezone

log = logging.getLogger("jarvis.aliskanlik")
KV, KAPALI = "aliskanliklar", "aliskanlik_kapali"
IZINLI = {"isik", "ses", "mod", "youtube", "web", "git", "hava", "haber", "mail_liste", "takvim", "ozet", "odev", "not",
          "devamsizlik", "kontrol", "yerlesim", "kure_yer", "sure"}
SOR = {"pc_guc", "iyi_geceler", "ekran_kapat", "uygulama_kapat", "oyna"}
GUN, PENCERE = 28, 30            # taranan gün; dakika
EMIN, KARARSIZ = (5, 0.7), (3, 0.5)  # (en az farklı gün, uygun günlerin oranı)
_kilit = threading.RLock()


def _acik_mi(ad: str) -> bool:
    return ad in IZINLI or ad in SOR or ad.startswith("muzik_")


# ── Bulma (saf) ──
def bul(olaylar: list[tuple[datetime, str, str]], simdi: datetime) -> list[dict]:
    """olaylar: (yerel an, sade komut, niyet). [{k, c, i, dk, tur, gun, oran, emin}]"""
    bas = simdi.date() - timedelta(days=GUN)
    grup: dict[tuple[str, str], list[datetime]] = defaultdict(list)
    niyet: dict[str, str] = {}
    for t, c, i in olaylar:
        if t.date() >= bas and t <= simdi and _acik_mi(i):
            niyet[c] = i
            grup[(c, "hafta içi" if t.weekday() < 5 else "hafta sonu")].append(t)
    out = []
    for (c, tur), v in grup.items():
        dk = sorted((t.hour * 60 + t.minute, t.date()) for t in v)
        en: tuple[int, list] = (0, [])
        for m, _ in dk:  # en kalabalık bir saatlik pencere
            ic = [x for x in dk if m <= x[0] <= m + 2 * PENCERE]
            if len({g for _, g in ic}) > en[0]:
                en = (len({g for _, g in ic}), ic)
        gunler = {g for _, g in en[1]}
        if len(gunler) < KARARSIZ[0]:
            continue
        ilk, son = min(gunler), simdi.date()
        uygun = sum(1 for n in range((son - ilk).days + 1) if ((ilk + timedelta(days=n)).weekday() < 5) == (tur == "hafta içi")
                    and (ilk + timedelta(days=n) < son or son in gunler))
        oran = len(gunler) / max(1, uygun)
        if oran < KARARSIZ[1] or (son - max(gunler)).days > 10:
            continue
        orta = sorted(m for m, _ in en[1])[len(en[1]) // 2]
        emin = len(gunler) >= EMIN[0] and oran >= EMIN[1] and niyet[c] not in SOR
        out.append({"k": f"{c}|{tur}", "c": c, "i": niyet[c], "dk": orta, "tur": tur, "gun": len(gunler), "oran": round(oran, 2), "emin": emin})
    # Birbirinin tersi iki komut aynı saatteyse (ışığı aç / kapat) hiçbiri kesin değildir
    for a in out:
        for b in out:
            if a is not b and a["i"] == b["i"] and a["tur"] == b["tur"] and abs(a["dk"] - b["dk"]) < 20:
                a["emin"] = False
    return sorted(out, key=lambda x: (x["dk"], x["c"]))


def olaylar(gun: int = GUN) -> list[tuple[datetime, str, str]]:
    from sqlmodel import select

    from jarvis.router.intents import _clean
    from jarvis.storage.db import Message, session

    with session() as s:
        v = s.exec(select(Message).where(Message.created_at >= datetime.now(timezone.utc) - timedelta(days=gun))
                   .order_by(Message.id)).all()  # type: ignore[arg-type]
    out = []
    for a, b in zip(v, v[1:]):
        if a.role == "user" and b.role == "jarvis" and b.source == "router" and b.intent and _acik_mi(b.intent):
            t = (a.created_at if a.created_at.tzinfo else a.created_at.replace(tzinfo=timezone.utc)).astimezone().replace(tzinfo=None)
            out.append((t, _clean(a.text), b.intent))
    return out


# ── Durum: {anahtar: {d: "hep"|"yok", son: gün, sor: cevapsız soru, sus: gün}} ──
def _oku() -> dict:
    from jarvis.storage.db import kv_get

    try:
        v = json.loads(kv_get(KV) or "{}")
        return v if isinstance(v, dict) else {}
    except ValueError:
        return {}


def _koy(k: str, /, **d) -> None:
    from jarvis.storage.db import kv_set

    with _kilit:
        v = _oku()
        v[k] = {**v.get(k, {}), **d}
        kv_set(KV, json.dumps(v, ensure_ascii=False))


def acik(ac: bool | None = None) -> bool:
    from jarvis.storage.db import kv_get, kv_set

    if ac is not None:
        kv_set(KAPALI, None if ac else "1")
    return kv_get(KAPALI) != "1"


def liste(simdi: datetime | None = None) -> list[dict]:
    """Bilinen alışkanlıklar + Deniz'in "hep yap" dedikleri (geçmişten silinse de sürer)."""
    d = _oku()
    v = [a for a in bul(olaylar(), simdi or datetime.now()) if d.get(a["k"], {}).get("d") != "yok"]
    for a in v:
        if d.get(a["k"], {}).get("d") == "hep":
            a["emin"] = True
    var = {a["k"] for a in v}
    v += [{**x["a"], "emin": True} for k, x in d.items() if x.get("d") == "hep" and k not in var and x.get("a")]
    return sorted(v, key=lambda x: x["dk"])


def saat(a: dict) -> str:
    return f"{a['dk'] // 60:02d}:{a['dk'] % 60:02d}"


def anlat(a: dict) -> str:
    return f"{a['tur']} {saat(a)} civarı \"{a['c']}\""


def sil(k: str) -> bool:
    if not any(a["k"] == k for a in liste()):
        return False
    _koy(k, d="yok", a=None)
    return True


def hep(k: str) -> bool:
    a = next((a for a in liste() if a["k"] == k), None)
    if a:
        _koy(k, d="hep", sor=0, a=a)
    return bool(a)


# ── Uygulama ──
def _mesgul() -> bool:
    """Tam ekran oyun, film ya da sunum."""
    n = ctypes.c_int()
    return ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(n)) == 0 and n.value in (2, 3, 4)


def _soyle(metin: str, simdi: datetime) -> None:
    from jarvis.modules import kisisel, kure
    from jarvis.voice.kulak import TAKIP, kulak, ses
    import time

    kure.kart(ben=metin, sure=max(8, len(metin) / 10))
    if saat_(8) <= simdi.time() < saat_(23) and not kisisel.misafir():
        ses.soyle(metin)
    kulak.takip_son = time.monotonic() + max(TAKIP, 20)


def sira(simdi: datetime, v: list[dict], d: dict, bugun: list[tuple[datetime, str, str]]) -> dict | None:
    """Şimdi yapılacak ya da sorulacak alışkanlık (saf)."""
    dk, gun = simdi.hour * 60 + simdi.minute, simdi.date().isoformat()
    for a in v:
        x = d.get(a["k"], {})
        if (simdi.weekday() < 5) != (a["tur"] == "hafta içi") or not 0 <= dk - a["dk"] <= PENCERE:
            continue
        if x.get("son") == gun or x.get("d") == "yok" or (not a["emin"] and x.get("sus", "") > gun):
            continue
        # Bu saatlerde kendisi verdi (ya da aynı işin başka biçimini istedi): karışma
        if any(i == a["i"] and abs((simdi - t).total_seconds()) < 5400 for t, _, i in bugun):
            continue
        return a
    return None


def bak(simdi: datetime | None = None) -> str | None:
    """5 dakikada bir. Dönen: yapılan/sorulan (test için)."""
    from jarvis.modules import pc
    from jarvis.router import intents, pending

    simdi = simdi or datetime.now()
    if not acik() or pc.user_away(10):
        return None
    # Bülten yalnız doğrudan istekle açılır. Eski alışkanlıklar da ağ isteği başlatmaz.
    a = sira(simdi, [x for x in liste(simdi) if x["i"] != "haber"], _oku(), olaylar(1))
    if a is None:
        return None
    if a["emin"]:
        _koy(a["k"], son=simdi.date().isoformat())
        r = intents.route(a["c"], False, True)  # from_model: güç gibi işler yine sorar
        if r is None:
            return None
        _koy("_son", k=a["k"], t=simdi.isoformat())
        log.info("Alışkanlık yapıldı: %s", a["k"])
        if not _mesgul():
            _soyle(f"Alışkanlığın üzere: {r.speak}", simdi)
        return a["k"]
    if _mesgul() or pending.peek():
        return None  # sonra yine bakılır
    n = _oku().get(a["k"], {}).get("sor", 0) + 1
    _koy(a["k"], son=simdi.date().isoformat(), sor=n, **({"sus": (simdi.date() + timedelta(days=14)).isoformat(), "sor": 0} if n >= 3 else {}))
    pending.ask("aliskanlik", timedelta(minutes=5), k=a["k"], c=a["c"])
    soru = f"Bu saatlerde genelde \"{a['c']}\" diyorsun. Yapayım mı?"
    _soyle(soru, simdi)
    return a["k"]


def evet(k: str, c: str) -> str:
    from jarvis.router import intents

    a = next((a for a in liste() if a["k"] == k), None)
    if a and a["i"] not in SOR:
        hep(k)
    elif a:
        _koy(k, sor=0)
    # Bu "evet" Deniz'in: PC'yi kapatmak gibi işler kendi onayını ayrıca sorar
    r = intents.route(c, False, True)
    s = r.speak if r else "Yapamadım."
    return s + (" Bundan sonra kendim yaparım." if a and a["i"] not in SOR else "")


def bunu_yapma(simdi: datetime | None = None) -> str | None:
    """Az önce kendiliğinden yapılan alışkanlığı bırakır; yoksa None (cümle başka anlama gelir)."""
    x = _oku().get("_son") or {}
    if not x.get("k") or (simdi or datetime.now()) - datetime.fromisoformat(x["t"]) > timedelta(minutes=15):
        return None
    _koy(x["k"], d="yok", a=None)
    _koy("_son", k=None)
    return f"Tamam, \"{x['k'].split('|')[0]}\" işini kendiliğimden yapmam."


