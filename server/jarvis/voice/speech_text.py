"""Seslendirmeden hemen önce metni "konuşulacak hale" getirir (tüm sesli cevaplar buradan geçer).

- Ders kodları ve uzun ders adları Deniz'in takma adlarına çevrilir ("MBP 205 Nesne Tabanlı
  Programlama II" → "Java"); kod sesli söylenmez. Takma adlar `config.toml` → `[school.course_names]`.
- Saatler yazıya çevrilir: "11:30" → "on bir otuz". (ElevenLabs "11:30"u "on bi tutuz" gibi okuyordu.)
- İşaretler sessizce silinmez, söylenir: "%45" → "yüzde 45", "5 > 3" → "5 büyüktür 3", "C#" → "C şarp",
  "₺150" → "150 lira", "22.12.2026" → "22 Aralık 2026". Bağlantının sadece site adı okunur. (23 Ara denetimi:
  eski temizlik "2*3=6"yı "23=6", "a >= b"yi "a = b" diye okutuyordu.)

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


# ── Biçimleme işaretleri ─────────────────────────────────────────────────────
_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D\u20E3\u2022\u25A0-\u25FF]+")


def strip_markup(text: str) -> str:
    """Markdown'ı sesli okunacak düz metne çevirir. Sadece gerçekten biçimleme olan işaretler gider;
    metnin parçası olan `*`, `_`, `>`, `#` kalır (onları `for_speech` söze çevirir)."""
    t = re.sub(r"```.*?(?:```|\Z)", " (kod ekranda) ", text or "", flags=re.S)
    t = re.sub(r"!\[([^\]]*)\]\((?:[^()\s]|\([^()]*\))*\)", r"\1", t)          # resim
    t = re.sub(r"\[([^\]]+)\]\((?:[^()]|\([^()]*\))*\)", r"\1", t)              # bağlantı (adreste parantez olabilir)
    lines = []
    numbered = len(re.findall(r"^\s*\d{1,2}[.)]\s+\S", t, re.M)) > 1  # tek satırlık "1. sınıf" liste değildir
    for ln in t.splitlines():
        ln = ln.strip()
        if re.fullmatch(r"[|\s:+-]*-{2,}[|\s:+-]*|[*_=\s-]{3,}", ln):
            continue  # tablo ayırıcısı / yatay çizgi
        if ln.startswith("|") or ln.count("|") >= 2:
            ln = ", ".join(c.strip() for c in ln.strip("|").split("|") if c.strip())
        ln = re.sub(r"^(?:>\s*)+", "", ln)
        ln = re.sub(r"^#{1,6}\s+", "", ln)
        ln = re.sub(r"^[-*+•▪◦]\s+", "", ln)
        if numbered:
            ln = re.sub(r"^(\d{1,2})[.)]\s+(?=\S)", r"\1: ", ln)
        if ln:
            lines.append(ln)
    # Satır sonu = kısa duraklama (madde listesi tek nefeste okunmasın)
    t = " ".join(ln if i == len(lines) - 1 or re.search(r"[.!?…:;,]$", ln) else ln + "." for i, ln in enumerate(lines))
    t = re.sub(r"(\*\*|__|~~)(?=\S)(.+?)(?<=\S)\1", r"\2", t)
    t = re.sub(r"(?<![\w*])\*(?=[^\s*])([^*]+?)(?<=[^\s*])\*(?![\w*])", r"\1", t)
    t = re.sub(r"(?<!\w)_(?=[^\s_])([^_]+?)(?<=[^\s_])_(?!\w)", r"\1", t)
    t = re.sub(r"`+", "", t)
    t = re.sub(r"\*{2,}|_{2,}|~{2,}", " ", t)
    return re.sub(r"\s+", " ", t).strip()


# ── Sayılar, birimler, işaretler ─────────────────────────────────────────────
_MONTHS = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
_ORDINAL = {"bir": "birinci", "iki": "ikinci", "üç": "üçüncü", "dört": "dördüncü", "beş": "beşinci", "altı": "altıncı",
            "yedi": "yedinci", "sekiz": "sekizinci", "dokuz": "dokuzuncu", "on": "onuncu", "yirmi": "yirminci",
            "otuz": "otuzuncu", "kırk": "kırkıncı", "elli": "ellinci"}
_UNITS = {"°C": "derece", "°": "derece", "km/s": "kilometre saat", "km/h": "kilometre saat", "km/sa": "kilometre saat",
          "m/s": "metre saniye", "GB": "gigabayt", "MB": "megabayt", "TB": "terabayt", "KB": "kilobayt", "kg": "kilo",
          "km": "kilometre", "cm": "santim", "mm": "milimetre", "sn": "saniye", "dk": "dakika", "sa": "saat",
          "ms": "milisaniye", "TL": "lira", "₺": "lira", "$": "dolar", "€": "avro", "£": "sterlin"}
_UNIT_ALT = "|".join(re.escape(u) for u in sorted(_UNITS, key=len, reverse=True))
_COUNTED = (r"(?:dakika|saat|gün|hafta|ay|yıl|saniye|kişi|soru|sayfa|puan|derece|lira|adım|kere|kez|defa|arası|tane|metre|"
            r"kilometre|kilo|gigabayt|megabayt|yaş|test|ödev)")
_ORDINAL_NOUN = (r"(?:sınıf|hafta|madde|soru|ders|gün|ünite|bölüm|dönem|yarıyıl|kat|sıra|vize|adım|sezon|yıl|sayfa|kısım|"
                 r"öğretim|ödev|test|deneme|monitör)")
_ABBR = [(r"\bProf\.", "Profesör"), (r"\bDoç\.", "Doçent"), (r"\bDr\.", "Doktor"), (r"\bÖğr\. ?Gör\.", "Öğretim Görevlisi"),
         (r"\bArş\. ?Gör\.", "Araştırma Görevlisi"), (r"\bÖğr\. ?Üyesi", "Öğretim Üyesi"), (r"\bvb\.", "ve benzeri"),
         (r"\bvs\.", "vesaire"), (r"\börn\.", "örneğin"), (r"\bbkz\.", "bakınız"), (r"\bNo: ?(?=\d)", "numara ")]
_TLD = r"(?:com|net|org|edu|gov|io|dev|app|ai|tv|me|co|tr|info)"
_SITE = re.compile(rf"(?:https?://)?(?:www\.)?((?:[\w-]+\.)+{_TLD})\b(?::\d+)?(?:[/?#][^\s,;)\]]*)?", re.I)
_URL = re.compile(r"https?://(?:www\.)?([^\s/?#,;)\]]+)[^\s,;)\]]*", re.I)
_MAIL = re.compile(r"\b[\w.+-]+@(?:[\w-]+\.)+\w+")
_SPAN = re.compile(r"(?<![\d:])(\d{1,2}:\d{2}) ?[-–—] ?(\d{1,2}:\d{2})(?![\d:])(?: ?aras[ıi])?")
_NOT_CLOCK = re.compile(r" ?(?:ekran|oran|en.?boy|çözünürlük|format)", re.I)


def _clock(m: re.Match) -> str:
    h, mi = int(m.group(1)), int(m.group(2))
    if h > 24 or mi > 59 or (h == 24 and mi) or _NOT_CLOCK.match(m.string[m.end():]):
        return m.group(0)
    if h in (0, 24):
        return "gece on iki" + (f" {number_words(mi)}" if mi else "")
    return _time_words(m)


def _date(d: str, mo: str, y: str, raw: str) -> str:
    return f"{int(d)} {_MONTHS[int(mo) - 1]} {y}" if 1 <= int(d) <= 31 and 1 <= int(mo) <= 12 else raw


def _ordinal(n: int) -> str:
    words = number_words(n).split()
    return " ".join(words[:-1] + [_ORDINAL.get(words[-1], words[-1])])


def _dots(host: str) -> str:
    return host.rstrip(".").replace("_", " ").replace(".", " nokta ")


def _symbols(t: str) -> str:
    """İşaret ve kısaltmaları söze çevirir. Sıra önemli: adresler → tarih/saat → para/yüzde → işlemler."""
    t = _MAIL.sub(lambda m: _dots(m.group(0).replace("@", " et ")), t)
    t = _URL.sub(lambda m: _dots(re.sub(r":\d+$", "", m.group(1))), t)
    t = _SITE.sub(lambda m: _dots(m.group(1)), t)
    for pat, word in _ABBR:
        t = re.sub(pat, word, t)
    t = re.sub(r"\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b", lambda m: _date(*m.groups(), m.group(0)), t)
    t = re.sub(r"\b(\d{4})-(\d{2})-(\d{2})\b", lambda m: _date(m.group(3), m.group(2), m.group(1), m.group(0)), t)
    # Saatler ("12:05:30" süredir, dokunulmaz)
    t = _SPAN.sub(r"\1 ile \2 arası", t)
    t = re.sub(r"(?<=saat )(\d{1,2})\.(\d{2})\b", r"\1:\2", t, flags=re.I)
    t = re.sub(r"(?<=saat: )(\d{1,2})\.(\d{2})\b", r"\1:\2", t, flags=re.I)
    t = re.sub(r"\b([01]?\d|2[0-3])\.(00|15|30|45)(?= ?['’]?[dt][ea]\b)", r"\1:\2", t)
    t = re.sub(r"(?<![\d:])(\d{1,2}):(\d{2})(?![\d:])(['’](?=[a-zçğıöşü]))?",
               _clock, t)
    # Sayı yazımı: "1.234,56" → "1234 virgül 56", "3.5 GB" → "3 virgül 5"
    t = re.sub(r"(?<![\d.,])\d{1,3}(?:\.\d{3})+(?![\d.]\d)", lambda m: m.group(0).replace(".", ""), t)
    t = re.sub(rf"(?<![\d.])(\d+)\.(\d{{1,2}})(?= ?(?:{_UNIT_ALT})(?!\w)|%)", r"\1,\2", t)
    # Para ve yüzde
    num = r"\d+(?:,\d+)?"
    t = re.sub(rf"([₺$€£]) ?({num})", lambda m: f"{m.group(2)} {_UNITS[m.group(1)]}", t)
    t = re.sub(rf"% ?({num})", r"yüzde \1", t)
    t = re.sub(rf"({num}) ?%(?!\w)", r"yüzde \1", t)
    # Aralık ve eksi: "5-10 dakika" → "5 ila 10 dakika", "-5 derece" → "eksi 5 derece"
    t = re.sub(rf"(?<![\w-])({num}) ?[-–] ?({num})(?= ?(?:{_COUNTED}|{_UNIT_ALT})(?!\w))", r"\1 ila \2", t)
    t = re.sub(rf"(?<![\w-])({num})[-–]({num})(?= arası)", r"\1 ila \2", t)
    t = re.sub(r"(?:(?<=\s)|(?<=^)|(?<=\())[-−](?=\d)", "eksi ", t)
    t = re.sub(r"[~≈] ?(?=\d)", "yaklaşık ", t)
    t = re.sub(rf"(?<=\d) ?({_UNIT_ALT})(?![\w/])", lambda m: " " + _UNITS[m.group(1)], t)
    t = re.sub(r"(?<=\d),(?=\d)", " virgül ", t)
    t = re.sub(r"(?<![\w.])(\d{1,2})\. (?=" + _ORDINAL_NOUN + ")",
               lambda m: (_ordinal(int(m.group(1))) if 0 < int(m.group(1)) < 60 else m.group(1) + ".") + " ", t)
    # İşlem ve karşılaştırma
    t = re.sub(r"\b7/24\b", "7 24", t)
    t = re.sub(r"(?<![\d/])(\d+)/(\d+)(?![\d/])", r"\1 bölü \2", t)
    t = re.sub(r"(?<=\d) ?[*×] ?(?=\d)|(?<=\d) x (?=\d)", " çarpı ", t)
    for sym, word in ((">=", "büyük eşittir"), ("≥", "büyük eşittir"), ("<=", "küçük eşittir"), ("≤", "küçük eşittir"),
                      ("!=", "eşit değildir"), ("±", "artı eksi")):
        t = t.replace(sym, f" {word} ")
    t = re.sub(r"->|=>|[→➜⇒]", ", ", t)
    t = re.sub(r"(?<=[\w)]) ?=+ ?(?=[\w(-])", " eşittir ", t)
    t = re.sub(r"(?<=\w) > (?=\w)", " büyüktür ", t)
    t = re.sub(r"(?<=\w) < (?=\w)", " küçüktür ", t)
    t = re.sub(r"\b([CFJ])#", r"\1 şarp", t)
    t = re.sub(r"\bC\+\+", "C artı artı", t)
    t = re.sub(r"#(?=\d)", "numara ", t)
    t = re.sub(r"(?<!\w)[#@](?=\w)", "", t)
    t = re.sub(r" ?& ?", " ve ", t)
    t = re.sub(r"(?<=\w)_+(?=\w)", " ", t)
    return re.sub(r"[*_#`|~<>^\\{}]+", " ", _EMOJI.sub(" ", t))


# ── Okunuş ── ElevenLabs Türkçe okurken bazı yabancı sözleri bozuyor. Buradakiler seslendirilip dinlenerek seçildi (25 Ara):
# "Learn" → "lurn", "Esc" → "esk", "IEU" → "ieau". GitHub, WhatsApp, Discord, Chrome, YouTube, PDF, USB zaten doğru: ekleme.
_OKUNUS = {
    "ieulearn": "İ E Ü lörn", "ieülearn": "İ E Ü lörn", "learn": "lörn", "ieu": "İ E Ü", "ieü": "İ E Ü", "esc": "eskeyp", "escape": "eskeyp",
    "ing": "İngilizce", "speaking": "spikin", "listening": "lisınin", "reading": "ridin", "writing": "raytin", "vocabulary": "vokebıleri",
    "unit": "yunit", "worksheet": "vörkşit", "deadline": "dedlayn", "ctrl": "kontrol", "alt+f4": "alt ef dört", "tab": "teb",
}
_HARF = dict(zip("ABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZQWX", "a be ce çe de e fe ge yumuşakge he ı i je ke le me ne o ö pe re se şe te u ü ve ye ze kü dablyu iks".split()))
KV_OKUNUS = "okunus"  # Deniz'in öğrettikleri: "learn kelimesini lörn diye oku"


def ogretilen() -> dict[str, str]:
    try:
        d = json.loads(kv_get(KV_OKUNUS) or "{}")
        return d if isinstance(d, dict) else {}
    except ValueError:
        return {}


def okunus(text: str) -> str:
    d = {**_OKUNUS, **ogretilen()}
    alt = "|".join(re.escape(k) for k in sorted(d, key=len, reverse=True))

    def bir(m: re.Match) -> str:
        w = m.group(0)
        # "tab"/"ing"/"alt" gibi kısa sözler Türkçe cümlede başka anlama gelmesin: ING yalnız büyük harfle
        return w if w.lower() == "ing" and w != "ING" else d[w.lower().replace("i̇", "i")]
    text = re.sub(rf"(?<!\w)(?:{alt})(?!\w)", bir, text, flags=re.I)
    # Ünlüsüz kısaltma (MBP, BTK): harf harf, yoksa yutuluyor
    return re.sub(r"(?<!\w)(?!(?:PDF|USB|RTX|GTX|TV|SMS|GB|MB|TL)\b)[BCÇDFGHJKLMNPRSŞTVYZQWX]{2,5}(?!\w)", lambda m: " ".join(_HARF[c] for c in m.group(0)), text)


def for_speech(text: str) -> str:
    text = okunus(course_nicknames(text))
    text = re.sub(r"(?<!\w)([\w+#]+(?: [\w+#]+)?) \(\1\)", r"\1", text)  # "Java (MBP 205)" → "Java (Java)" → "Java"
    text = _symbols(text)
    text = re.sub(r"\s+([.,;:!?…])", r"\1", re.sub(r"\s+", " ", text)).strip()
    text = re.sub(r"[,;:]\.(?=\s|$)", ".", text)
    return text if re.search(r"\w", text) else ""
