""""Neden?" serisi için konu adayları (video hattı V3'ün ilk parçası, 14 Kas).

SecimliTiktok brief §2: konu ARAMA KALIBINA göre seçilir. YouTube ve Google'ın otomatik tamamlamasından
(`suggestqueries`, ücretsiz, anahtarsız) insanların gerçekten yazdığı "neden …" soruları toplanır;
şarkı/kişisel/sağlık kalıpları ve yapılmış bölümler elenir, kalanlar puanlanır.
Sonuç `Masaüstü\\Jarvis\\konular-<tarih>.md`; Deniz numara söyleyerek seçer (onay akışı V3'ün devamı).
Claude çağrılmaz (kota); sıralama: kaç farklı aramada çıktığı + YouTube'da çıkıp çıkmadığı.

    uv run python -m jarvis.modules.topics
"""

from __future__ import annotations

import json
import logging
import re
import time
import urllib.parse
import urllib.request
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path

log = logging.getLogger("jarvis.topics")
SECIMLI = Path(r"C:\GitHub\SecimliTiktok")
SUGGEST = "https://suggestqueries.google.com/complete/search"

# Günlük, görselle anlatılabilir konu alanları (yemek/diyet ekseni Deniz'in güncel isteği)
SUBJECTS = [
    "yemek", "tatlı", "çikolata", "kahve", "çay", "su", "ekmek", "soğan", "acı biber", "süt", "dondurma",
    "karnımız", "midemiz", "uyku", "rüya", "esneme", "hapşırma", "hıçkırık", "gözlerimiz", "kulaklarımız",
    "tüylerimiz", "parmaklarımız", "kalbimiz", "beynimiz", "kediler", "köpekler", "kuşlar", "balıklar",
    "arılar", "sinekler", "gökyüzü", "deniz", "ay", "güneş", "yıldızlar", "bulutlar", "gökkuşağı", "şimşek",
    "kar", "buz", "ateş", "uçaklar", "telefon", "insanlar", "bebekler",
]
PATTERNS = ["{s} neden", "neden {s}"]

# Şarkı/kişisel/duygusal kalıplar (öneriler çoğunlukla şarkı sözü)
_PERSONAL = re.compile(r"\b(ben|beni|bana|benim|sen|seni|sana|senin|gülüm|sevgilim|aşkım|yanımda|bıraktın|"
                       r"gittin|sevmiyor|sevmiyorum|şarkı|türkü|lyrics|karaoke|cover|remix|klip|dizi|film|bölüm|"
                       r"izle|full|indir|nasıl yapılır|tarifi|duası|rüyada|rüyası|tabiri|burcu|fal|mp3)\b")
# Sağlık iddiası/tedavi dili: brief'teki "kötü konu"
_HEALTH = re.compile(r"\b(ilaç|tedavi|hastalık|kanser|tümör|zayıfla\w*|kilo ver\w*|diyet\w*|hamile\w*|gebelik|"
                     r"bulantı|ağrı\w*|kanama|ateşi|virüs|enfeksiyon|şeker hastalığı|tansiyon|doktor|belirti\w*|"
                     r"zararlı|zararları|faydalı|faydaları|yararlı|yararları|yanar|yanması|kusar|ölür|ölüyor)\b")
_QWORD = re.compile(r"\b(neden|niye|niçin)\b")


def _suggest(q: str, youtube: bool) -> list[str]:
    params = {"client": "firefox", "hl": "tr", "gl": "TR", "q": q}
    if youtube:
        params["ds"] = "yt"
    req = urllib.request.Request(SUGGEST + "?" + urllib.parse.urlencode(params), headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read().decode("utf-8", "replace"))[1]
    except (OSError, ValueError, IndexError) as e:
        log.warning("Öneri alınamadı (%s): %s", q, e)
        return []


def done_titles() -> list[str]:
    """SecimliTiktok'ta yapılmış "Neden?" bölümlerinin başlıkları."""
    out = []
    for p in sorted((SECIMLI / "episodes").glob("neden-*.json")):
        try:
            out.append(json.loads(p.read_text(encoding="utf-8"))["title"])
        except (OSError, ValueError, KeyError):
            pass
    return out


def _norm(t: str) -> str:
    from jarvis.router.intents import normalize

    return normalize(t)


def _ok(s: str) -> bool:
    words = s.split()
    return (_QWORD.search(s) is not None and 3 <= len(words) <= 9
            and not _PERSONAL.search(s) and not _HEALTH.search(s))


def _similar(a: str, b: str) -> bool:
    return SequenceMatcher(None, a, b).ratio() > 0.72


_STOP = {"neden", "niye", "niçin", "olur", "oluyor", "var", "yok", "daha", "çok", "kadar", "farklı", "kendi"}


def _stems(t: str) -> set[str]:
    """Kaba Türkçe kök: 4 harfli ön ek ("esneriz"/"esnemek" → "esne")."""
    return {w[:4] for w in t.split() if len(w) >= 4 and w not in _STOP}


def _already_done(q: str, done: list[str]) -> bool:
    qs = _stems(q)
    for d in done:
        ds = _stems(d)
        if _similar(q, d) or (ds and len(qs & ds) >= min(2, len(ds))):
            return True
    return False


def collect(pause: float = 0.15) -> list[dict]:
    """Adaylar: [{"q", "score", "youtube", "seeds"}], puana göre sıralı."""
    found: dict[str, dict] = {}
    for subject in SUBJECTS:
        for pat in PATTERNS:
            seed = pat.format(s=subject)
            for yt in (True, False):
                for rank, raw in enumerate(_suggest(seed, yt)):
                    s = _norm(raw)
                    if not _ok(s):
                        continue
                    e = found.setdefault(s, {"q": s, "seeds": set(), "youtube": False, "score": 0.0, "rank": 0.0})
                    e["seeds"].add(seed)
                    e["youtube"] |= yt
                    e["rank"] = max(e["rank"], (10 - min(rank, 10)) / 10)  # listede üstte = daha çok aranıyor
                time.sleep(pause)  # servisi yormamak için
    done = [_norm(t) for t in done_titles()]
    items = []
    for e in found.values():
        if _already_done(e["q"], done):
            continue
        e["score"] = round(len(e["seeds"]) + (1.5 if e["youtube"] else 0) + e.pop("rank"), 1)
        items.append(e)
    items.sort(key=lambda e: (-e["score"], len(e["q"])))
    # Birbirine çok benzeyenlerden yalnız en yüksek puanlıyı tut
    unique: list[dict] = []
    for e in items:
        if not any(_similar(e["q"], u["q"]) for u in unique):
            unique.append(e)
    for e in unique:
        e["seeds"] = sorted(e["seeds"])
    return unique


def as_question(q: str) -> str:
    q = q.strip()
    return q[:1].upper() + q[1:] + ("" if q.endswith("?") else "?")


def desktop() -> Path:
    import os
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            return Path(os.path.expandvars(winreg.QueryValueEx(k, "Desktop")[0]))
    except OSError:
        return Path.home() / "Desktop"


def write_file(items: list[dict], top: int = 20, today: date | None = None) -> Path:
    today = today or date.today()
    folder = desktop() / "Jarvis"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"konular-{today.isoformat()}.md"
    lines = [f"# Neden? için konu adayları ({today.day}.{today.month}.{today.year})", "",
             "İnsanların YouTube/Google'da gerçekten yazdığı sorular (otomatik tamamlama). Puan: kaç farklı aramada",
             "çıktığı + YouTube'da da çıkıyorsa 1,5 + öneri listesinde ne kadar üstte olduğu (en çok 1). Sağlık/tedavi, şarkı ve yapılmış konular elendi.",
             "Beğendiğinin numarasını Jarvis'e söyle (onay akışı yakında) ya da video sohbetine ver.", "",
             "Yapılmışlar: " + ", ".join(done_titles()), ""]
    for i, e in enumerate(items[:top], 1):
        yt = " · YouTube" if e["youtube"] else ""
        lines.append(f"{i}. **{as_question(e['q'])}** (puan {e['score']:g}{yt})")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def todays(today: date | None = None) -> list[str]:
    """Bugünün listesi (yoksa toplar, dosyaya yazar). Soru metinleri, sıralı."""
    today = today or date.today()
    path = desktop() / "Jarvis" / f"konular-{today.isoformat()}.md"
    if not path.is_file():
        write_file(collect(), today=today)
    return re.findall(r"^\d+\. \*\*(.+?)\*\*", path.read_text(encoding="utf-8"), re.M)


def main() -> int:
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.INFO)
    items = collect()
    path = write_file(items)
    print(f"{len(items)} aday → {path}")
    for i, e in enumerate(items[:20], 1):
        print(f"{i:2}. {as_question(e['q'])}  ({e['score']:g}{', YT' if e['youtube'] else ''})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
