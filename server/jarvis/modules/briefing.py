"""Sabah özeti ve PC açılış özeti (brief §1, §5.3; CLAUDE.md yol haritası 3. madde).

İçerik: bugünün takvimi (akşamsa yarınınki de), yaklaşan ödev/testler, son 24 saatte gelen
yeni notlar ve devamsızlık değişiklikleri. `speak` kısa tutulur (ElevenLabs kotası),
ayrıntı `display`'de.

Sabah özeti FCM bildirimi olarak gider; dokununca telefon mesajı sesli okur (message_id).
Açılış özeti PC'de HUD penceresi açılınca seslendirilir.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

from jarvis.config import load_config
from jarvis.modules import calendar as cal
from jarvis.storage.db import Message, kv_get, kv_set, session

log = logging.getLogger("jarvis.briefing")
SOON = timedelta(days=3)


def _greeting(now: datetime) -> str:
    h = now.hour
    if 5 <= h < 11:
        return "Günaydın Deniz."
    if 11 <= h < 17:
        return "Merhaba Deniz."
    if 17 <= h < 23:
        return "İyi akşamlar Deniz."
    return "İyi geceler Deniz."


def _calendar_part(now: datetime, startup: bool) -> tuple[list[str], list[str]]:
    speak, display = [], []
    snap = cal.snapshot()
    today = now.date()
    if not snap:
        display.append("**Takvim:** henüz telefondan alınmadı.")
        return speak, display
    days: list[date] = [today]
    if now.hour >= 18:
        days.append(today + timedelta(days=1))
    for day in days:
        evs = cal.events_on(day, snap)
        if day == today and startup:  # açılışta bitmiş etkinlikleri sayma
            evs = [e for e in evs if e.all_day or e.end > now or e.end == e.start and e.start >= now]
        label = cal.fmt_day(day, today)
        display.append(f"**{label}**\n" + ("\n".join(cal.line(e, day) for e in evs) or "- boş"))
        if evs:
            speak.append(cal.speak_day(evs, day, today, limit=3))
        elif day == today:
            speak.append("Bugün için takviminde başka bir şey yok." if startup else "Bugün takviminde bir şey yok.")
        else:
            speak.append("Yarın takviminde bir şey yok.")
    note = cal.stale_note(snap, now)
    if note:
        display.append(f"_{note}_")
    return speak, display


def _school_part(now: datetime) -> tuple[list[str], list[str]]:
    from jarvis.modules import school

    speak, display = [], []
    snap = school.learn_snapshot(max_age_min=120)  # eskiyse tazeler; ulaşamazsa kayıtlıyı kullanır
    if snap:
        items = school.pending_work(snap, now)
        soon = [it for it in items if datetime.fromisoformat(it["due"]) - now <= SOON]
        if soon:
            first = soon[0]
            speak.append(f"Üç gün içinde {len(soon)} teslimin var; en yakını {first['title']}, "
                         f"{school.spoken_left(first['due'], now)}." if len(soon) > 1 else
                         f"Yaklaşan teslim: {first['title']}, {school.spoken_left(first['due'], now)}.")
        elif items:
            speak.append(f"Yakın teslim yok; toplam {len(items)} bekleyen işin var.")
        else:
            speak.append("Bekleyen ödevin yok.")
        if items:
            display.append("**Bekleyen ödev ve testler**\n" + "\n".join(
                f"- {it['title']} ({it['course']}, {it['kind']}) · {school.fmt_left(it['due'], now)}" for it in items[:6]))
        solved = school.solved_open_tests(snap, now)
        if solved:
            display.append(f"_Açık {solved} test daha var ama hepsini çözmüşsün._")
    else:
        display.append("**IEULearn:** şu an ulaşılamadı.")

    # Takvimdeki sunum/sınav gibi teslimler (bugün-yarın zaten takvim kısmında okunuyor)
    later = [d for d in school.calendar_deadlines(now, days=7)
             if datetime.fromisoformat(d["due"]).date() > now.date() + timedelta(days=1)]
    if later:
        d = later[0]
        speak.append(f"{d['title']} yaklaşıyor, {school.spoken_left(d['due'], now, d['all_day'])}.")
        display.append("**Yaklaşan teslimler (takvim)**\n" + "\n".join(
            f"- {x['title']} · {school.fmt_due(x['due'])}" for x in later))

    events = school.recent_events(24, now)
    grades = [e for e in events if e["title"] in ("Yeni not", "Harf notu")]
    absence = [e for e in events if e["title"].startswith("Devamsızlık")]
    if grades:
        speak.append(f"Son 24 saatte {len(grades)} yeni not geldi." if len(grades) > 1
                     else f"Yeni not: {grades[0]['body']}.")
    if absence:
        speak.append("Devamsızlığında değişiklik var, panelden bakabilirsin.")
    if grades or absence:
        display.append("**Son 24 saat**\n" + "\n".join(f"- {e['title']}: {e['body']}" for e in grades + absence))
    if kapali := school.obs_kapali(now):
        speak.append(kapali + ".")
        display.append("_OBS oturumu kapalı: notlar güncel olmayabilir (Panel → güvenlik kodu)._")
    return speak, display


def _social_part() -> tuple[list[str], list[str]]:
    """Hesap başına son video (Seçim Sende, Nedenmiş). Bağlı hesap yoksa boş. 3 saatten eskiyse tazelenir."""
    from jarvis.config import load_config
    from jarvis.modules import social, youtube

    cfg = load_config()
    if not (cfg.youtube.enabled or cfg.tiktok.enabled) or not social.connected():
        return [], []
    # TikTok: tarayıcı açılmaz, zamanlanmış kontrolün kaydı kullanılır
    return social.report(yt_snap=youtube.stats(max_age_min=180) if youtube.connected() else {})


def build(kind: str = "morning", now: datetime | None = None) -> tuple[str, str]:
    """(speak, display). kind: "morning" (sabah bildirimi) | "startup" (PC açılışı) | "ask" (sorulunca)
    | "gun" (öğleden sonraya kalan sabah bildirimi: bitmiş etkinlik sayılmaz)."""
    now = now or datetime.now()
    startup = kind in ("startup", "gun")
    c_speak, c_disp = _calendar_part(now, startup)
    try:
        s_speak, s_disp = _school_part(now)
    except Exception:
        log.exception("Özetin okul kısmı hazırlanamadı")
        s_speak, s_disp = [], ["**Okul:** bilgi alınamadı."]
    try:
        v_speak, v_disp = _social_part()
    except Exception:
        log.exception("Özetin video kısmı hazırlanamadı")
        v_speak, v_disp = [], []
    from jarvis.brain.warmup import today_note

    warm = today_note(now)
    head = ["Merhaba Deniz." if kind == "gun" else _greeting(now)] if kind != "ask" else []
    if warm:
        head.append(warm)
    # Öz-kontrol (test raporu §4 madde 11): sadece sorun varsa tek satır, en sonda
    h_speak, h_disp = [], []
    if kind != "ask":
        from jarvis.modules import school, selfcheck

        obs = school.obs_kapali(now)  # okul kısmında söylendi
        bad = [b for b in selfcheck.problems() if not b.startswith("Whisper henüz") and b != obs]
        if bad:
            h_speak = [f"Bir de: {bad[0]}." + (f" ({len(bad) - 1} sorun daha var, 'kendini kontrol et' de.)"
                                              if len(bad) > 1 else "")]
            h_disp = ["**Sistem:** " + "; ".join(bad)]
    o_speak, o_disp = [], []
    if kind != "ask":  # gece gelenlere bakıp önerilen işler (24 Ara); "birincisini yap" deyince yapılır
        from jarvis.modules import oneri

        try:
            o, d = oneri.metin(oneri.uret(now))
            o_speak, o_disp = [o] if o else [], [d] if d else []
        except Exception:
            log.exception("Öneriler hazırlanamadı")
    # Sıra Deniz'in senaryosundaki gibi: selam → hesap raporları → takvim → okul → (varsa) sistem sorunu
    speak = " ".join(head + v_speak + c_speak + s_speak + o_speak + h_speak)
    title = {"morning": "Sabah özeti", "startup": "Açılış özeti", "gun": "Günün özeti"}.get(kind, "Özet")
    display = f"**{title}** · {now.day} {cal.AY[now.month - 1]} {cal.GUN[now.weekday()]}\n\n" + \
        "\n\n".join(v_disp + c_disp + s_disp + o_disp + h_disp)
    return speak, display


def save(kind: str, now: datetime | None = None) -> Message:
    """Özeti mesaj geçmişine yazar (telefon sesini /api/tts/{id}'den alır)."""
    speak, display = build(kind, now)
    from jarvis.modules import kisisel

    if kisisel.misafir():
        speak = "Özetin hazır, ekrana yazdım."
    with session() as s:
        msg = Message(device_id=None, role="jarvis", text=display, speak=speak, source="router",
                      intent="ozet_morning" if kind == "gun" else f"ozet_{kind}")
        s.add(msg)
        s.commit()
        s.refresh(msg)
        return msg


def send_morning(force: bool = False, now: datetime | None = None) -> Message | None:
    """Sabah özeti bildirimi (günde bir kez). Öğleden sonraya kaldıysa "Günün özeti"."""
    now = now or datetime.now()
    gec = now.hour >= 12
    today = now.date().isoformat()
    if not force and kv_get("briefing_sent") == today:
        return None
    msg = save("gun" if gec else "morning", now)
    kv_set("briefing_sent", today)  # telefona ulaşamasa da bugünün özeti hazır: her denemede yenisi üretilmesin
    from jarvis.notify import outbox

    body = msg.speak.removeprefix("Merhaba Deniz." if gec else _greeting(now)).strip() or msg.speak
    lost = outbox.push_many([("Günün özeti" if gec else "Günaydın Deniz ☀️", body[:400])], "takvim",
                            {"action": "briefing", "message_id": str(msg.id)}, ttl_hours=6)
    log.info("Sabah özeti %s (mesaj %s)", "sırada bekliyor: telefona ulaşılamıyor" if lost else "gönderildi", msg.id)
    return msg


CATCH_UP = timedelta(hours=3)


def son_an(start: datetime) -> datetime:
    """Kaçan özet en geç ne zaman gönderilir. start: bugünkü özet saati."""
    try:
        h, m = (int(x) for x in load_config().briefing.catch_up_until.split(":"))
        son = start.replace(hour=h, minute=m)
    except ValueError:  # boş ya da bozuk
        return start + CATCH_UP
    return son if son > start else start + CATCH_UP


def catch_up(now: datetime | None = None) -> Message | None:
    """Özet saatinde PC uyuyorduysa uyanınca gönderir (`son_an`a kadar). Zamanlayıcı 10 dakikada bir bakar."""
    now = now or datetime.now()
    when = load_config().briefing.morning_time
    if not when:
        return None
    h, m = (int(x) for x in when.split(":"))
    start = now.replace(hour=h, minute=m, second=0, microsecond=0)
    # İlk 5 dakikayı asıl işe bırak (önce takvim senkronu, sonra özet)
    if not (start + timedelta(minutes=5) <= now <= son_an(start)) or kv_get("briefing_sent") == now.date().isoformat():
        return None
    return send_morning(now=now)


def request_calendar_sync() -> None:
    """Telefona sessiz (data-only) istek: takvimi şimdi gönder. Sabah özetinden önce çalışır."""
    from jarvis.notify.fcm import send_data

    try:
        send_data({"action": "calendar_sync"})
    except Exception as e:
        log.warning("Takvim senkron isteği gönderilemedi: %s", e)
