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
        "- \"ödevim var mı\", \"notlarım\", \"devamsızlığım\"\n"
        "- \"bugün ne var\", \"yarın ne var\", \"bu hafta ne var\", \"cuma ne var\"\n"
        "- \"sabah özeti\" / \"günün özeti\"\n"
        "- \"saat kaç\", \"bugün ayın kaçı\"\n"
        "- \"yeni konu\": sohbeti sıfırlar\n\n"
        "Yakında: Spotify ve PC güç kontrolü (Aşama 5), YouTube (6), TikTok (7)."
    )
    return _say("yardim", "Ödevlerini, notlarını, devamsızlığını ve takvimini söyleyebilirim, günün özetini "
                          "verebilirim; geri kalan her şeyi de sorabilirsin.", display)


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
    solved = school.solved_open_tests(snap)
    solved_note = f"Açık {solved} test var ama hepsini çözmüşsün." if solved else ""
    if not items:
        return _say("odev", ("Teslim bekleyen ödevin yok. " + solved_note).strip()
                    if solved else "Teslim bekleyen ödevin ya da açık testin yok.")
    lines = [f"- {it['title']} ({it['course']}, {it['kind']}) · {school.fmt_due(it['due'])} · "
             f"{school.fmt_left(it['due'])}" for it in items]
    first = items[0]
    speak = (f"{len(items)} bekleyen işin var. En yakını {first['title']}, "
             f"{school.fmt_left(first['due'])}.")
    return _say("odev", speak, "**Bekleyen ödev ve testler**\n" + "\n".join(lines)
                + (f"\n\n_{solved_note}_" if solved else "")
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
    # Teorik + uygulama TOPLAM olarak değerlendirilir (Deniz'in tercihi; bkz. school.apply_limits)
    rows, tracked = [], []
    for a in obs["attendance"]:
        if not a.get("required", True):
            rows.append(f"- {a['code']} {a['name']}: devam zorunluluğu yok")
            continue
        used, limit = a["total_absent"], a["total_limit"]
        if not limit:
            rows.append(f"- {a['code']} {a['name']}: {used} saat (sınır bilinmiyor)")
            continue
        left = limit - used
        rows.append(f"- {a['code']} {a['name']}: {used}/{limit} saat · "
                    + (f"**{-left} saat fazla**" if left < 0 else f"{left} saat hakkın kaldı"))
        tracked.append((used / limit, a, left))
    tracked.sort(key=lambda x: x[0], reverse=True)
    if not tracked or tracked[0][0] == 0:
        speak = "Hiç devamsızlığın yok."
    else:
        _, a, left = tracked[0]
        speak = (f"Dikkat, {a['code']} dersinde devamsızlık hakkını {-left} saat aşmış görünüyorsun."
                 if left < 0 else
                 f"En riskli ders {a['code']}: {a['total_limit']} saatlik haktan {a['total_absent']} saat "
                 f"kullandın, {left} saat kaldı.")
        close = [x[1]["code"] for x in tracked[1:] if x[0] >= 0.8]
        if close:
            speak += f" Sınıra yakın diğer dersler: {', '.join(close)}."
    return _say("devamsizlik", speak, "**Devamsızlık (kullanılan / toplam hak)**\n" + "\n".join(rows)
                + f"\n\n_OBS: {school.fmt_due(obs['fetched_at'])}_")


# ── Takvim + özet (Aşama 4) ──────────────────────────────────────────────────
_GUN_ADLARI = ["pazartesi", "salı", "çarşamba", "perşembe", "cuma", "cumartesi", "pazar"]
_GUN = r"bugün(kü)?|yarın(ki)?|öbür gün|yarından sonra|bu hafta(ki)?|hafta ?sonu|haftaya|gelecek hafta|" \
       + "|".join(_GUN_ADLARI)
_TAKVIM = re.compile(
    rf"^({_GUN})( günü)?( için)? "
    r"(ne var|neler var|ne yapıyorum|programım( ne)?|planım( ne)?|etkinliklerim|takvimim(de ne var)?|"
    r"(bir şey|etkinlik|program|plan) var mı)( acaba)?$"
    r"|^takvim(im|imde ne var|e bak|imi oku)$")


def _takvim(t: str) -> RouterReply:
    from jarvis.modules import calendar as cal

    today = datetime.now().date()
    if t.startswith("takvim") or t.startswith("bu hafta"):
        days = cal.week_days(today, "bu hafta") if t.startswith("bu hafta") else cal.week_days(today, "7gün")
    elif re.match(r"hafta ?sonu", t):
        days = cal.week_days(today, "hafta sonu")
    elif t.startswith(("haftaya", "gelecek hafta")):
        days = cal.week_days(today, "haftaya")
    elif t.startswith(("öbür gün", "yarından sonra")):
        days = [today + timedelta(days=2)]
    elif t.startswith("yarın"):
        days = [today + timedelta(days=1)]
    elif t.startswith("bugün"):
        days = [today]
    else:
        wd = _GUN_ADLARI.index(t.split()[0])
        days = [today + timedelta(days=(wd - today.weekday()) % 7)]
    speak, display = cal.answer_days(days)
    return _say("takvim", speak, display)


def _ozet(_: str) -> RouterReply:
    from jarvis.modules import briefing

    speak, display = briefing.build("ask")
    return _say("ozet", speak, display)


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
    ("takvim", _TAKVIM, _takvim),
    ("ozet", re.compile(r"^(sabah özeti|günün özeti|bugünün özeti|özet ver|özet geç|bana (bir )?özet (ver|geç)|"
                        r"günü özetle|günümü özetle|günüm nasıl)$"), _ozet),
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
