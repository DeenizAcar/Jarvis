"""Niyet yönlendirici (brief §2.4, §3.1-3).

Basit, kalıplı komutları anahtar kelime / regex ile yakalar ve Claude'u çağırmadan
cevaplar. Eşleşmeyen her şey claude -p'ye gider.

Kalıplar dar tutulur: "YouTube için başlık öner" gibi düşünme isteyen cümleler
yanlışlıkla burada yakalanmamalı.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable

AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos",
         "Eylül", "Ekim", "Kasım", "Aralık"]
GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]


@dataclass
class RouterReply:
    intent: str
    speak: str
    display: str
    action: str | None = None  # "reset_session"


def tr_lower(text: str) -> str:
    """Türkçe'ye uygun küçük harf: I→ı, İ→i."""
    return text.replace("I", "ı").replace("İ", "i").lower()


def normalize(text: str) -> str:
    t = tr_lower(text)
    t = re.sub(r"[’'`]", "", t)           # pc'yi → pcyi
    t = re.sub(r"[^\w\s]", " ", t)         # noktalama → boşluk
    return re.sub(r"\s+", " ", t).strip()


def _say(intent: str, text: str, display: str | None = None, action: str | None = None):
    return RouterReply(intent, text, display or text, action)


def _time(_: str) -> RouterReply:
    n = datetime.now()
    return _say("saat", f"Saat {n:%H:%M}.")


def _date(_: str) -> RouterReply:
    n = datetime.now()
    return _say("tarih", f"Bugün {n.day} {AYLAR[n.month - 1]} {n.year}, {GUNLER[n.weekday()]}.")


def _reset(_: str) -> RouterReply:
    return _say("yeni_konu", "Tamam, yeni bir konuya geçtik.", action="reset_session")


def _ping(_: str) -> RouterReply:
    return _say("ping", "Buradayım, bilgisayar açık.")


def _help(_: str) -> RouterReply:
    display = (
        "Şu an yapabildiklerim:\n"
        "- Serbest sohbet ve soru-cevap (Claude)\n"
        "- \"saat kaç\", \"bugün ayın kaçı\"\n"
        "- \"yeni konu\": sohbeti sıfırlar\n\n"
        "Yakında: ödevler ve notlar (Aşama 2), sesli komut (3), takvim (4), "
        "Spotify ve PC güç kontrolü (5), YouTube (6), TikTok (7)."
    )
    return _say("yardim", "Şimdilik sohbet edebiliyorum, saati ve tarihi söyleyebiliyorum. "
                          "Okul, takvim, Spotify ve PC kontrolü sırayla geliyor.", display)


# Sayının okunuşuna göre bulunma eki: 2'de, 3'te, 4'te, 5'te, 6'da, 7'de, 8'de
_EK = {2: "de", 3: "te", 4: "te", 5: "te", 6: "da", 7: "de", 8: "de"}


def _soon(feature: str, phase: int) -> Callable[[str], RouterReply]:
    def handler(_: str) -> RouterReply:
        return _say(f"yakinda_{phase}",
                    f"{feature} henüz hazır değil, Aşama {phase}'{_EK.get(phase, 'de')} geliyor.")
    return handler


# ── Okul (Aşama 2) ───────────────────────────────────────────────────────────
def _odev(_: str) -> RouterReply:
    from jarvis.modules import school

    snap = school.learn_snapshot()
    if not snap:
        return _say("odev", "IEULearn'e şu an ulaşamadım, birazdan tekrar dene.")
    items = school.pending_work(snap)
    if not items:
        return _say("odev", "Teslim bekleyen ödevin ya da açık testin yok.")
    lines = [f"- {it['title']} ({it['course']}, {it['kind']}) · {school.fmt_due(it['due'])} · "
             f"{school.fmt_left(it['due'])}" for it in items]
    first = items[0]
    speak = (f"{len(items)} bekleyen işin var. En yakını {first['title']}, "
             f"{school.fmt_left(first['due'])}.")
    return _say("odev", speak, "**Bekleyen ödev ve testler**\n" + "\n".join(lines)
                + f"\n\n_IEULearn: {school.fmt_due(snap['fetched_at'])}_")


def _notlar(_: str) -> RouterReply:
    from jarvis.modules import school

    lines, speak_parts = [], []
    obs = school._load("obs_snapshot")
    if obs:
        entered = [(g, k, v) for g in obs["grades"] for k, v in g["components"].items() if v not in ("--", "")]
        if entered:
            lines.append("**OBS**")
            lines += [f"- {g['code']} {k}: {v}" for g, k, v in entered]
            speak_parts.append(f"OBS'de {len(entered)} not girilmiş")
        else:
            lines.append("**OBS:** henüz not girilmemiş.")
            speak_parts.append("OBS'de henüz not yok")
        if school.obs_session_state() != "ok":
            lines.append("_OBS oturumu kapalı; güncel değil olabilir (Panel → güvenlik kodu)._")
    else:
        lines.append("**OBS:** hiç kontrol edilmedi. Panel'den güvenlik kodunu gir.")
    snap = school.learn_snapshot()
    if snap:
        week_ago = (datetime.now() - timedelta(days=7)).isoformat()
        recent = [g for g in snap["grades"] if g.get("score") and (g.get("date") or "") >= week_ago]
        lines.append("**IEULearn (son 7 gün)**")
        lines += [f"- {g['title']} ({g['course']}): {g['score']}/{g['max']}" for g in recent] or ["- yok"]
        speak_parts.append(f"IEULearn'de son bir haftada {len(recent)} not var")
    return _say("notlar", (", ".join(speak_parts) or "Not bilgisi yok") + ".", "\n".join(lines))


def _devamsizlik(_: str) -> RouterReply:
    from jarvis.modules import school

    obs = school.obs_view()
    if not obs:
        return _say("devamsizlik", "Devamsızlık bilgisi yok. Önce Panel'den OBS güvenlik kodunu gir.")
    rows, worst = [], (0.0, None)
    for a in obs["attendance"]:
        if not a.get("required", True):
            rows.append(f"- {a['code']} {a['name']}: devam zorunluluğu yok")
            continue
        parts = []
        for kind, label in (("theory", "T"), ("practice", "U")):
            lim = a[f"{kind}_limit"]
            if lim:
                parts.append(f"{label} {a[f'{kind}_absent']}/{lim}")
                ratio = a[f"{kind}_absent"] / lim
                if ratio > worst[0]:
                    worst = (ratio, a)
        rows.append(f"- {a['code']} {a['name']}: " + (", ".join(parts) if a["entered"] else "yoklama girilmemiş"))
    if worst[1]:
        a = worst[1]
        kind = "theory" if a["theory_limit"] and a["theory_absent"] / a["theory_limit"] >= worst[0] else "practice"
        absent, limit = a[f"{kind}_absent"], a[f"{kind}_limit"]
        speak = (f"Dikkat, {a['code']} dersinde devamsızlık sınırı aşılmış görünüyor: {absent} saat, sınır {limit}."
                 if absent > limit else
                 f"En çok devamsızlık {a['code']} dersinde: {absent} saat, sınır {limit} saat.")
        over = [f"{x['code']}" for x in obs["attendance"] if x.get("required", True) and any(
            x[f"{k}_limit"] and x[f"{k}_absent"] >= 0.8 * x[f"{k}_limit"] for k in ("theory", "practice"))]
        if len(over) > 1:
            speak += f" Sınıra yakın ya da üstündeki dersler: {', '.join(over)}."
    else:
        speak = "Hiç devamsızlığın yok."
    return _say("devamsizlik", speak, "**Devamsızlık (saat / sınır)**\n" + "\n".join(rows)
                + f"\n\n_OBS: {school.fmt_due(obs['fetched_at'])}_")


# (isim, kalıp, işleyici). Sıra önemli: ilk eşleşen kazanır. Kalıplar normalize edilmiş
# metne uygulanır (küçük harf, kesme işareti ve noktalama yok).
INTENTS: list[tuple[str, re.Pattern, Callable[[str], RouterReply]]] = [
    ("yeni_konu", re.compile(r"^(yeni (konu|sohbet)|konuyu değiştir(elim)?|baştan başla(yalım)?)$"), _reset),
    ("saat", re.compile(r"^(saat kaç|saat ne|saati söyle)( oldu)?$"), _time),
    ("tarih", re.compile(r"^(bugün )?(ayın kaçı|günlerden ne|tarih ne|bugünün tarihi|hangi gündeyiz)$"), _date),
    ("ping", re.compile(r"^(orada mısın|burada mısın|uyanık mısın|ping|test)$"), _ping),
    ("yardim", re.compile(r"^(yardım|neler yapabilirsin|ne yapabilirsin|komutlar)$"), _help),
    # Henüz yapılmamış modüller: Claude'a gitmesin, nazikçe söyle.
    ("odev", re.compile(r"\b(ödevim var mı|ödevlerim|ödev var mı|teslim tarihleri|testlerim|"
                        r"bekleyen (ödev|iş)ler(im)?|yaklaşan teslimler)\b"), _odev),
    ("devamsizlik", re.compile(r"\b(devamsızlığım|devamsızlık durumum|devamsızlık(ım)? ne durumda)\b"),
     _devamsizlik),
    ("not", re.compile(r"\b(notlarım|notum geldi mi|yeni not var mı|notlar(ım)? ne durumda)\b"), _notlar),
    ("takvim", re.compile(r"^(bugün|yarın|bu hafta) ne var$|\btakvimim\b"), _soon("Takvim", 4)),
    ("spotify", re.compile(r"\b(spotify|listemi çal|şarkıyı (geç|değiştir)|sonraki şarkı|müziği (durdur|aç|kapat)|ne çalıyor)\b"),
     _soon("Spotify kontrolü", 5)),
    ("pc_guc", re.compile(r"\b(pcyi|bilgisayarı) (kapat|uyut|kilitle|aç|yeniden başlat)\b"),
     _soon("PC güç kontrolü", 5)),
]


def route(text: str) -> RouterReply | None:
    t = normalize(text)
    # Hitap kelimesi komutun parçası değil: "jarvis saat kaç", "orada mısın jarvis"
    t = re.sub(r"^(hey )?jarvis\s*|\s*jarvis$", "", t).strip()
    if not t:
        return _say("bos", "Bir şey yazmadın.")
    for _name, pattern, handler in INTENTS:
        if pattern.search(t):
            return handler(t)
    return None
