"""Ses düzeltmeleri (24 Ara, Deniz: "bazen hala dediklerim yanlış anlaşılabiliyor"). Whisper'ın yanlış yazdığı sözü öğrenir.

Kaynaklar: Wispr ile Whisper'ın farkı, yanlış anlaşılan cümlenin hemen ardından söylenen doğrusu, Claude'un komuta çevirdiği
cümle, Deniz'in öğrettiği ("X dersem Y anla"). Kendiliğinden bulunan düzeltme ancak ikinci kez görülünce uygulanır. Hepsi yerel.
"""

from __future__ import annotations

import difflib
import json
import re
import threading
import time
from datetime import date

KV, EN_COK, ESIK = "ses_sozluk", 200, 2
_kilit = threading.RLock()
_ASCII = str.maketrans("çğıöşüâîû", "cgiosuaiu")
_YOK = set("evet hayır tamam iptal dur yap aç kapat sil gönder jarvis ultron var yok ne bu şu o ve bir iki üç dört beş altı yedi sekiz dokuz on".split())
_onbellek: tuple[float, list[dict]] = (-1e9, [])


def _k(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", s.replace("'", "").replace("’", "").replace("I", "ı").replace("İ", "i").lower())).strip()


def liste() -> list[dict]:
    """[{y: yanlış, d: doğru, n: kaç kez, t: gün}]"""
    from jarvis.storage.db import kv_get

    global _onbellek
    if time.monotonic() - _onbellek[0] > 5:
        try:
            v = json.loads(kv_get(KV) or "[]")
        except ValueError:
            v = []
        _onbellek = (time.monotonic(), [x for x in v if isinstance(x, dict) and x.get("y") and x.get("d")])
    return list(_onbellek[1])


def _yaz(v: list[dict]) -> None:
    from jarvis.storage.db import kv_set

    global _onbellek
    kv_set(KV, json.dumps(v[-EN_COK:], ensure_ascii=False) if v else None)
    _onbellek = (-1e9, [])


def duzelt(metin: str) -> str:
    """Öğrenilmiş yanlışları doğrusuyla değiştirir (tam sözcük)."""
    for x in sorted((x for x in liste() if x["n"] >= ESIK), key=lambda x: -len(x["y"])):
        kal = r"[\s,.'’]+".join(re.escape(s) for s in x["y"].split())
        kal = kal.replace("i", "[iİI]").replace("ı", "[ıI]")
        metin = re.sub(rf"(?<!\w){kal}(?!\w)", lambda m: x["d"], metin, flags=re.I)
    return metin


def ipucu(sinir: int = 200) -> str:
    """Whisper'a verilecek özel sözcükler: öğrenilmiş doğrular."""
    out: list[str] = []
    for x in reversed(liste()):
        if x["n"] >= ESIK and x["d"] not in out and len(" ".join(out)) + len(x["d"]) < sinir:
            out.append(x["d"])
    return " ".join(out)


def _benzer(a: str, b: str) -> float:
    a, b = (s.translate(_ASCII).replace(" ", "") for s in (a, b))
    return difflib.SequenceMatcher(None, a, b).ratio()


def farklar(yanlis: str, dogru: str) -> list[tuple[str, str]]:
    """İki cümle arasındaki, sesi benzeyen kısa söz farkları."""
    a, b = _k(yanlis).split(), _k(dogru).split()
    if not a or not b or a == b or max(len(a), len(b)) > 25:
        return []
    ham = dogru.split()
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "replace" or i2 - i1 > 3 or j2 - j1 > 3:
            continue
        y, d = " ".join(a[i1:i2]), " ".join(b[j1:j2])
        if len(y) < 4 or len(d) < 4 or any(s in _YOK or s.isdigit() for s in (*a[i1:i2], *b[j1:j2])):
            continue
        if _benzer(y, d) >= 0.55:
            out.append((y, " ".join(ham[j1:j2]).strip(" ,.!?") if len(ham) == len(b) else d))
    # Cümlenin yarısından çoğu farklıysa bu bir düzeltme değil, başka bir cümledir
    return out if sum(len(y.split()) for y, _ in out) <= max(1, len(a) * 0.6) else []


def _dogru_soz(y: str) -> bool:
    """Bu söz daha önce doğru anlaşılan cümlelerde geçtiyse yanlış sayılmaz ("ışığı" → "ışığımı" öğrenilmesin)."""
    from sqlmodel import select

    from jarvis.storage.db import Message, session

    with session() as s:
        v = s.exec(select(Message).order_by(Message.id.desc()).limit(1500)).all()  # type: ignore[union-attr]
    kal = re.compile(rf"(?<!\w){re.escape(y)}(?!\w)")
    v = v[::-1]
    return sum(1 for a, b in zip(v, v[1:]) if a.role == "user" and b.source == "router" and kal.search(_k(a.text))) >= 2


def ogren(yanlis: str, dogru: str) -> int:
    """Farkları aday yapar; ikinci görülüşte uygulanır. Dönen: yeni ya da güçlenen düzeltme sayısı."""
    n = 0
    for y, d in farklar(yanlis, dogru):
        if _dogru_soz(y):
            continue
        with _kilit:
            v = liste()
            x = next((x for x in v if x["y"] == y), None)
            if x and _k(x["d"]) == _k(d):
                x["n"] = min(99, x["n"] + 1)
            elif x and x["n"] < ESIK:
                x.update(d=d, n=1)
            elif not x:
                v.append({"y": y, "d": d, "n": 1})
            else:
                continue
            next(x for x in v if x["y"] == y)["t"] = date.today().isoformat()
            _yaz(v)
            n += 1
    return n


def ogret(y: str, d: str) -> str:
    """Deniz'in ağzından: hemen uygulanır."""
    y, d = _k(y), re.sub(r"\s+", " ", d).strip(" ,.!?\"'")
    if len(y) < 3 or not d or _k(d) == y:
        return "Bunu öğrenemedim, \"X dersem Y anla\" diye söyle."
    if all(s in _YOK for s in y.split()):
        return "Bu sözü değiştirmem, onayların karışır."
    with _kilit:
        _yaz([*(x for x in liste() if x["y"] != y), {"y": y, "d": d, "n": 99, "t": date.today().isoformat()}])
    return f"Tamam, \"{y}\" duyarsam \"{d}\" anlayacağım."


def sil(y: str) -> bool:
    with _kilit:
        v = liste()
        kalan = [x for x in v if x["y"] != _k(y)]
        if len(kalan) == len(v):
            return False
        _yaz(kalan)
        return True


# ── Sohbetten: anlaşılmayan cümle + hemen ardından doğrusu ──
_son: tuple[float, str] = (-1e9, "")


def sohbet(metin: str, anlasildi: bool) -> None:
    global _son
    if not anlasildi:
        _son = (time.monotonic(), metin)
        return
    t, eski = _son
    _son = (-1e9, "")
    if eski and time.monotonic() - t < 60 and _benzer(_k(eski), _k(metin)) >= 0.6:
        ogren(eski, metin)
