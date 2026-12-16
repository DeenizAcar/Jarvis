"""Niyet yönlendirici (brief §2.4, §3.1-3).

Basit, kalıplı komutları anahtar kelime / regex ile yakalar ve Claude'u çağırmadan
cevaplar. Eşleşmeyen her şey claude -p'ye gider.

Kalıplar dar tutulur: "YouTube için başlık öner" gibi düşünme isteyen cümleler
yanlışlıkla burada yakalanmamalı.
"""

from __future__ import annotations

import re
from contextvars import ContextVar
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
        "- \"yeni konu\": sohbeti sıfırlar\n"
        "- PC: \"bilgisayarı kilitle / uyut / kapat / yeniden başlat\" (kapatmada onay sorar, \"iptal\" durdurur)\n"
        "- \"YouTube <arama>\": PC'de YouTube'da arar; \"googleda <arama> ara\"\n"
        "- Işık: \"ışığı aç / kapat / kıs / yüzde 30 yap\", \"ışık açık mı\"\n"
        "- Ses: \"sesi biraz kıs\", \"bilgisayarın sesini yüzde 30 yap\", \"sessize al\"\n"
        "- Aç: \"Gmail'i aç\", \"learne gir\", \"github.com'a git\", \"Discord'u aç / kapat\", \"İndirilenleri aç\", "
        "\"bluetooth ayarlarını aç\"\n"
        "- Oyun: \"Silksong'u aç\", \"balatro oyna\", \"hangi oyunlarım var\"\n"
        "- \"ekran görüntüsü al\", \"masaüstünü göster\"\n"
        "- \"10 dakika sonra beni uyar\", \"5 dakika sonra çayı hatırlat\", \"saat 15 30da ders hatırlat\", "
        "\"zamanlayıcı iptal et\"\n"
        "- \"hava nasıl\", \"yarın yağmur yağacak mı\"\n"
        "- Bilgisayarda çok adımlı işler: \"bilgisayarda …\" (ekranı görerek yapar; Esc'e iki kez basınca durur)\n"
        "- Spotify (PC'de): \"omagad listemi çal\", \"<sanatçı ya da şarkı> çal\", \"müziği durdur\", \"sonraki şarkı\", "
        "\"sesi yüzde 40 yap\", \"ne çalıyor\"\n"
        "- Modlar: \"oyun modu\", \"iyi geceler\" (sessiz profil), \"günaydın\", \"güzin film\", \"güzin oyun\"\n"
        "- \"güzin acil modu\" / \"güzin acil kapat\": Güzin yazınca haber veririm\n"
        "- \"neden konuları\": Neden? serisi için konu adayları; \"üçüncüyü yap\" onaylar ve videoyu ürettirir\n"
        "- \"üretim ne durumda\", \"sıradaki videoyu yap\", \"üretimi tekrar dene\": video üretimi\n"
        "- \"paylaşımı iptal et\", \"paylaşım ne durumda\", \"paylaşımı tekrar dene\": video paylaşımı\n"
        "- \"son videom kaç izlendi\", \"oylar ne durumda\": YouTube kanalları (bağlanınca)\n\n"
        "Yakında: TikTok istatistikleri."
    )
    return _say("yardim", "Ödevlerini, notlarını ve takvimini söylerim; ışığı, sesi, müziği, oyunları, siteleri ve "
                          "uygulamaları açıp kapatırım, hatırlatma kurarım, hava durumunu söylerim; bilgisayarda "
                          "çok adımlı işleri de ekranı görerek yaparım. Geri kalan her şeyi sorabilirsin.",
                display)


# Sayının okunuşuna göre bulunma eki: 2'de, 3'te, 4'te, 5'te, 6'da, 7'de, 8'de
_EK = {2: "de", 3: "te", 4: "te", 5: "te", 6: "da", 7: "de", 8: "de"}


def _soon(feature: str, phase: int) -> Callable[[str], RouterReply]:
    def handler(_: str) -> RouterReply:
        return _say(f"yakinda_{phase}",
                    f"{feature} henüz hazır değil, Aşama {phase}'{_EK.get(phase, 'de')} geliyor.")
    return handler


# ── Okul (Aşama 2) ───────────────────────────────────────────────────────────
# Ödev/not/devamsızlık kalıpları cümle içinde de aranır; başka bir iş isteniyorsa (yaz, gönder, hakkında) Claude'a
_BASKA_IS = re.compile(r"\b(hakkında|ile ilgili|nerede|nasıl|yaz|yazar mısın|gönder|mail|e posta|eposta|mesaj|özetle|çevir|anlat)\b")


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
        from jarvis.modules import pc

        pc.run_mode_async("gunaydin")  # Control Center → Entertainment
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
    from jarvis.modules import pc

    pc.run_mode_async("iyi_geceler")  # Control Center → Quiet (gece PC AFK kalıyor)
    tomorrow = datetime.now().date() + timedelta(days=1)
    evs = [e for e in cal.events_on(tomorrow) if not e.all_day]
    if evs:
        e = evs[0]
        when = f"saat {e.start:%H:%M}" if e.start.minute else f"saat {e.start.hour}"
        return _say("iyi_geceler", f"İyi geceler Deniz. Yarın ilk işin {when}, {e.title}.")
    return _say("iyi_geceler", "İyi geceler Deniz.")


# ── PC kontrolü (Aşama 5): güç, YouTube, Spotify, modlar ────────────────────
_GUC_SORU = {"kilitle": "Bilgisayarı kilitleyeyim mi?", "uyut": "Bilgisayarı uyutayım mı?",
             "kapat": "Bilgisayarı kapatayım mı?", "yeniden_baslat": "Bilgisayarı yeniden başlatayım mı?"}
# Whisper "PC'yi"yi "pisiyi", "seri", "pc yi" diye; "kilitle"yi "kilitli" diye duyabiliyor (13 Kas log'u).
# "ekranı" PC adı DEĞİL (16 Ara, hata 2: "ekranı kapat" bilgisayarı kapatma onayı soruyordu); sadece kilitlemede geçer.
_PC_ADI = r"(pc ?yi|pc|pisi ?yi|pisi|seri|bilgisayar(ı|ımı|i)?|laptop(u|umu)?)"
_PC_GUC = re.compile(
    rf"^({_PC_ADI} |ekranı )?(?P<a>kilitle|kilitli|kilitler misin|kilitle(yebilir misin)?)$"
    rf"|^({_PC_ADI} )?(?P<b>uyut|uyutur musun|uyku moduna al|uykuya al|uyusun)$"
    rf"|^{_PC_ADI} (?P<c>kapat|kapatır mısın|kapansın|yeniden başlat|yeniden başlatır mısın|aç)$")


_EKRAN_KAPAT = re.compile(r"^(ekranı|ekranları|ekranlarımı|ekranımı|monitörü|monitörleri|monitörlerimi|monitörümü) "
                          r"(kapat|kapatır mısın|söndür|karart)$")


def _ekran_kapat(_: str) -> RouterReply:
    from jarvis.modules import pc

    pc.monitor_off()
    return _say("ekran_kapat", "Ekranları kapatıyorum; fareyi oynatınca açılır.")


def _do_power(action: str) -> RouterReply:
    from jarvis.config import load_config
    from jarvis.modules import pc

    if not pc.power(action):
        return _say("pc_guc", "Bunu yapamadım, Windows izin vermedi.")
    secs = load_config().pc.shutdown_delay_seconds
    text = {"kilitle": "Bilgisayarı kilitliyorum.",
            "uyut": "Bilgisayarı uyutuyorum.",
            "kapat": f"Bilgisayar {secs} saniye sonra kapanacak. Vazgeçersen iptal de.",
            "yeniden_baslat": f"Bilgisayar {secs} saniye sonra yeniden başlayacak. Vazgeçersen iptal de."}[action]
    return _say("pc_guc", text)


def _pc_guc(t: str) -> RouterReply:
    from jarvis.config import load_config
    from jarvis.modules import pc

    m = _PC_GUC.match(t)
    if m.group("a"):
        action = "kilitle"
    elif m.group("b"):
        action = "uyut"
    elif m.group("c") == "aç":  # bu cevap geldiyse PC zaten açık; kapalıyken telefon "PC'yi uyandır" düğmesini kullanır
        return _say("pc_guc", "Bilgisayar zaten açık.")
    else:
        action = "yeniden_baslat" if m.group("c").startswith("yeniden") else "kapat"
    if action in load_config().pc.confirm:
        pc.set_pending(action)
        return _say("pc_guc_onay", _GUC_SORU[action] + " Emin misin?")
    return _do_power(action)


_ONAY = re.compile(r"^(evet|evet eminim|eminim|onayla|onaylıyorum|evet (kapat|uyut|kilitle|yap|başlat))$")
_IPTAL = re.compile(r"^(hayır|iptal|iptal et|vazgeç|vazgeçtim|boş ?ver|kapatma|kapatmayı iptal et)$")
_ANSWER = re.compile(f"{_ONAY.pattern}|{_IPTAL.pattern}")


def _onay(_: str) -> RouterReply | None:
    from jarvis.agent import core as agent
    from jarvis.modules import pc

    from jarvis.router import pending

    if agent.pending_confirm():  # bilgisayar ajanı riskli adım için onay bekliyor
        return _say("ajan", agent.answer_confirm(None, True))
    p = pending.take()  # tek bekleyen soru; başka cümle gelince route() onu düşürür
    if p and p["kind"] == "power":
        return _do_power(p["data"]["action"])
    if p and p["kind"] == "close_app":
        from jarvis.agent import apps

        r = apps.close_app(p["data"]["name"])
        return _say("uygulama", f"Kapattım: {r[1]} {r[0]} penceresi." if r else "Kapatılacak pencere kalmamış.")
    if p and p["kind"] == "agent_task":
        return _say("ajan", agent.start(p["data"]["task"], from_phone=p["data"].get("phone", False)))
    return None  # bekleyen soru yoksa "evet" Claude'a gider


def _iptal(_: str) -> RouterReply | None:
    from jarvis.agent import core as agent
    from jarvis.modules import pc

    if agent.pending_confirm():
        return _say("ajan", agent.answer_confirm(None, False))
    if agent.running():
        agent.stop()
        return _say("ajan", "Görevi durdurdum.")

    from jarvis.router import pending

    p = pending.take()
    if p:
        return _say("ajan" if p["kind"] == "agent_task" else "pc_guc", "Tamam, vazgeçtim.")
    if pc.cancel_shutdown():
        return _say("pc_guc", "Kapatmayı iptal ettim.")
    from jarvis.modules import publish  # bekleyen paylaşım varsa çıplak "iptal" de onu durdurur

    if publish.pending():
        return _say("paylasim_iptal", publish.cancel()[1])
    return None


def _paylasim_iptal(_: str) -> RouterReply:
    from jarvis.modules import publish

    return _say("paylasim_iptal", publish.cancel()[1])


def _paylasim_durum(_: str) -> RouterReply:
    from jarvis.modules import publish

    speak, display = publish.status_text()
    return _say("paylasim_durum", speak, display)


def _paylasim_tekrar(_: str) -> RouterReply:
    from jarvis.modules import publish

    n = publish.retry_failed()
    return _say("paylasim_tekrar", f"Tamam, {n} başarısız paylaşımı bir dakika içinde yeniden deniyorum." if n
                else "Başarısız olan bir paylaşım yok.")


# "YouTube için başlık öner", "YouTube videom kaç izlendi" gibi cümleler arama değildir.
_YT_DEGIL = re.compile(r"\b(için|öner\w*|yaz\w*|nasıl|neden|niye|kaç|videom\w*|videolarım\w*|kanalım\w*|"
                       r"istatistik\w*|yorum\w*|başlık\w*|açıklama\w*|yükle\w*|izlen\w*|abone\w*|hakkında|"
                       r"kapat\w*|durdur\w*|açma\w*|ne|neler|izleyebilir\w*)\b")
_YOUTUBE = re.compile(r"^youtube(da|dan|de|a|u|yu)?( (?P<q>.+?))??( (ara|arat|aç|bul|izle|oynat))?$"
                      r"|^(?P<q2>.+) youtubeda (ara|arat|aç|bul|izle)$")


def _youtube(t: str) -> RouterReply | None:
    from jarvis.modules import pc

    m = _YOUTUBE.match(t)
    q = (m.group("q") or m.group("q2") or "").strip()
    if not q:
        ok = pc.open_url("https://www.youtube.com")
        return _say("youtube", "YouTube'u açtım." if ok else "YouTube'u açamadım.")
    if _YT_DEGIL.search(q) or len(q.split()) > 8:
        return None
    ok = pc.youtube_search(q)
    return _say("youtube", f"YouTube'da {q} aramasını açtım." if ok else "YouTube'u açamadım.")


# ── Video hesapları (V1–V2): son video istatistiği, A/B oyu ─────────────────
_VIDEO_STAT = re.compile(
    r"^(son )?(youtube )?(videom(un)?|videolarım(ın)?|kanal(ım|larım)(ın)?|hesaplarım(ın)?)"
    r"( (kaç (izlendi|izlenme( aldı)?|izlenmiş|kişi izledi)|ne durumda|nasıl gidiyor|istatistikleri?))$"
    r"|^(youtube|kanal|video) (istatistikleri(m)?|raporu)( (ver|söyle|nedir))?$"
    r"|^son video(m)? (kaç )?(izlendi|izlenme)$")
_OYLAR = re.compile(r"^((son bölümün |hikayenin |hikâyenin |seçim sendenin )?oyları( ne durumda| kaç kaç)?"
                    r"|oy (durumu|sayımı|sonucu)|oylar ne durumda|hangi seçenek önde|a mı önde b mi)$")
_YT_YOK = "YouTube ve TikTok hesapların henüz bağlı değil; bağlama adımı test listesinde."


def _video_stat(_: str) -> RouterReply:
    from jarvis.modules import social, youtube

    if not social.connected():
        return _say("video_stat", _YT_YOK)
    # TikTok tarayıcısı burada açılmaz (yavaş, bot riski): zamanlanmış kontrolün kaydı
    speak, display = social.report(yt_snap=youtube.stats(max_age_min=30) if youtube.connected() else {})
    if not speak:
        return _say("video_stat", "Bağlı kanallarda henüz yayında bir video yok.")
    return _say("video_stat", " ".join(speak), "\n\n".join(display))


def _oylar(_: str) -> RouterReply:
    from jarvis.modules import social, tiktok, youtube

    if not social.connected():
        return _say("oylar", _YT_YOK)
    snap = youtube.stats(max_age_min=15) if youtube.connected() else {}
    tt_snap = tiktok.snapshot()
    for slug, acc in social.accounts().items():
        vt, v = social.account_votes(snap.get(slug), tt_snap.get(slug))
        if not acc.get("votes") or not vt:
            continue
        name = acc.get("name", slug)
        if not vt["a"] + vt["b"]:
            return _say("oylar", f"{name} son videosunda henüz oy yok.", f"**{v['title']}**: henüz oy yok.")
        if vt["winner"] is None:
            speak = f"{name} son videosunda oylar berabere: ikisi de {vt['a']}."
        else:
            win = vt["a"] if vt["winner"] == "A" else vt["b"]
            speak = (f"{name} son videosunda {vt['winner']} önde: yüzde {max(vt['pct_a'], vt['pct_b'])}, "
                     f"toplam {vt['a'] + vt['b']} oyun {win} tanesi.")
        display = (f"**{v['title']}** ({v['url']})\nA %{vt['pct_a']} ({vt['a']}) · B %{vt['pct_b']} ({vt['b']})"
                   f"\n_{vt['comments']} yorum; tekrar oy {vt['duplicates']}, belirsiz {vt['ambiguous']}. "
                   f"{' + '.join(social.LABEL.get(p, p) for p in vt.get('platforms', []))}._")
        for q in vt.get("quotes") or []:
            display += f"\n> “{q['text']}” — {q['author']} ({q['vote']})"
        return _say("oylar", speak, display)
    return _say("oylar", "Oy sayılacak bir hikâye videosu bulamadım.")


_NEREDE = r"(?: (?P<where>pcde|pc de|bilgisayarda|telefonda|telefonumda))?"
_SPOTIFY_YOK = "Spotify henüz bağlı değil. Bağlama adımları kurulum belgesinde."


def _where(m: re.Match) -> str | None:
    w = m.groupdict().get("where")
    return None if not w else ("telefon" if w.startswith("telefon") else "pc")


def _music(kind: str) -> Callable[[str], RouterReply | None]:
    """Spotify komutları. API bağlı değilse temel tuşlar klavyenin medya tuşlarıyla yapılır."""
    def handler(t: str) -> RouterReply | None:
        from jarvis.modules import pc, spotify

        m = _MUSIC[kind].match(t)
        api = spotify.configured()
        if kind in ("liste", "cal"):
            q = m.group("q").strip()
            if kind == "cal" and (len(q.split()) > 6 or q in ("müzik", "şarkı", "bir şeyler", "bir şey")):
                return _music("devam")(t) if len(q.split()) <= 2 else None
            if not api:
                return _say("muzik", _SPOTIFY_YOK)
            r = spotify.play(q, _where(m), playlist_only=kind == "liste")
        elif kind == "aktar":
            if not api:
                return _say("muzik", _SPOTIFY_YOK)
            r = spotify.transfer("telefon" if m.group("to").startswith("telefon") else "pc")
        elif kind == "ne":
            if not api:
                return _say("muzik", _SPOTIFY_YOK)
            r = spotify.now_playing()
        elif kind == "karistir":
            if not api:
                return _say("muzik", _SPOTIFY_YOK)
            r = spotify.shuffle(m.groupdict().get("s") != "kapat")
        elif kind == "ses":
            n, up = m.group("n"), (m.group("dir") or "") in ("aç", "yükselt", "artır")
            if api:
                r = spotify.volume(int(n)) if n else spotify.volume(delta=10 if up else -10)
            elif n:
                return _say("muzik", _SPOTIFY_YOK)
            else:  # sistem sesi: her basış 2 birim
                pc.media_key("volume_up" if up else "volume_down", 5)
                return _say("muzik", "Sesi açtım." if up else "Sesi kıstım.")
        else:  # durdur | devam | sonraki | onceki
            if not api:
                pc.media_key({"durdur": "play_pause", "devam": "play_pause", "sonraki": "next",
                              "onceki": "previous"}[kind])
                return _say("muzik", "Tamam.")
            r = {"durdur": spotify.pause, "devam": spotify.resume, "sonraki": spotify.skip,
                 "onceki": lambda: spotify.skip(previous=True)}[kind]()
        return _say("muzik", r.text)
    return handler


_MUSIC: dict[str, re.Pattern] = {
    "liste": re.compile(rf"^(spotifyda |spotifydan )?(?P<q>.+?) (çalma )?liste(mi|sini|si|m|yi){_NEREDE} (çal|aç|başlat)$"),
    "durdur": re.compile(r"^(müziği|şarkıyı|spotifyı|çalmayı) (durdur|duraklat|kapat|kes)$|^duraklat$"),
    "devam": re.compile(r"^(müziği|şarkıyı) (aç|başlat|devam ettir|oynat|çal)$|^spotifyı (devam ettir|oynat)$"
                        r"|^müziğe devam( et)?$"
                        r"|^(müzik|şarkı|bir şeyler) (aç|çal)$"),
    "sonraki": re.compile(r"^(sonraki|sıradaki) (şarkı|parça)(ya geç|yı aç)?$|^(şarkıyı|parçayı|bunu) (geç|değiştir|atla)$"),
    "onceki": re.compile(r"^(bir )?önceki (şarkı|parça)(ya (dön|geç)|yı aç)?$"),
    # Sadece "müziğin/spotify'ın sesi": çıplak "sesi …" sistem sesi (16 Ara test raporu, hata 10)
    "ses": re.compile(r"^(müziğin|spotifyın|müzik) sesi(ni)? (yüzde )?(?P<n>\d{1,3})( yap| olsun)?$"
                      r"|^(müziğin|spotifyın|müzik) sesi(ni)? (?P<dir>aç|yükselt|artır|kıs|azalt|düşür)$"),
    "karistir": re.compile(r"^karıştır(mayı)?( (?P<s>aç|kapat))?$|^karışık çal$"),
    "ne": re.compile(r"^(şu an |şimdi )?(ne|hangi şarkı|hangi parça) çalıyor$|^(bu|çalan) şarkı(nın adı)? ne$"
                     r"|^spotifyda (çalan( şarkı)? ne|ne çalıyor)$"),
    "aktar": re.compile(r"^(müziği|şarkıyı|spotifyı) (?P<to>pcye|bilgisayara|telefona|telefonuma) (al|aktar|geçir|ver)$"),
    # "kapıyı çal", "telefonumu çal" müzik değil (16 Ara test raporu, hata 11)
    "cal": re.compile(rf"^(?!(kapıyı|kapı|zili|telefonumu|telefonu|telefon|piyano|gitar)\b)"
                      rf"(spotifyda |spotifydan )?(?P<q>.+?){_NEREDE} çal$"),
}

_ACIL = re.compile(r"^güzin acil( modu(nu)?)?( (?P<s>aç|başlat|açık|kapat|kapalı|durdur))?$")


def _acil(t: str) -> RouterReply:
    from jarvis.modules import watch

    s = _ACIL.match(t).group("s") or "aç"
    on = s not in ("kapat", "kapalı", "durdur")
    watch.set_enabled(on)
    return _say("guzin_acil", "Güzin acil açık: Güzin yazınca haber vereceğim." if on
                else "Güzin acil kapalı.")


_KONU = re.compile(r"^(neden (konuları|için konu(lar)?( öner)?|serisi(ne|nin)? (konu|konuları)( öner)?)"
                   r"|yeni (video )?konular(ı)?( neler)?|konu önerileri(ni)?( (söyle|oku|ver))?)$")


def _konu(_: str) -> RouterReply:
    from jarvis.modules import topics

    qs = topics.todays()
    if not qs:
        return _say("konu", "Şu an konu önerisi bulamadım.")
    topics.mark_shown(qs[:15])  # "üçüncüyü yap" bu numaralara göre
    top = qs[:5]
    speak = "Neden serisi için ilk beş aday: " + " ".join(f"{i}, {q}" for i, q in enumerate(top, 1)) + \
            " Tam liste masaüstünde, Jarvis klasöründe."
    display = "**Neden? konu adayları**\n" + "\n".join(f"{i}. {q}" for i, q in enumerate(qs[:15], 1)) + \
              "\n\n_Tam liste: Masaüstü\\Jarvis\\konular-<tarih>.md_"
    return _say("konu", speak + " Beğendiğinin numarasını söyle, ör. üçüncüyü yap.", display)


# Konu onayı (V3): "üçüncüyü yap", "2 ve 5i seç", "3 numarayı onayla", "dördüncü konu olsun".
# Sadece sıra sayıları ve rakamlar ("onu yap", "ikisini de yap" yakalanmasın); son 24 saatte liste okunmadıysa Claude'a.
_SIRA = ["birinci", "ikinci", "üçüncü", "dördüncü", "beşinci", "altıncı", "yedinci", "sekizinci", "dokuzuncu",
         "onuncu"]
_NUM = r"(?:\d{1,2}[a-zçğıöşü]{0,6}|(?:" + "|".join(_SIRA) + r")(?:yi|yı|yu|yü|sini|sunu|sünü|si|sı|su|sü)?)"
_KONU_SEC = re.compile(rf"^(neden (serisi(nden|nde|için)? |için )?)?(?P<n>{_NUM}(( ve |, | |,){_NUM})*)"
                       r"( (numara|numaralı|konu)\w*)? (yap|seç|onayla|olsun|çek|üret)(alım|elim|ıyorum|iyorum)?$")


def _numbers(text: str) -> list[int]:
    out = []
    for tok in re.findall(r"\d{1,2}|" + "|".join(_SIRA), text):
        n = int(tok) if tok.isdigit() else _SIRA.index(tok) + 1
        if n not in out:
            out.append(n)
    return out


def _konu_sec(t: str) -> RouterReply | None:
    from jarvis.modules import topics

    if not topics.shown():
        return None
    nums = _numbers(_KONU_SEC.match(t).group("n"))
    added, bad = topics.approve(nums)
    if bad and not added:
        return _say("konu_sec", f"Listede {', '.join(map(str, bad))} numara yok; {len(topics.shown())} konu vardı.")
    if not added:
        return _say("konu_sec", "O zaten onaylı." if len(nums) == 1 else "Onlar zaten onaylı.")
    from jarvis.modules import production

    speak = "Tamam, " + " ve ".join(added) + " onaylandı."
    if bad:
        speak += f" {', '.join(map(str, bad))} numara listede yoktu."
    return _say("konu_sec", speak + " " + production.on_approved())


def _uretim_durum(_: str) -> RouterReply:
    from jarvis.modules import production

    speak, display = production.status_text()
    return _say("uretim_durum", speak, display)


def _uretim_baslat(_: str) -> RouterReply:
    from jarvis.modules import production

    _ok, msg = production.run_due()
    return _say("uretim_baslat", msg or "Şu an üretilecek bir şey yok.")


def _uretim_tekrar(_: str) -> RouterReply:
    from jarvis.modules import production

    n = production.retry_failed()
    if not n:
        return _say("uretim_tekrar", "Başarısız olan bir üretim yok.")
    _ok, msg = production.run_due()
    return _say("uretim_tekrar", f"{n} başarısız üretim yeniden sıraya girdi. {msg}")


def _onayli_konular(_: str) -> RouterReply:
    from jarvis.modules import topics

    items = topics.approved("bekliyor")
    if not items:
        return _say("konu_liste", "Onaylanmış, sırada bekleyen konu yok.")
    return _say("konu_liste", f"Sırada {len(items)} konu var: " + ", ".join(a["q"].rstrip("?") for a in items) + ".",
                "**Üretim sırasındaki Neden? konuları**\n" + "\n".join(f"- {a['q']}" for a in items))


def _konu_geri(_: str) -> RouterReply:
    from jarvis.modules import topics

    q = topics.unapprove_last()
    return _say("konu_geri", f"{q} onayını geri aldım." if q else "Geri alınacak onay yok.")


_MOD = re.compile(r"^(?P<m>[a-zçğıöşü ]+?) modu(nu|na)?( aç| başlat| geç| al)?$"
                  r"|^(?P<m2>güzin (film|oyun|dizi))( aç| başlat| zamanı)?$")
_ASCII = str.maketrans("çğıöşü", "cgiosu")


def _mod(t: str) -> RouterReply | None:
    from jarvis.modules import pc

    m = _MOD.match(t)
    name = (m.group("m") or m.group("m2")).strip().replace(" ", "_")
    modes = pc.modes()
    if name not in modes:
        name = name.translate(_ASCII)  # "güzin_film" → "guzin_film"
    mode = modes.get(name)
    if not mode:
        return None
    pc.run_mode_async(name)
    return _say("mod", mode.get("say") or f"{name.replace('_', ' ').capitalize()} modu açılıyor.")


# (isim, kalıp, işleyici). Sıra önemli: ilk eşleşen kazanır. Kalıplar normalize edilmiş
# metne uygulanır (küçük harf, kesme işareti ve noktalama yok). İşleyici None dönerse
# sıradaki kalıplara (en sonda Claude'a) geçilir.
# --- Bilgisayar ajanı (kuyruk 6b) ---
class _Original:
    """route() doldurur: ajana noktalama/URL bozulmadan gitsin; telefondan mı. İstek başına (ContextVar):
    istekler asyncio.to_thread ile paralel koşuyor, modül genelindeki sözlük yarışıyordu (16 Ara, hata 4)."""

    def __getitem__(self, k: str):
        return _ctx.get()[k]


_ctx: ContextVar[dict] = ContextVar("route_ctx", default={"text": "", "phone": False})
_original = _Original()
_AJAN = re.compile(r"^(bilgisayarda|ekranda|pcde|pc de) (?P<task>.{6,})$"
                   r"|^(?P<app>.{2,40}?) (aç|başlat) (ve )?(?P<rest>.{4,})$")
_APP_KAPAT = re.compile(r"^(?P<app>.{2,40}?) kapat$")
# Öğret modu (Skydive raporu B3): "OBS'te notlarım nerede, göster", "bana Chrome'da geçmişi göster"
# Dar: sadece "nerede / nasıl … göster" (çıplak "X göster" ekran ajanını başlatmasın)
_GOSTER = re.compile(r"^(bana )?(?P<task>.{4,}?) (nerede|nasıl (yapılır|açılır|bulunur|değiştirilir|kapatılır|"
                     r"ayarlanır))( bana)? (göster|gösterir misin|gösterebilir misin)( bana)?$"
                     r"|^(bana )?(?P<task2>.{4,}?) (nasıl yapıldığını|nasıl yapılacağını|nerede olduğunu) "
                     r"(göster|gösterir misin)( bana)?$")


def _kontrol(_: str) -> RouterReply:
    """Öz-bakım (test raporu §4 madde 11): parçalar çalışıyor mu."""
    from jarvis.modules import selfcheck

    speak, display = selfcheck.report()
    return _say("kontrol", speak, display)


def _goster(t: str) -> RouterReply | None:
    from jarvis.agent import core as agent

    m = _GOSTER.match(t)
    task = (m.group("task") or m.group("task2") or "").strip()
    if not task or task in ("masaüstünü", "masaüstü"):
        return None
    return _say("ajan", agent.start(f"{_original['text'] or task} (göster, tıklama)", from_phone=_original["phone"],
                                    teach=True))
_SORU = re.compile(r"(^| )(ne|neler|nedir|nasıl|kaç|hangi|hangisi|nerede|neresi|kim|niye|neden)( |$)"
                   r"|(^| )(mı|mi|mu|mü|mısın|misin|musun|müsün)$|\?$")


def _ajan(t: str) -> RouterReply | None:
    from jarvis.agent import core as agent

    m = _AJAN.match(t)
    # Soru ajan görevi değil (16 Ara, hata 6): "ekranda ne yazıyor", "bilgisayarda ne var" fareyi ele alıyordu
    if _SORU.search(m.group("task") or m.group("rest") or ""):
        return None
    if m.group("rest") and len(m.group("rest").split()) < 2:  # "chrome aç please": tek kelimelik ek görev değil
        return None
    if m.group("app"):
        from jarvis.agent import apps

        # "X aç ve Y" ancak X gerçekten bir uygulama ya da site ise (yanlış eşleşmeyi Claude'a bırak)
        if not apps.resolve(m.group("app")) and not re.search(r"\b(com|net|org|tr|io)\b", t):
            return None
    task = _original["text"] or t
    return _say("ajan", agent.start(task, from_phone=_original["phone"]))


def _ajan_dur(_: str) -> RouterReply | None:
    from jarvis.agent import core as agent

    return _say("ajan", "Durdum.") if agent.stop() else None


def _ajan_durum(_: str) -> RouterReply:
    from jarvis.agent import core as agent

    r = agent.last()
    if not r:
        return _say("ajan", "Bilgisayarda bir görev yapmadım.")
    if r.status == "çalışıyor":
        return _say("ajan", f"\"{r.task}\" üzerindeyim, {r.step}. adımdayım.")
    return _say("ajan", f"Son görev: \"{r.task}\". {r.result}")


def _app_kapat(t: str) -> RouterReply | None:
    from jarvis.agent import apps

    from jarvis.router import pending

    name = _APP_KAPAT.match(t).group("app")
    n = apps.count_windows(name)
    if n is None:
        return None
    if n[1] > 1:  # "chrome kapat" bütün pencereleri onaysız kapatıyordu (16 Ara test raporu)
        pending.ask("close_app", name=name)
        return _say("uygulama", f"{n[1]} {n[0]} penceresi açık, hepsini kapatayım mı?")
    r = apps.close_app(name)
    return _say("uygulama", f"Kapattım: {r[0]}.") if r else None


# --- Günlük PC komutları (16 Ara): ışık, ses, siteler, oyunlar, klasörler, ayarlar, ekran, zamanlayıcı, hava ---
_SAYI = {"bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9, "on": 10,
         "on beş": 15, "yirmi": 20, "otuz": 30, "kırk": 40, "kırk beş": 45, "elli": 50, "altmış": 60, "yarım": 0.5,
         "çeyrek": 0.25}
_NUMS = r"(\d{1,3}|bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on beş|on|yirmi|otuz|kırk beş|kırk|elli|altmış|yarım|çeyrek)"


def _n(i: int = 0) -> str:
    return rf"(?P<n{i or ''}>{_NUMS})"

_ISIK_AD = r"(odanın |odamın )?(ışığı|ışığımı|ışıkları|ışıklarımı|lambayı|lambamı|ışık|ışıklar)(nı)?"
_ISIK = re.compile(rf"^{_ISIK_AD} (?P<op>aç|yak|kapat|söndür|kıs|azalt|düşür|artır|yükselt|biraz aç|biraz kıs|"
                   rf"tam aç|sonuna kadar aç|loş yap|aç biraz|kıs biraz)$"
                   rf"|^{_ISIK_AD}( seviyesini)? (yüzde )?(?P<n>\d{{1,3}})( ?(e|a|ye|ya) (ayarla|getir|çek|indir|çıkar)| yap| olsun)?$"
                   rf"|^(?P<q>ışık(lar)? (açık mı|kapalı mı|ne durumda|yüzde kaç|kaçta))$")


def _isik(t: str) -> RouterReply:
    from jarvis.modules import commands, smartthings

    m = _ISIK.match(t)
    if m.group("q"):
        lv = smartthings.level()
        if lv is None:
            return _say("isik", "Işığın durumunu okuyamadım.")
        return _say("isik", "Işık kapalı." if lv == 0 else f"Işık yüzde {lv}.")
    op = m.group("op") or ""
    if m.group("n"):
        ok, lv, real = commands.light(int(m.group("n")))
    elif op in ("aç", "yak", "tam aç", "sonuna kadar aç"):
        ok, lv, real = commands.light(100)
    elif op in ("kapat", "söndür"):
        ok, lv, real = commands.light(0)
    elif op == "loş yap":
        ok, lv, real = commands.light(20)
    else:
        up = op in ("artır", "yükselt", "biraz aç", "aç biraz")
        ok, lv, real = commands.light(delta=25 if up else -25)
    if not ok and real is not None and lv is not None:  # betik çalıştı ama seviye tutmadı: gerçeği söyle
        now = "kapalı" if real == 0 else f"yüzde {real}"
        return _say("isik", f"Işığı yüzde {lv} yapamadım, şu an {now}. Bir daha söylersen tekrar denerim.")
    if not ok:
        return _say("isik", "Işığı ayarlayamadım; SmartThings açılamadı ya da bilgisayar kilitli.")
    return _say("isik", "Işığı kapattım." if lv == 0 else "Işığı açtım." if lv == 100 else f"Işık yüzde {lv}.")


_SES = re.compile(r"^(bilgisayarın |pcnin )?sesi(ni)? (?P<amt>biraz |az |çok |sonuna kadar |tamamen |tam )?"
                  r"(?P<op>aç|yükselt|artır|kıs|azalt|düşür|kapat)$"
                  r"|^(bilgisayarı |pcyi )?(?P<mute>sessize al|sesi sustur|sessizden çıkar|sesi geri aç)$"
                  r"|^(bilgisayarın |pcnin )?sesi(ni)? (yüzde )?(?P<n>\d{1,3})( yap| olsun)?$")


def _ses(t: str) -> RouterReply:
    from jarvis.modules import commands

    m = _SES.match(t)
    if m.group("mute"):
        on = m.group("mute") in ("sessize al", "sesi sustur")
        r = commands.set_muted(on)
        if r == "zaten":
            return _say("ses", "Zaten sessizde." if on else "Ses zaten açık.")
        if r == "hata":
            return _say("ses", "Sesi değiştiremedim.")
        return _say("ses", "Sessize aldım." if on else "Sesi geri açtım.")
    if m.group("n"):
        n = max(0, min(100, int(m.group("n"))))
        commands.system_volume(percent=n)
        return _say("ses", f"Ses yüzde {n}.")
    op, amt = m.group("op"), (m.group("amt") or "").strip()
    if op == "kapat" or (amt in ("tamamen", "tam") and op in ("kıs", "azalt", "düşür")):
        commands.system_volume(percent=0)
        return _say("ses", "Sesi kapattım.")
    if amt in ("sonuna kadar", "tamamen", "tam"):
        commands.system_volume(percent=100)
        return _say("ses", "Sesi sonuna kadar açtım.")
    step = {"biraz": 6, "az": 6, "çok": 20}.get(amt, 10)
    up = op in ("aç", "yükselt", "artır")
    commands.system_volume(delta=step if up else -step)
    return _say("ses", "Sesi açtım." if up else "Sesi kıstım.")


_ACMA = r"(aç|açar mısın|açsana|başlat|çalıştır|gir|git)"
_GIT = re.compile(rf"^(?P<x>.{{2,40}}?) (sitesini |sayfasını |web sitesini |klasörünü |klasörü )?{_ACMA}$")
_SITE_ADI = re.compile(r"\b(com|net|org|io|dev|ai|tv|app|edu)(\s?tr)?[a-zçğıöşü]*\b")


def _git(t: str) -> RouterReply | None:
    """"X aç / X'e git": site → klasör → uygulama → Steam oyunu → yoksa Claude."""
    from jarvis.agent import apps
    from jarvis.modules import commands, pc

    m = _GIT.match(t)
    x = m.group("x")
    if _SITE_ADI.search(x):  # "github.com'a git" (adres normalize'da bozulur, asıl metinden alınır)
        url = commands.domain_in(_original["text"] or t)
        if url:
            ok = pc.open_url(url)
            return _say("site", f"{url.split('//', 1)[1]} açıldı." if ok else "Adresi açamadım.")
    cands = [re.sub(r"\s*(sitesi|sayfası|klasörü)$", "", c) for c in apps._candidates(x)]
    app = apps.resolve(x)
    exact_app = app and apps.norm(app[0]) in cands
    for c in cands:
        if c in commands.FOLDERS:
            ok = commands.open_shell(commands.FOLDERS[c])
            return _say("klasor", f"{c.capitalize()} klasörünü açtım." if ok else "Klasörü açamadım.")
        if c in commands.SITES and not exact_app:
            ok = pc.open_url(commands.SITES[c])
            return _say("site", f"{c.capitalize()} açıldı." if ok else "Sayfayı açamadım.")
    if m.group(0).endswith((" git", " gir")) and not app:
        return None
    game = commands.find_game(x)
    if app and not (game and apps.norm(app[0]) not in cands):
        name = commands.bring_existing(x)  # açıksa öne getir, yeni pencere açma
        if name:
            return _say("uygulama", f"{name} zaten açıktı, öne getirdim.")
        name = apps.open_app(x)
        if name:
            return _say("uygulama", f"Açtım: {name}.")
    if game:
        ok = commands.launch_game(game[1])
        return _say("oyun", f"{game[0]} açılıyor." if ok else f"{game[0]} açılamadı.")
    return None


_OYNA = re.compile(r"^(?P<x>.{2,40}?) (oyna|oynayalım|oynamak istiyorum|oyununu aç|oyununu başlat)$")


def _oyna(t: str) -> RouterReply | None:
    from jarvis.modules import commands

    x = _OYNA.match(t).group("x")
    game = commands.find_game(x)
    if not game:
        if x in ("oyun", "bir oyun", "bir şeyler"):
            names = ", ".join(sorted(g[0] for g in commands.steam_games().values()))
            return _say("oyun", f"Steam'deki oyunların: {names}. Hangisini açayım?")
        return None
    ok = commands.launch_game(game[1])
    return _say("oyun", f"{game[0]} açılıyor." if ok else f"{game[0]} açılamadı.")


_OYUNLAR = re.compile(r"^(hangi oyunlar(ım)? var|oyunlarım( neler)?|yüklü oyunlar(ım)?( neler)?|steamde (ne|hangi oyunlar) var|steamdeki oyunlar(ım)?( neler)?)$")


def _oyunlar(_: str) -> RouterReply:
    from jarvis.modules import commands

    names = sorted(g[0] for g in commands.steam_games().values())
    if not names:
        return _say("oyun", "Steam'de yüklü oyun bulamadım.")
    return _say("oyun", f"Yüklü oyunların: {', '.join(names)}.")


_ARA = re.compile(r"^(googleda|internette|webde|googlea) (?P<q>.+?) (ara|arat|bak)$"
                  r"|^(?P<q2>.+?) (googleda|internette|googlea) (ara|arat|bak)$|^google (?P<q3>.+)$"
                  r"|^(googleda|internette) (ara|arat) (?P<q4>.+)$|^googleda (?P<q5>.+)$")


def _ara(t: str) -> RouterReply | None:
    from jarvis.modules import commands

    m = _ARA.match(t)
    q = next((m.group(g) for g in ("q", "q2", "q3", "q4", "q5") if m.group(g)), "").strip()
    if not q or q in ("aç", "chromeu aç"):
        return None
    ok = commands.google_search(q)
    return _say("ara", f"Google'da {q} aramasını açtım." if ok else "Tarayıcıyı açamadım.")


_AYAR = re.compile(r"^((?P<x>.{2,30}?) )?ayarlar(ı|ını|ına|a)( aç| git| gir)?$"
                   r"|^(?P<sw>bluetooth|wifi|wi fi|kablosuz)(u|yu|ı|yi)? (aç|kapat)$")


def _ayar(t: str) -> RouterReply | None:
    from jarvis.agent import apps
    from jarvis.modules import commands

    m = _AYAR.match(t)
    if m.group("sw"):
        from jarvis.modules import commands

        key = "bluetooth" if m.group("sw") == "bluetooth" else "wifi"
        if key in commands.SETTINGS:
            commands.open_shell(commands.SETTINGS[key])
            return _say("ayar", f"{'Bluetooth' if key == 'bluetooth' else 'Wi-Fi'} anahtarını ben çeviremiyorum; ayarını açtım.")
        return None
    x = m.group("x")
    if not x or x in ("windows", "bilgisayar", "bilgisayarın", "pc", "sistem"):
        commands.open_shell("ms-settings:")
        return _say("ayar", "Ayarları açtım.")
    for c in apps._candidates(x):
        if c in commands.SETTINGS:
            commands.open_shell(commands.SETTINGS[c])
            return _say("ayar", f"{c.capitalize()} ayarlarını açtım.")
    return None


def _ekran_goruntusu(_: str) -> RouterReply:
    from jarvis.modules import commands

    p = commands.screenshot()
    if not p:
        return _say("ekran", "Ekran görüntüsü alamadım.")
    return _say("ekran", "Ekran görüntüsünü aldım, Resimler'deki Ekran Görüntüleri klasöründe.", f"Kaydedildi: {p}")


def _masaustu(_: str) -> RouterReply:
    from jarvis.modules import commands

    commands.show_desktop()
    return _say("masaustu", "Tamam.")


def _unit(i: int = 0) -> str:
    return rf"(?P<u{i or ''}>saniye|dakika|dk|saat)"


_ZAMAN = re.compile(rf"^{_n()} {_unit()}( sonra)? (beni |bana )?(uyar|hatırlat|haber ver|söyle|uyandır)( bana| beni)?$"
                    rf"|^{_n(2)} {_unit(2)} sonra (bana )?(?P<what>.+?) (hatırlat|söyle)$"
                    rf"|^{_n(3)} {_unit(3)}(lık|lik)? (zamanlayıcı|sayaç|alarm|geri sayım)( kur| başlat| ayarla)?$"
                    rf"|^(zamanlayıcı|sayaç|alarm|geri sayım) (kur |başlat )?{_n(4)} {_unit(4)}$")
_SAAT_HATIRLAT = re.compile(r"^((?P<day0>yarın|bugün) )?saat (?P<h>\d{1,2})( (?P<m>\d{2}))?( ?(de|da|te|ta))? "
                            r"((?P<day>yarın|bugün) )?(bana |beni )?((?P<what>.+?) )?"
                            r"(hatırlat|uyar|haber ver)$")


def _zaman(t: str) -> RouterReply | None:
    from jarvis.modules import commands

    g = _ZAMAN.match(t).groupdict()
    raw = next(g[k] for k in ("n", "n2", "n3", "n4") if g[k])
    unit = next(g[k] for k in ("u", "u2", "u3", "u4") if g[k])
    n = float(raw) if raw.isdigit() else _SAYI[raw]
    sec = int(n * {"saniye": 1, "dakika": 60, "dk": 60, "saat": 3600}[unit])
    if not 5 <= sec <= 24 * 3600:
        return None
    what = (g.get("what") or "").strip()
    unit_s = "dakika" if unit == "dk" else unit
    amount = ("yarım" if n == 0.5 else "çeyrek" if n == 0.25 else str(int(n)))
    text = f"Hatırlatma: {what}." if what else f"{amount} {unit_s} doldu."
    at = commands.add_timer(sec, text, from_phone=_original["phone"])
    tail = f" {what} için" if what else ""
    return _say("zamanlayici", f"Tamam, {amount} {unit_s} sonra{tail} haber vereceğim.",
                f"⏱ {at:%H:%M:%S}: {text}")


def _saat_hatirlat(t: str) -> RouterReply | None:
    from jarvis.modules import commands

    m = _SAAT_HATIRLAT.match(t)
    h, mi = int(m.group("h")), int(m.group("m") or 0)
    if h > 23 or mi > 59:
        return None
    now = datetime.now()
    at = now.replace(hour=h, minute=mi, second=0, microsecond=0)
    day = m.group("day0") or m.group("day")
    if day == "yarın":
        at += timedelta(days=1)
    elif at <= now:
        if day == "bugün":
            return _say("zamanlayici", f"Saat {h:02d}:{mi:02d} bugün geçti.")
        at += timedelta(days=1)
    what = (m.group("what") or "").strip()
    commands.add_timer(int((at - now).total_seconds()), f"Hatırlatma: {what}." if what else f"Saat {h:02d}:{mi:02d} oldu.",
                       from_phone=_original["phone"])
    when = "yarın " if at.date() > now.date() else ""
    return _say("zamanlayici", f"Tamam, {when}saat {h:02d}:{mi:02d} civarı{' ' + what + ' için' if what else ''} haber vereceğim.")


def _zaman_durum(_: str) -> RouterReply:
    from jarvis.modules import commands

    ts = commands.timers()
    if not ts:
        return _say("zamanlayici", "Kurulu zamanlayıcı yok.")
    left = []
    for i in ts:
        s = int((i["at"] - datetime.now()).total_seconds())
        left.append(f"{s // 60} dakika {s % 60} saniye" if s >= 60 else f"{s} saniye")
    return _say("zamanlayici", "Kalan: " + ", ".join(left) + ".",
                "\n".join(f"{i['at']:%H:%M:%S}: {i['text']}" for i in ts))


def _zaman_iptal(_: str) -> RouterReply:
    from jarvis.modules import commands

    n = commands.cancel_timers()
    return _say("zamanlayici", f"{n} zamanlayıcıyı iptal ettim." if n else "Kurulu zamanlayıcı yoktu.")


_HAVA = re.compile(r"^((bugün|yarın|bu akşam|dışarıda) )?hava( durumu)?( nasıl( olacak)?( mı)?| ne durumda| kaç derece)?$"
                   r"|^(bugün |yarın |bu akşam )?(yağmur yağacak mı|kar yağacak mı|yağmur yağar mı|kar yağar mı|"
                   r"şemsiye (almalı mıyım|lazım mı|alayım mı)|(hava )?soğuk mu|sıcak mı)$"
                   r"|^((bugün|yarın|bu akşam) )?(dışarısı|dışarıda|dışarı) (kaç derece|soğuk mu|sıcak mı)$|^kaç derece$")


def _hava(t: str) -> RouterReply:
    from jarvis.modules import commands

    try:
        return _say("hava", commands.weather(1 if t.startswith("yarın") else 0))
    except Exception:  # noqa: BLE001
        return _say("hava", "Hava durumuna şu an ulaşamadım.")


# Hedef: "yan monitöre", "ön ekranıma" ya da çıplak "önüme"/"karşıma" (= ana monitör; 16 Ara: "önüme Chrome
# diğer monitöre Cloud aç" ayrışmıyordu). Tek yakalama grubu: bölünce [metin, hedef, metin, hedef, ...].
_BARE_MON = ("önüme", "karşıma")
_MON = (r"(?:(?:ana|yan|ön|birinci|ikinci|1|2|sol|sağ|sağdaki|soldaki|önümdeki|öndeki|öbür|diğer|öteki) "
        r"(?:monitör|ekran)(?:ım|üm|ın|ün)?(?:e|a|de|da|ye|ya)|" + "|".join(_BARE_MON) + ")")
_VERB = r"(aç|taşı|al|at|koy|yerleştir|gönder|geçir|getir)"
_YERLESIM = re.compile(rf"\b{_MON}\b.* {_VERB}$")
_MON_SPLIT = re.compile(rf"\b({_MON})\b")
_CLAUSE = re.compile(rf"(.+?) {_VERB}(?= |$)")
_BAGLAC = re.compile(r"^(ve|da|de|sonra|bir de|ayrıca) |( ve| da| de)$")


def _pairs(clause: str) -> list[tuple[str, str]] | None:
    """Bir cümlecik ("spotifyı yan monitöre", "ön monitörüme de chrome", "1 monitöre chromeu yan monitöre
    spotifyı") → [(monitör sözcüğü, uygulama)]."""
    parts = _MON_SPLIT.split(clause)   # [önce, hedef, sonra, hedef, ...]
    mons = ["ana" if p in _BARE_MON else p.split()[0] for p in parts[1::2]]
    texts = parts[0::2]
    clean = [_BAGLAC.sub("", x.strip()).strip() for x in texts]
    clean = [_BAGLAC.sub("", x).strip() for x in clean]
    if len(mons) == 1:
        app = " ".join(x for x in clean if x)
        return [(mons[0], app)] if app else None
    if clean[0] and not clean[-1]:     # "Spotify'ı yan monitöre, Chrome'u ana monitöre"
        return list(zip(mons, clean[:-1]))
    if not clean[0]:                    # "yan monitöre Spotify'ı, ana monitöre Chrome'u"
        return list(zip(mons, clean[1:]))
    return None


def _yerlesim(t: str) -> RouterReply | None:
    """"1. monitöre Chrome'u, yan monitöre Spotify'ı aç", "Claude'u yan monitöre taşı, ön monitörüme de Chrome aç"."""
    from jarvis.modules import commands

    pairs: list[tuple[str, str]] = []
    targets = _MON_SPLIT.findall(t)
    if len(targets) == 1 and targets[0] in _BARE_MON and _ONE_GETIR.match(t):
        return None  # "Chrome'u önüme getir" → one_getir (tek monitörde de öne getirir)
    for m in _CLAUSE.finditer(t):
        clause = m.group(1).strip()
        if not _MON_SPLIT.search(clause):
            return None
        p = _pairs(clause)
        if not p:
            return None
        pairs += p
    if not pairs or any(not a or len(a.split()) > 4 for _m, a in pairs):
        return None
    done, missing = [], []
    for mword, app in pairs:
        key = commands.monitor_key(mword)
        if key is None:
            return _say("yerlesim", "Tek monitör görüyorum, taşıyacak yer yok.")
        name, where = commands.place(app, key) or (None, None)
        (done.append(f"{name} {where} monitörde") if name else missing.append(app))
    msg = (", ".join(done) + ".") if done else ""
    if missing:
        msg += f" {', '.join(missing)} bulamadım."
    return _say("yerlesim", msg.strip())


_ONE_GETIR = re.compile(r"^(?P<x>.{2,30}?) (önüme|öne|ön plana|buraya) (getir|getirir|al|getirsene)$"
                        r"|^(?P<y>.{2,30}?)(nin|nın|nun|nün|in|ın|un|ün) (monitörünü|ekranını) değiştir$")


def _one_getir(t: str) -> RouterReply | None:
    from jarvis.modules import commands

    m = _ONE_GETIR.match(t)
    x, key = (m.group("x"), "ana") if m.group("x") else (m.group("y"), "diğer")
    if commands.monitor_key("yan") is None:  # tek monitör: sadece öne getir
        name = commands.bring_existing(x)
        return _say("yerlesim", f"{name} önde.") if name else None
    r = commands.place(x, key)
    return _say("yerlesim", f"{r[0]} {r[1]} monitörde.") if r else None


_YENI_PENCERE = re.compile(r"^yeni (?P<x>.{2,30}?) (penceresi|sekmesi) (aç|başlat)$|^(?P<y>.{2,30}?) yeni pencere(de)? aç$")


def _yeni_pencere(t: str) -> RouterReply | None:
    from jarvis.agent import apps

    m = _YENI_PENCERE.match(t)
    name = apps.open_app(m.group("x") or m.group("y"))
    return _say("uygulama", f"Yeni pencere açtım: {name}.") if name else None


INTENTS: list[tuple[str, re.Pattern, Callable[[str], RouterReply | None]]] = [
    ("yeni_konu", re.compile(r"^(yeni (konu|sohbet)|konuyu değiştir(elim)?|baştan başla(yalım)?)$"), _reset),
    ("saat", re.compile(r"^(saat kaç|saat ne|saati söyle)( oldu)?$"), _time),
    ("tarih", re.compile(r"^(bugün )?(ayın kaçı|günlerden ne|tarih ne|bugünün tarihi|hangi gündeyiz)$"), _date),
    ("ping", re.compile(r"^(orada mısın|burada mısın|uyanık mısın|ping|test)$"), _ping),
    ("yardim", re.compile(r"^(yardım|neler yapabilirsin|ne yapabilirsin|komutlar)$"), _help),
    ("odev_ac", re.compile(r"^(ödev(ler)?imi|ödevleri|ödev sayfalarını)( (pcde|pc de|bilgisayarda))? aç$"), _odev_ac),
    ("odev", re.compile(r"\b(ödevim var mı|ödevlerim|ödev var mı|kaç (testim|ödevim) var|teslim tarihleri|testlerim|ödev durumum|"
                        r"hangi ödevler(im)? var|ödevler ne durumda|bekleyen (ödev|iş)ler(im)?|yaklaşan teslimler)\b"),
     lambda t: None if _BASKA_IS.search(t) else _odev(t)),
    ("devamsizlik", re.compile(r"\b(devamsızlığım|devamsızlıklarım|devamsızlık durumum|devamsızlık hakkım|"
                               r"devamsızlık(ım)? ne durumda|kaç saat devamsızlığım var)\b"),
     lambda t: None if _BASKA_IS.search(t) else _devamsizlik(t)),
    ("not", re.compile(r"\b(notlarım|notum geldi mi|yeni not var mı|notlar(ım)? ne durumda)\b"),
     lambda t: None if _BASKA_IS.search(t) else _notlar(t)),
    ("takvim", _TAKVIM, _takvim),
    ("ozet", re.compile(r"^(sabah özeti|günün özeti|bugünün özeti|özet ver|özet geç|bana (bir )?özet (ver|geç)|"
                        r"günü özetle|günümü özetle|günüm nasıl)$"
                        r"|^günaydın( (özet(leri|i)?( ver| geç)?|özetle|bugün ne var|neler var))?$"), _ozet),
    ("selam", re.compile(r"^(selam|selamlar|merhaba|salam|hey|selamün aleyküm|selamun aleykum)?"
                         r"( ?(nasılsın|naber|ne haber|iyi misin))?$"), _selam),
    ("tesekkur", re.compile(r"^(çok )?(teşekkürler|teşekkür ederim|sağ ol|sağol|eyvallah)( jarvis)?$"), _tesekkur),
    ("iyi_geceler", re.compile(r"^iyi geceler$"), _iyi_geceler),
    ("ekran_kapat", _EKRAN_KAPAT, _ekran_kapat),
    ("pc_guc", _PC_GUC, _pc_guc),
    ("onay", _ONAY, _onay),
    ("iptal", _IPTAL, _iptal),
    ("guzin_acil", _ACIL, _acil),
    ("konu", _KONU, _konu),
    ("konu_sec", _KONU_SEC, _konu_sec),
    ("konu_liste", re.compile(r"^(onaylanan|onayladığım|sıradaki|bekleyen) (neden )?konular(ım)?( neler| hangileri)?$"),
     _onayli_konular),
    ("konu_geri", re.compile(r"^(son )?(konu )?onayı(nı)? geri al$|^son konuyu (geri al|iptal et)$"), _konu_geri),
    ("uretim_durum", re.compile(r"^((video )?üretim(i)? (ne durumda|durumu|nerede)|video (hazır mı|üretiliyor mu)|"
                                r"yeni video (hazır mı|ne durumda))$"), _uretim_durum),
    ("uretim_baslat", re.compile(r"^((video )?üretimi başlat|sıradaki videoyu (yap|üret|başlat)|videoyu üret)$"),
     _uretim_baslat),
    ("uretim_tekrar", re.compile(r"^((video )?üretimi tekrar dene|videoyu tekrar dene)$"), _uretim_tekrar),
    ("paylasim_iptal", re.compile(r"^((video )?paylaşım(ı)? (iptal et|durdur|yapma)|videoyu paylaşma|paylaşma|"
                                  r"paylaşımdan vazgeç(tim)?|paylaşımı iptal)$"), _paylasim_iptal),
    ("paylasim_durum", re.compile(r"^((video )?paylaşım(ı)? (ne durumda|durumu)|video paylaşıldı mı|"
                                  r"(video|videolar) ne zaman paylaşılacak)$"), _paylasim_durum),
    ("paylasim_tekrar", re.compile(r"^(paylaşımı tekrar dene|videoyu tekrar paylaş)$"), _paylasim_tekrar),
    ("mod", _MOD, _mod),
    ("video_stat", _VIDEO_STAT, _video_stat),
    ("oylar", _OYLAR, _oylar),
    ("yerlesim", _YERLESIM, _yerlesim),
    ("one_getir", _ONE_GETIR, _one_getir),
    ("yeni_pencere", _YENI_PENCERE, _yeni_pencere),
    ("youtube", _YOUTUBE, _youtube),
    ("isik", _ISIK, _isik),
    ("ses", _SES, _ses),
    ("hava", _HAVA, _hava),
    ("zamanlayici", _ZAMAN, _zaman),
    ("saat_hatirlat", _SAAT_HATIRLAT, _saat_hatirlat),
    ("zaman_durum", re.compile(r"^(zamanlayıcı|sayaç|hatırlatma)(lar)?( ne durumda| kaç dakika kaldı)?$"
                               r"|^(ne kadar|kaç dakika) kaldı$"), _zaman_durum),
    ("zaman_iptal", re.compile(r"^(zamanlayıcı|zamanlayıcıyı|zamanlayıcıları|sayacı|alarmı|hatırlatmayı|hatırlatmaları) "
                               r"(iptal et|kapat|sil|durdur)$"), _zaman_iptal),
    ("ekran_goruntusu", re.compile(r"^(ekran görüntüsü|ekran resmi|screenshot|ekranın (görüntüsünü|fotoğrafını|resmini))"
                                   r"( al| çek)?$"), _ekran_goruntusu),
    ("masaustu", re.compile(r"^(masaüstünü göster|masaüstüne (dön|git|geç)|(her şeyi|tüm pencereleri|pencereleri) "
                            r"(küçült|indir|gizle))$"), _masaustu),
    ("oyunlar", _OYUNLAR, _oyunlar),
    ("ara", _ARA, _ara),
    ("ayar", _AYAR, _ayar),
    *[(f"muzik_{k}", p, _music(k)) for k, p in _MUSIC.items()],
    ("kontrol", re.compile(r"^(kendini (kontrol et|bir kontrol et|test et)|sistem(in)? durumu( ne)?|her şey yolunda mı|"
                           r"sağlık (kontrolü|durumu)|öz kontrol)$"), _kontrol),
    ("ajan_goster", _GOSTER, _goster),
    ("ajan_dur", re.compile(r"^(dur|durdur|dur dur|yeter|bırak|görevi (durdur|bırak|iptal et))$"), _ajan_dur),
    ("ajan_durum", re.compile(r"^(görev|ajan|bilgisayar görevi) (ne durumda|durumu|bitti mi)$|^ne yapıyorsun$"),
     _ajan_durum),
    ("ajan", _AJAN, _ajan),
    ("oyna", _OYNA, _oyna),
    ("git", _GIT, _git),
    ("uygulama_kapat", _APP_KAPAT, _app_kapat),
]


# ── Söyleyiş varyantları (16 Ara, test raporu: 30 söyleyiş yerelde yapılabilecekken Claude'a gidiyordu) ──
# Cümle olduğu gibi hiçbir kalıba uymazsa sadeleştirilmiş biçimleri denenir; çalışan cümleler etkilenmez.
_ONES = {"bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9}
_TENS = {"on": 10, "yirmi": 20, "otuz": 30, "kırk": 40, "elli": 50, "altmış": 60, "yetmiş": 70, "seksen": 80,
         "doksan": 90}
_NUMWORD = re.compile(r"\b(?:(?P<t>on|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan|yüz(?!de\b))"
                      r"(?: (?P<o>iki|üç|dört|beş|altı|yedi|sekiz|dokuz|bir)\b)?|(?P<o2>iki|üç|dört|beş|altı|yedi|sekiz|dokuz))"
                      r"(?P<suf>a|e|ya|ye|da|de|ta|te)?\b")
_POLITE = [
    (r"\b(lütfen|acaba|bi zahmet|rica etsem)\b", ""),
    (r"\b(bi tık|bir tık|azıcık|biraz daha|bir az)\b", "biraz"),
    (r"\b(yarım saat)\b", "30 dakika"), (r"\b(çeyrek saat)\b", "15 dakika"),
    (r"\bbir buçuk saat\b", "90 dakika"), (r"\b(\d+) 5 saat\b", lambda m: f"{int(m.group(1)) * 60 + 30} dakika"),
    (r"\b(\d+) buçuk saat\b", lambda m: f"{int(m.group(1)) * 60 + 30} dakika"),
    (r"^ses (aç|kapat|kıs|yükselt|artır|azalt|düşür)$", r"sesi \1"),
    (r"\bses seviyesini\b", "sesi"), (r"\bmüzik sesini\b", "müziğin sesini"),
    (r"\b(\w+?)(abilir|ebilir) misin$", r"\1"), (r"\beder misin$", "et"),
]
_ASK = re.compile(r"^(?P<pre>.*\b)(?P<v>\w+?)(?P<suf>ar|er|ır|ir|ur|ür|r) (mısın|misin|musun|müsün)$")


def _words_to_digits(t: str) -> str:
    def sub(m: re.Match) -> str:
        if m.group("o2"):
            n = _ONES[m.group("o2")]
        else:
            n = 100 if m.group("t") == "yüz" else _TENS[m.group("t")]
            n += _ONES.get(m.group("o") or "", 0)
        return f"{n}{m.group('suf') or ''}"
    t = _NUMWORD.sub(sub, t)
    return re.sub(r"\bbir (saniye|dakika|saat)\b", r"1 \1", t)


def _variants(t: str) -> list[str]:
    """Kibar biçim, yazıyla sayı, süre ifadeleri sadeleştirilmiş biçimler (asıl cümleden farklı olanlar)."""
    base = t
    for pat, rep_ in _POLITE:
        base = re.sub(pat, rep_, base)
    base = re.sub(r"\s+", " ", _words_to_digits(base)).strip()
    out = [base]
    m = _ASK.match(base)
    if m:  # "açar mısın" → "aç"; "kilitler misin" → "kilitle"
        pre, v, suf = m.group("pre"), m.group("v"), m.group("suf")
        out = [pre + v, pre + v + suf[:-1]] if len(suf) == 2 else [pre + v]
    return [v.strip() for v in dict.fromkeys(out) if v.strip() and v.strip() != t]


# Birleşik komut: "ışığı aç, sonra müziği çal" → parçalar ayrı ayrı (hepsi yerelde eşleşirse)
_THEN = re.compile(r"\s*(?:,|\bve\b)\s*(?:sonra|ardından)(?: da| de)?\s+|\s*,?\s*\bsonra da\s+", re.I)


def route(text: str, phone: bool = False) -> RouterReply | None:
    parts = [p for p in _THEN.split(text) if p.strip()]
    if len(parts) > 1:
        replies = [_route_one(p, phone) for p in parts]
        if all(replies):
            r0 = replies[0]
            urls = [u for r in replies for u in (r.urls or [])] or None
            return RouterReply(r0.intent, " ".join(r.speak for r in replies), "\n".join(r.display for r in replies),
                               next((r.action for r in replies if r.action), None), urls)
    return _route_one(text, phone)


def _route_one(text: str, phone: bool = False) -> RouterReply | None:
    _ctx.set({"phone": phone, "text": re.sub(r"^\s*(hey )?jarvis[,:]?\s*", "", text, flags=re.I).strip()})
    t = normalize(text)
    # Hitap kelimesi komutun parçası değil: "jarvis saat kaç", "orada mısın jarvis"
    t = re.sub(r"^(hey )?jarvis\s*|\s*jarvis$", "", t).strip()
    t = re.sub(r"\s+jarvis\s+", " ", t)  # "günaydın jarvis özetleri ver"
    if not t:
        return _say("ping", "Buradayım Deniz.") if normalize(text) else _say("bos", "Bir şey yazmadın.")
    if not _ANSWER.match(t):
        from jarvis.router import pending

        pending.clear()  # "bilgisayarı kapat" → "saat kaç" → "evet" artık kapatmaz
    reply = _match(t)
    if reply is None:
        for v in _variants(t):
            reply = _match(v)
            if reply is not None:
                break
    if reply is None and len(t.split()) >= 2:
        # Ajan görev üzerindeyken kalıba uymayan cümle bir düzeltmedir: göreve eklenir (Skydive raporu B2)
        from jarvis.agent import core as agent

        if agent.running() and agent.add_note(_original["text"] or text):
            return _say("ajan", "Tamam, göreve ekledim.")
    return reply


def _match(t: str) -> RouterReply | None:
    for _name, pattern, handler in INTENTS:
        if pattern.search(t):
            reply = handler(t)
            if reply is not None:
                return reply
    return None
