""""Neden?" serisi için konu adayları (video hattı V3'ün ilk parçası, 14 Kas).

SecimliTiktok brief §2: konu ARAMA KALIBINA göre seçilir. YouTube ve Google'ın otomatik tamamlamasından
(`suggestqueries`, ücretsiz, anahtarsız) insanların gerçekten yazdığı "neden …" soruları toplanır;
şarkı/kişisel/sağlık kalıpları ve yapılmış bölümler elenir, kalanlar puanlanır.
Sonuç `Masaüstü\\Jarvis\\konular-<tarih>.md`; Deniz numara söyleyerek seçer (onay akışı V3'ün devamı).
Claude çağrılmaz (kota); sıralama: kaç farklı aramada çıktığı + YouTube'da çıkıp çıkmadığı.

    uv run --no-sync python -m jarvis.modules.topics
"""

from __future__ import annotations

import json
import logging
import re
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from difflib import SequenceMatcher
from pathlib import Path

from jarvis.storage.db import kv_get, kv_set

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
    # 14 Kas: Deniz'in beğendiği tarz (süt kesilir, hapşırma, köpek ulur, deniz tuzlu) → gündelik olay + bilimsel sebep
    "kediler", "tavuklar", "inekler", "karıncalar", "yumurta", "ekmek", "mısır", "tırnaklarımız", "saçlarımız",
    "dilimiz", "parmaklarımız", "göl", "nehirler", "kum", "mıknatıs", "ayna",
]
SUBJECTS = list(dict.fromkeys(SUBJECTS))
PATTERNS = ["{s} neden", "neden {s}"]

# Şarkı/kişisel/duygusal kalıplar (öneriler çoğunlukla şarkı sözü)
_PERSONAL = re.compile(r"\b(ben|beni|bana|benim|sen|seni|sana|senin|gülüm|sevgilim|aşkım|yanımda|bıraktın|"
                       r"gittin|sevmiyor|sevmiyorum|şarkı|türkü|lyrics|karaoke|cover|remix|klip|dizi|film|bölüm|"
                       r"izle|full|indir|nasıl yapılır|tarifi|duası|rüyada|rüyası|tabiri|burcu|fal|mp3)\b")
# Sağlık iddiası/tedavi dili: brief'teki "kötü konu"
_HEALTH = re.compile(r"\b(ilaç|tedavi|hastalık|kanser|tümör|zayıfla\w*|kilo ver\w*|diyet\w*|hamile\w*|gebelik|"
                     r"bulantı|ağrı\w*|kanama|ateşi|virüs|enfeksiyon|şeker hastalığı|tansiyon|doktor|belirti\w*|"
                     r"zararlı|zararları|faydalı|faydaları|yararlı|yararları|yanar|yanması|kusar|ölür|ölüyor)\b")
# Amaç/öğüt soruları ve rahatsızlık soruları (14 Kas, Deniz beğenmedi: "Kahve neden yapılır?", "Uyku neden
# önemlidir?", "Neden yemek yemeliyiz?", "Midemiz neden bulanır?", "Uyku neden gelmez?", "Kuşlar neden kaşınır?")
_BAD = re.compile(r"\b(önemli\w*|yapılır|yapılıyor|gerekli\w*|gerekir|kullanılır|\w+(meli|malı)\w*|"
                  r"bulan\w*|gelmez|kaçar|kaşın\w*|uyuyamı\w*)\b")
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
            and not _PERSONAL.search(s) and not _HEALTH.search(s) and not _BAD.search(s))


def _similar(a: str, b: str) -> bool:
    return SequenceMatcher(None, a, b).ratio() > 0.72


_STOP = {"neden", "niye", "niçin", "olur", "oluyor", "var", "yok", "daha", "çok", "kadar", "farklı", "kendi"}


def _stems(t: str) -> set[str]:
    """Kaba Türkçe kök: 4 harfli ön ek ("esneriz"/"esnemek" → "esne")."""
    return {w[:4] for w in t.split() if len(w) >= 4 and w not in _STOP}


# Konu alanı kökleri: ilk kelimenin ilk 4 harfi ("köpekler" → "köpe", "süt" → "süt"); 2 harfliler ("su", "ay") çok genel
_SUBJECT_STEMS = {s.split()[0][:4] for s in SUBJECTS if len(s.split()[0]) >= 3}


def _subjects(t: str) -> set[str]:
    """Sorudaki konu alanı kökleri ("soğan", "tatlı" …)."""
    return {st for st in _SUBJECT_STEMS for w in t.split() if w.startswith(st)}


def _already_done(q: str, done: list[str], same_subject: list[str] = ()) -> bool:
    """Yapılmış/onaylı/reddedilmiş bir soruya benziyor mu. `same_subject`: konu alanı bile tekrar edilmeyecekler
    (yapılmış bölümler: "Soğan neden göz yakar?" ≈ "Soğan doğrarken neden ağlarız?")."""
    qs = _stems(q)
    for d in done:
        ds = _stems(d)
        if _similar(q, d) or (ds and len(qs & ds) >= min(2, len(ds))):
            return True
    return any(_subjects(q) & _subjects(d) for d in same_subject)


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
                    e["rank"] += (10 - min(rank, 10)) / 10  # her listede üstte olması toplanır (tavan yok)
                time.sleep(pause)  # servisi yormamak için
    made = [_norm(t) for t in done_titles()]
    done = made + [_norm(a["q"]) for a in approved()] + [_norm(r) for r in rejected()]
    liked_subj = set().union(*(_subjects(_norm(x)) for x in liked())) if liked() else set()
    items = []
    for e in found.values():
        if _already_done(e["q"], done, made):
            continue
        # Puan: kaç tohumda + YouTube'da çıktı mı + sıralardaki yeri (toplam) + Deniz'in beğendiği konu alanı
        bonus = 2.0 if _subjects(e["q"]) & liked_subj else 0.0
        e["score"] = round(len(e["seeds"]) + (1.5 if e["youtube"] else 0) + e.pop("rank") + bonus, 1)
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
             "Beğendiğinin numarasını Jarvis'e söyle (\"üçüncüyü yap\", \"2 ve 5'i seç\"); onaylananlar üretim sırasına girer.", "",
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


# ── Onay (V3): Deniz numara söyleyerek seçer, seçilenler üretim sırasına (V4) girer ─────────────
SHOWN_KEY = "topics_shown"  # en son okunan liste: numaralar buna göre (ertesi gün dosya değişse de)
APPROVED_KEY = "topics_approved"  # [{"q", "approved", "status": "bekliyor" | "uretimde" | "bitti"}]
SHOWN_VALID_HOURS = 24


def mark_shown(questions: list[str], now: datetime | None = None) -> None:
    now = now or datetime.now()
    kv_set(SHOWN_KEY, json.dumps({"at": now.isoformat(timespec="seconds"), "list": questions}, ensure_ascii=False))


def shown(now: datetime | None = None) -> list[str]:
    """Son 24 saatte Deniz'e okunan/gösterilen liste; yoksa boş (o zaman "üçüncüyü yap" Claude'a gider)."""
    raw = kv_get(SHOWN_KEY)
    if not raw:
        return []
    data = json.loads(raw)
    now = now or datetime.now()
    if now - datetime.fromisoformat(data["at"]) > timedelta(hours=SHOWN_VALID_HOURS):
        return []
    return data["list"]


def approved(status: str | None = None) -> list[dict]:
    items = json.loads(kv_get(APPROVED_KEY) or "[]")
    return [a for a in items if status is None or a["status"] == status]


def approve(numbers: list[int], now: datetime | None = None) -> tuple[list[str], list[int]]:
    """Numaralı konuları onaylar. Döner: (yeni onaylananlar, listede olmayan numaralar). Zaten onaylı olan tekrar eklenmez."""
    now = now or datetime.now()
    qs = shown(now)
    items = approved()
    have = {a["q"] for a in items}
    added, bad = [], []
    for n in numbers:
        if not 1 <= n <= len(qs):
            bad.append(n)
            continue
        q = qs[n - 1]
        if q not in have:
            items.append({"q": q, "approved": now.isoformat(timespec="seconds"), "status": "bekliyor"})
            have.add(q)
            added.append(q)
    kv_set(APPROVED_KEY, json.dumps(items, ensure_ascii=False))
    if added:
        try:
            _note_in_file(added, now)
        except OSError as e:
            log.warning("Konu dosyasına onay notu yazılamadı: %s", e)
    return added, bad


REJECTED_KEY = "topics_rejected"  # Deniz'in beğenmediği konular: bir daha önerilmez
LIKED_KEY = "topics_liked"  # beğendiği (ama henüz onaylamadığı) konular: aynı konu alanı öne çıkar


def liked() -> list[str]:
    return json.loads(kv_get(LIKED_KEY) or "[]")


def like(questions: list[str]) -> None:
    have = liked()
    kv_set(LIKED_KEY, json.dumps(have + [q for q in questions if q not in have], ensure_ascii=False))


def rejected() -> list[str]:
    return json.loads(kv_get(REJECTED_KEY) or "[]")


def reject(questions: list[str]) -> None:
    have = rejected()
    kv_set(REJECTED_KEY, json.dumps(have + [q for q in questions if q not in have], ensure_ascii=False))


def reject_pending() -> list[str]:
    """Sırada bekleyen onayları siler ve reddedilenlere ekler (ör. test onayları, beğenilmeyen liste)."""
    items = approved()
    pending = [a["q"] for a in items if a["status"] == "bekliyor"]
    kv_set(APPROVED_KEY, json.dumps([a for a in items if a["status"] != "bekliyor"], ensure_ascii=False))
    reject(pending)
    return pending


def unapprove_last() -> str | None:
    """Son onaylanan (henüz üretime girmemiş) konuyu geri alır."""
    items = approved()
    for i in range(len(items) - 1, -1, -1):
        if items[i]["status"] == "bekliyor":
            q = items.pop(i)["q"]
            kv_set(APPROVED_KEY, json.dumps(items, ensure_ascii=False))
            return q
    return None


def _note_in_file(added: list[str], now: datetime) -> None:
    path = desktop() / "Jarvis" / f"konular-{now.date().isoformat()}.md"
    if path.is_file():
        with path.open("a", encoding="utf-8") as f:
            f.write("".join(f"\n✅ Onaylandı ({now:%H:%M}): **{q}**" for q in added) + "\n")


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
