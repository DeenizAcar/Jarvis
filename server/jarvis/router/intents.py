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
    urls: list[str] | None = None  # PC'den sorulduysa tarayıcıda açılacak linkler (ödevler)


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
        "- \"ödevlerim ne durumda\", \"ödevlerimi aç\" (PC'de), \"notlarım\", \"devamsızlığım\"\n"
        "- \"günaydın\": günün özeti\n"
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
    """Ders ders bekleyen ödev/testler + takvimdeki sunum/sınav gibi teslimler.

    PC'den (HUD) sorulursa ödev sayfaları tarayıcıda da açılır (api._answer, RouterReply.urls)."""
    from jarvis.modules import school

    snap = school.learn_snapshot()
    deadlines = school.calendar_deadlines()
    if not snap and not deadlines:
        return _say("odev", "IEULearn'e şu an ulaşamadım, birazdan tekrar dene.")
    items = school.pending_work(snap) if snap else []
    solved = school.solved_open_tests(snap) if snap else 0
    solved_note = f"Açık {solved} test daha var ama hepsini çözmüşsün." if solved else ""

    # Derse göre grupla (en yakın teslimi olan ders önce)
    by_course: dict[str, list[dict]] = {}
    for it in items:
        by_course.setdefault(it["course"], []).append(it)
    spoken, lines = [], []
    for course, its in by_course.items():
        name = school.short_course(course)
        first = its[0]
        if len(its) == 1:
            spoken.append(f"{name} dersinde {first['title']} bekliyor, {school.spoken_left(first['due'])}.")
        else:
            spoken.append(f"{name} dersinde {len(its)} {first['kind'] if all(i['kind'] == first['kind'] for i in its) else 'iş'}"
                          f" bekliyor, en yakını {school.spoken_left(first['due'])}.")
        lines.append(f"**{course}**")
        lines += [f"- {it['title']} ({it['kind']}) · {school.fmt_due(it['due'])} · {school.fmt_left(it['due'])}"
                  for it in its]
    if deadlines:
        lines.append("**Takvimden**")
        lines += [f"- {d['title']} · {school.fmt_due(d['due'])} · {school.spoken_left(d['due'], all_day=d['all_day'])}"
                  for d in deadlines]
        near = deadlines[:2]
        spoken.append("Takviminde " + " ve ".join(
            f"{d['title']} var, {school.spoken_left(d['due'], all_day=d['all_day'])}" for d in near) + ".")

    if not items and not deadlines:
        return _say("odev", ("Teslim bekleyen ödevin yok. " + solved_note).strip()
                    if solved else "Teslim bekleyen ödevin ya da açık testin yok.")
    intro = "Deniz, " if spoken else ""
    if not items:
        intro += "IEULearn'de bekleyen ödevin yok. "
    if len(spoken) > 4:  # sesli cevap kısa kalsın; ayrıntı ekranda
        rest = len(spoken) - 4
        spoken = spoken[:4] + [f"Bir de {rest} başka şey var, ekranda yazıyor."]
    speak = intro + " ".join(spoken)
    if solved and not items:
        speak += " " + solved_note
    display = "\n".join(lines)
    if solved:
        display += f"\n\n_{solved_note}_"
    if snap:
        display += f"\n\n_IEULearn: {school.fmt_due(snap['fetched_at'])} · PC'de açmak için: \"ödevlerimi aç\"_"
    r = _say("odev", speak, display)
    r.urls = [it["url"] for it in items]
    return r


def _odev_ac(_: str) -> RouterReply:
    from jarvis.modules import school

    snap = school.learn_snapshot()
    items = school.pending_work(snap) if snap else []
    if not items:
        return _say("odev_ac", "Açılacak bekleyen ödev yok.")
    n = school.open_on_pc([it["url"] for it in items])
    if not n:
        return _say("odev_ac", "Ödevleri PC'de açamadım.")
    return _say("odev_ac", f"{n} ödev sayfasını PC'de açtım." if n > 1 else "Ödev sayfasını PC'de açtım.")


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


def _ozet(t: str) -> RouterReply:
    from jarvis.modules import briefing

    # "günaydın …" selamla başlar (saate göre), "günün özeti" doğrudan içeriğe girer
    if t.startswith("günaydın"):  # "gunaydin": istemciler arkada müzik çalar
        return _say("gunaydin", *briefing.build("morning"))
    return _say("ozet", *briefing.build("ask"))


# ── Sohbet kalıpları: Claude'a gitmesin (log'da tekrar edenler, 13 Kas) ─────
def _selam(t: str) -> RouterReply:
    if re.search(r"nasılsın|naber|ne haber|iyi misin", t):
        return _say("selam", "İyiyim Deniz, buradayım. Sen nasılsın?")
    return _say("selam", "Selam Deniz, buradayım. Ne yapalım?")


def _tesekkur(_: str) -> RouterReply:
    return _say("tesekkur", "Rica ederim.")


def _iyi_geceler(_: str) -> RouterReply:
    from jarvis.modules import calendar as cal

    tomorrow = datetime.now().date() + timedelta(days=1)
    evs = [e for e in cal.events_on(tomorrow) if not e.all_day]
    if evs:
        e = evs[0]
        when = f"saat {e.start:%H:%M}" if e.start.minute else f"saat {e.start.hour}"
        return _say("iyi_geceler", f"İyi geceler Deniz. Yarın ilk işin {when}, {e.title}.")
    return _say("iyi_geceler", "İyi geceler Deniz.")


# (isim, kalıp, işleyici). Sıra önemli: ilk eşleşen kazanır. Kalıplar normalize edilmiş
# metne uygulanır (küçük harf, kesme işareti ve noktalama yok).
INTENTS: list[tuple[str, re.Pattern, Callable[[str], RouterReply]]] = [
    ("yeni_konu", re.compile(r"^(yeni (konu|sohbet)|konuyu değiştir(elim)?|baştan başla(yalım)?)$"), _reset),
    ("saat", re.compile(r"^(saat kaç|saat ne|saati söyle)( oldu)?$"), _time),
    ("tarih", re.compile(r"^(bugün )?(ayın kaçı|günlerden ne|tarih ne|bugünün tarihi|hangi gündeyiz)$"), _date),
    ("ping", re.compile(r"^(orada mısın|burada mısın|uyanık mısın|ping|test)$"), _ping),
    ("yardim", re.compile(r"^(yardım|neler yapabilirsin|ne yapabilirsin|komutlar)$"), _help),
    ("odev_ac", re.compile(r"^(ödev(ler)?imi|ödevleri|ödev sayfalarını)( (pcde|pc de|bilgisayarda))? aç$"), _odev_ac),
    ("odev", re.compile(r"\b(ödevim var mı|ödevlerim|ödev var mı|teslim tarihleri|testlerim|ödev durumum|"
                        r"hangi ödevler(im)? var|ödevler ne durumda|bekleyen (ödev|iş)ler(im)?|yaklaşan teslimler)\b"),
     _odev),
    ("devamsizlik", re.compile(r"\b(devamsızlığım|devamsızlıklarım|devamsızlık durumum|devamsızlık hakkım|"
                               r"devamsızlık(ım)? ne durumda|kaç saat devamsızlığım var)\b"), _devamsizlik),
    ("not", re.compile(r"\b(notlarım|notum geldi mi|yeni not var mı|notlar(ım)? ne durumda)\b"), _notlar),
    ("takvim", _TAKVIM, _takvim),
    ("ozet", re.compile(r"^(sabah özeti|günün özeti|bugünün özeti|özet ver|özet geç|bana (bir )?özet (ver|geç)|"
                        r"günü özetle|günümü özetle|günüm nasıl)$"
                        r"|^günaydın( (özet(leri|i)?( ver| geç)?|özetle|bugün ne var|neler var))?$"), _ozet),
    ("selam", re.compile(r"^(selam|selamlar|merhaba|salam|hey|selamün aleyküm|selamun aleykum)?"
                         r"( ?(nasılsın|naber|ne haber|iyi misin))?$"), _selam),
    ("tesekkur", re.compile(r"^(çok )?(teşekkürler|teşekkür ederim|sağ ol|sağol|eyvallah)( jarvis)?$"), _tesekkur),
    ("iyi_geceler", re.compile(r"^iyi geceler$"), _iyi_geceler),
    ("spotify", re.compile(r"\b(spotify|listemi çal|şarkıyı (geç|değiştir)|sonraki şarkı|müziği (durdur|aç|kapat)|ne çalıyor)\b"),
     _soon("Spotify kontrolü", 5)),
    ("pc_guc", re.compile(r"\b(pcyi|bilgisayarı) (kapat|uyut|kilitle|aç|yeniden başlat)\b"),
     _soon("PC güç kontrolü", 5)),
]


def route(text: str) -> RouterReply | None:
    t = normalize(text)
    # Hitap kelimesi komutun parçası değil: "jarvis saat kaç", "orada mısın jarvis"
    t = re.sub(r"^(hey )?jarvis\s*|\s*jarvis$", "", t).strip()
    t = re.sub(r"\s+jarvis\s+", " ", t)  # "günaydın jarvis özetleri ver"
    if not t:
        return _say("ping", "Buradayım Deniz.") if normalize(text) else _say("bos", "Bir şey yazmadın.")
    for _name, pattern, handler in INTENTS:
        if pattern.search(t):
            return handler(t)
    return None
