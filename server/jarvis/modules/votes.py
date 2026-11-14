"""Seçimli hikâyelerde A/B oy sayımı (video hattı V2; saf fonksiyonlar, ağ yok).

Kurallar SecimliTiktok `docs/JARVIS_BRIEF.md` §5 ve `docs/WORKFLOW.md`'den:
- A/B etiketli yorumlar sayılır: "A", "a", "Aaaa", "bence B", "🅰️" … Oy içermeyen yorum sayılmaz.
- Hem A hem B geçen yorum ("A mı B mi", "A ama B de olur") belirsizdir, sayılmaz.
- Birebir kopya yorum ve "AAAAAAA…" spam tek oy: **her hesap (platform + yazar) tek oy verir**; aynı kişi
  birden çok yorum yazdıysa en sonuncusu geçerli (fikrini değiştirmiş olabilir).
- Kanal sahibinin (Deniz) oyu **sadece beraberlikte hakemdir** (14 Kas, Deniz: berabere kalınca kendisi son bir
  yorum atar); başka zaman sayılmaz, hiçbir zaman alıntılanmaz. En az oy kuralı yok.
- Aile/tanıdık hesapları sayılır (13 Kas, Deniz'in kararı; hariç listesi yok).
- Uydurma yorum/oy asla yok: alıntılar yalnızca gelen yorumların kendi metnidir.
- Platformlar (YouTube + TikTok) toplanır.

Yorum biçimi (sözlük): {"platform", "author_id", "author", "text", "likes", "published", "is_owner"}.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_EMOJI = {"🅰️": " a ", "🅰": " a ", "🅱️": " b ", "🅱": " b "}
_LETTER = re.compile(r"^(a+|b+)$")


def _lower(text: str) -> str:
    return text.replace("I", "ı").replace("İ", "i").lower()


def _letters(text: str) -> set[str]:
    """Yorumda tek başına geçen seçenek harfleri ("a", "aaaa", "🅱️" …)."""
    t = text or ""
    for e, r in _EMOJI.items():
        t = t.replace(e, r)
    t = re.sub(r"[^\w\s]", " ", _lower(t))
    return {tok[0] for tok in t.split() if _LETTER.match(tok)}


def parse_vote(text: str) -> str | None:
    """Yorumdaki oy: "A", "B" ya da None (oy yok ya da ikisi birden geçiyor → belirsiz)."""
    found = _letters(text)
    return found.pop().upper() if len(found) == 1 else None


def _author_key(c: dict) -> tuple:
    who = c.get("author_id") or c.get("author")
    if who:
        return (c.get("platform", ""), who)
    # Yazarı bilinmeyen (ör. ekran görüntüsünden): birebir aynı metin tek oy
    return (c.get("platform", ""), "metin:" + re.sub(r"\s+", " ", _lower(c.get("text", ""))).strip())


@dataclass
class VoteResult:
    a: int = 0
    b: int = 0
    pct_a: int = 0
    pct_b: int = 0
    winner: str | None = None  # "A" | "B" | None (oy yok ya da eşit)
    owner_vote: str | None = None  # kanal sahibinin son oyu (sadece beraberlikte sayılır, gösterilmez)
    tiebreak: bool = False  # sonuç sahibin hakem oyuyla belirlendi
    comments: int = 0  # bakılan yorum sayısı
    duplicates: int = 0  # aynı hesabın fazladan oyları (sayılmadı)
    ambiguous: int = 0  # hem A hem B geçen yorumlar (sayılmadı)
    quotes: list[dict] = field(default_factory=list)  # gösterilebilecek gerçek yorumlar

    @property
    def total(self) -> int:
        return self.a + self.b

    def summary(self) -> str:
        if not self.total:
            return "Henüz oy yok."
        head = f"A %{self.pct_a} ({self.a}) · B %{self.pct_b} ({self.b})"
        if self.winner is None:
            return head + " · berabere"
        return head + f" · önde: {self.winner}"


def _percent(a: int, b: int) -> tuple[int, int]:
    """Toplamı 100 olan tam sayı yüzdeler."""
    total = a + b
    if not total:
        return 0, 0
    pa = round(100 * a / total)
    return pa, 100 - pa


def count_votes(comments: list[dict], max_quotes: int = 2) -> VoteResult:
    """Yorum listesinden A/B sonucu. Sıra önemsizdir; aynı hesabın son yorumu ("published") geçerlidir."""
    res = VoteResult(comments=len(comments))
    latest: dict[tuple, dict] = {}
    seen_vote: dict[tuple, int] = {}
    for c in sorted(comments, key=lambda c: c.get("published") or ""):
        text = c.get("text") or ""
        found = _letters(text)
        if len(found) != 1:
            res.ambiguous += len(found) == 2
            continue
        vote = found.pop().upper()
        key = _author_key(c)
        seen_vote[key] = seen_vote.get(key, 0) + 1
        latest[key] = {**c, "vote": vote}
    res.duplicates = sum(n - 1 for n in seen_vote.values())
    for c in latest.values():
        if c.get("is_owner"):
            res.owner_vote = c["vote"]
        elif c["vote"] == "A":
            res.a += 1
        else:
            res.b += 1
    if res.a == res.b and res.owner_vote:  # beraberlik → sahibin oyu hakem
        res.a += res.owner_vote == "A"
        res.b += res.owner_vote == "B"
        res.tiebreak = True
    res.pct_a, res.pct_b = _percent(res.a, res.b)
    if res.a != res.b:
        res.winner = "A" if res.a > res.b else "B"
    res.quotes = pick_quotes(list(latest.values()), max_quotes)
    return res


def pick_quotes(voted: list[dict], n: int = 2) -> list[dict]:
    """Videoda gösterilebilecek 1–2 gerçek yorum: sahibinki değil, sadece harften ibaret değil,
    90 karakteri aşmayan (altyazı sınırı); beğeniye sonra uzunluğa göre. Metin aynen döner."""
    def words(c):
        return [w for w in re.sub(r"[^\w\s]", " ", _lower(c.get("text", ""))).split() if not _LETTER.match(w)]

    pool = [c for c in voted if not c.get("is_owner") and len(words(c)) >= 2 and len(c.get("text", "")) <= 90]
    pool.sort(key=lambda c: (-(c.get("likes") or 0), -len(c.get("text", ""))))
    return [{"author": c.get("author"), "text": c.get("text"), "vote": c.get("vote"),
             "platform": c.get("platform"), "likes": c.get("likes") or 0} for c in pool[:n]]
