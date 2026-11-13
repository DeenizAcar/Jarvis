"""Seslendirmeden hemen önce metni "konuşulacak hale" getirir (tüm sesli cevaplar buradan geçer).

- Ders kodları ve uzun ders adları Deniz'in takma adlarına çevrilir ("MBP 205 Nesne Tabanlı
  Programlama II" → "Java"); kod sesli söylenmez. Takma adlar `config.toml` → `[school.course_names]`.
- Saatler yazıya çevrilir: "11:30" → "on bir otuz". (ElevenLabs "11:30"u "on bi tutuz" gibi okuyordu.)

Ekranda gösterilen metin değişmez; sadece `speak` seslendirilirken uygulanır.
"""

from __future__ import annotations

import json
import re

from jarvis.config import load_config
from jarvis.storage.db import kv_get

_BIR = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
_ON = ["", "on", "yirmi", "otuz", "kırk", "elli"]


def number_words(n: int) -> str:
    """0–59 arası sayı (saat/dakika için yeter)."""
    if n == 0:
        return "sıfır"
    return " ".join(w for w in (_ON[n // 10], _BIR[n % 10]) if w)


def _time_words(m: re.Match) -> str:
    h, mi = int(m.group(1)), int(m.group(2))
    if h > 23 or mi > 59:
        return m.group(0)
    hour = number_words(h)
    if mi == 0:
        return hour
    return f"{hour} {'sıfır ' if mi < 10 else ''}{number_words(mi)}"


# 11:30, 9:05, 21.45 (noktalı yazım sadece saat bağlamında: "saat 21.45"). Ondalık sayıları bozmamak için
# noktalı biçim yalnızca "saat" kelimesinden sonra çevrilir.
_TIME_COLON = re.compile(r"(?<![\d:])(\d{1,2}):(\d{2})(?![\d:])")
_TIME_DOT = re.compile(r"(?<=saat )(\d{1,2})\.(\d{2})\b", re.IGNORECASE)


def _known_course_names() -> dict[str, set[str]]:
    """Kod → kayıtlı uzun adlar (IEULearn ve OBS anlık görüntülerinden). Ör. 'MBP 205' → {'Nesne Tabanlı Programlama II'}."""
    names: dict[str, set[str]] = {}
    for key in ("learn_snapshot", "obs_snapshot"):
        raw = kv_get(key)
        if not raw:
            continue
        snap = json.loads(raw)
        courses = [x.get("course", "") for part in ("assignments", "tests", "grades") for x in snap.get(part, [])]
        courses += [f"{x.get('code', '')} {x.get('name', '')}" for part in ("grades", "attendance") for x in snap.get(part, [])]
        for c in courses:
            m = re.match(r"^\s*([A-ZÇĞİÖŞÜ]{2,5})\s*(\d{2,3}[A-Z]?)\s+(.+?)\s*$", c or "")
            if m:
                names.setdefault(f"{m.group(1)} {m.group(2)}", set()).add(m.group(3))
    return names


def course_nicknames(text: str, nicknames: dict[str, str] | None = None) -> str:
    nicknames = nicknames if nicknames is not None else load_config().school.course_names
    if not nicknames or not text:
        return text
    long_names = _known_course_names()
    for code, nick in nicknames.items():
        m = re.match(r"^([A-Za-zÇĞİÖŞÜçğıöşü]+)\s*(\d+[A-Za-z]?)$", code.strip())
        if not m:
            continue
        letters, num = m.groups()
        alts = sorted(long_names.get(f"{letters.upper()} {num}", ()), key=len, reverse=True)
        tail = rf"(?:\s+(?:{'|'.join(re.escape(a) for a in alts)}))?" if alts else ""
        # "MBP 205 Nesne Tabanlı Programlama II", "MBP205", "mbp 205"
        text = re.sub(rf"\b{re.escape(letters)}\s*{re.escape(num)}\b{tail}", nick, text, flags=re.IGNORECASE)
        # Kodsuz geçen uzun ad: "Nesne Tabanlı Programlama II dersinde"
        for a in alts:
            text = re.sub(rf"(?<!\w){re.escape(a)}(?!\w)", nick, text, flags=re.IGNORECASE)
    return text


def for_speech(text: str) -> str:
    text = course_nicknames(text)
    text = _TIME_COLON.sub(_time_words, text)
    return _TIME_DOT.sub(_time_words, text)
