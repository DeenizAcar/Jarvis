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


# "Jarvis"in Whisper'dan çıkan yazımları (wake.py de bunu kullanır). "r" zorunlu: "ceviz" hitap sayılmasın.
NAME = r"(?:(?:[jcçgy]|ch|dj)[aeı]r[vw][iı][sz](?:c?i[ğg]im|cim)?|jar vis|jav[iı]s|ciarvis|jarvas|jarves)"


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
        "- Gecikmeli komut: \"5 dakika sonra ışığı kapat\", \"saat 23'te bilgisayarı kapat\", \"ışığı aç, yarım saat sonra kapat\"; "
        "\"ışığı kapatmayı iptal et\"\n"
        "- \"aklında tut: arabayı B2'ye park ettim\", \"aklında ne var\", \"araba notunu sil\"\n"
        "- \"panoda ne var\", \"panoyu özetle / çevir / düzelt / açıkla\"\n"
        "- \"bilgisayar ne durumda\", \"en çok ram ne yiyor\"; \"misafir var\" / \"misafir gitti\"\n"
        "- Ders: \"Java dersini kaydet\", \"dersi bitir\" (özet ve yapılacaklar gelir), \"dersin özeti\"\n"
        "- Belgelerin: \"notlarımda kalıtım ne demek\", \"kalıtım hangi slaytta\", \"o sayfayı aç\"; \"beni kalıtımdan sına\"\n"
        "- \"Unity 6 takip et\", \"takip ettiklerim\": yeni bir şey çıkınca haber veririm\n"
        "- \"indirilenleri düzenle\" (önce listeyi gösterir), \"indirilenleri geri al\", \"aynı dosyaları bul\"\n"
        "- \"kendini göster\": bir dakikada kendimi tanıtırım (yanındakine göstermek için)\n"
        "- \"kamerayı aç\": açık kalır, arka arkaya sorarsın; avucunu gösterince susarım; \"kamerayı kapat\"\n"
        "- \"Ultron moduna geç\", \"Jarvis'e dön\"; \"kendine şu özelliği ekle: …\"\n"
        "- \"hava nasıl\", \"yarın yağmur yağacak mı\"\n"
        "- Bilgisayarda çok adımlı işler: \"bilgisayarda …\" (ekranı görerek yapar; \"dur\" deyince durur)\n"
        "- Spotify (PC'de): \"omagad listemi çal\", \"<sanatçı ya da şarkı> çal\", \"müziği durdur\", \"sonraki şarkı\", "
        "\"sesi yüzde 40 yap\", \"ne çalıyor\"\n"
        "- Modlar: \"oyun modu\", \"iyi geceler\" (sessiz profil), \"günaydın\", \"güzin film\", \"güzin oyun\"\n"
        "- \"neden konuları\": Neden? serisi için konu adayları; \"üçüncüyü yap\" onaylar ve videoyu ürettirir\n"
        "- \"üretim ne durumda\", \"sıradaki videoyu yap\", \"üretimi tekrar dene\": video üretimi\n"
        "- \"paylaşımı iptal et\", \"paylaşım ne durumda\", \"paylaşımı tekrar dene\": video paylaşımı\n"
        "- \"son videom kaç izlendi\", \"oylar ne durumda\": YouTube kanalları (bağlanınca)\n\n"
        "Yakında: TikTok istatistikleri."
    )
    return _say("yardim", "Ödevlerini, notlarını ve takvimini söylerim; ışığı, sesi, müziği, oyunları, siteleri ve "
                          "uygulamaları açıp kapatırım, hatırlatma kurarım, dersini kaydedip özetlerim, notlarından cevap veririm; bilgisayarda "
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
_BASKA_IS = re.compile(r"\b(hakkında|ile ilgili|nerede|nasıl|yaz|yazar mısın|gönder|mail|e posta|eposta|mesaj|özetle|çevir|anlat|"
                       r"diye|yüzünden|bilmiyorum|sorma|silinir|bitince|bitsin|iyi değil|kötü|berbat)\b")
# Anlatım cümlesi ("dün ödevlerimi yaptım", "youtube çok yavaş açılıyor"): komut ya da veri sorusu değil
_ANLATI = re.compile(r"\b(?!(?:şimdi|hadi|kendi|yedi|kedi|saati|kaldı|gereken|erken|test\w*|not\w*)\b)\w{2,}"
                     r"(?:(?:[dt][ıiuü])(?:m|n|k|lar|ler)?|yor(?:um|sun|uz|lar)?|[ıiuü]nca|[ıiuü]nce|ken|m[ıiuü]ş(?:ım|im|um|üm)?)"
                     r"\b(?! m[ıiuü]\b)")


def _veri_sorusu(t: str) -> bool:
    return not _BASKA_IS.search(t) and not _ANLATI.search(re.sub(r"\b(merak ediyorum|öğrenmek istiyorum|bakıyorum)\b", "", t))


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
_GUN = r"bugün(kü)?|bu akşam|yarın(ki)?|öbür gün|yarından sonra|bu hafta(ki)?|hafta ?sonu|haftaya|gelecek hafta|" \
       + "|".join(_GUN_ADLARI)
_TAKVIM = re.compile(
    rf"^({_GUN})( günü)?( için)? "
    r"(ne var|neler var|ne yapıyorum|(programım|planım)( ne| nasıl)?|etkinliklerim|takvimim(de ne var)?|"
    r"(bir şey|etkinlik|program|plan|toplantı)(im|ım|m)? var mı|(bir şeyim|etkinliğim) var mı)( acaba)?$"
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
    elif t.startswith(("bugün", "bu akşam")):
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
    rf"|^({_PC_ADI} )?(?P<b>uyut|uyutur musun|uyku moduna (al|geç|geçir|geçsin)|uykuya al|uyusun)$"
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
    # Claude'un komuta çevirdiği güç isteği her zaman sorulur: cümle Deniz'in ağzından böyle çıkmadı
    from jarvis.modules import ultron

    if (action in load_config().pc.confirm or _original["model"]) and not ultron.aktif() and not _original["onayli"]:
        pc.set_pending(action)
        return _say("pc_guc_onay", _GUC_SORU[action] + " Emin misin?")
    return _do_power(action)


_ONAY = re.compile(r"^(evet|evet evet|evet lütfen|evet eminim|eminim|olur|aynen|tabii|onayla|onaylıyorum|"
                   r"(evet|tamam|olur) (?P<v>kapat|uyut|kilitle|yap|başlat|aç))$")
_IPTAL = re.compile(r"^(hayır|hayır hayır|yok|yok hayır|iptal|iptal et|vazgeç|vazgeçtim|boş ?ver|kapatma|uyutma|kilitleme|yapma|"
                    r"gerek yok|kapatmayı iptal et|(hayır|yok) (kapatma|uyutma|kilitleme|yapma|vazgeç|vazgeçtim|iptal|iptal et|istemiyorum|gerek yok))$")
_DUR = re.compile(r"^((tamam|ya|hayır|hop|hey|yeter) )?(dur|durdur|dursana|yeter|bırak)( (artık|şunu|bunu|ya|lütfen|hemen|dur|bir dakika|bi dakika))*$"
                  r"|^görevi (durdur|bırak|iptal et)$")
_BELIRSIZ = re.compile(r"^(tamam|tamamdır|peki|ok|okey)$")
# Bunlar bekleyen soruyu düşürmez (cevaptır); başka her cümle düşürür
_ANSWER = re.compile("|".join(p.pattern.replace("?P<v>", "") for p in (_ONAY, _IPTAL, _DUR, _BELIRSIZ)))
_FIIL_EYLEM = {"kapat": "kapat", "uyut": "uyut", "kilitle": "kilitle", "başlat": "yeniden_baslat"}


def _onay(t: str) -> RouterReply | None:
    from jarvis.agent import core as agent
    from jarvis.router import pending

    verb = _ONAY.match(t).group("v")
    p = pending.take()  # tek bekleyen soru; başka cümle gelince route() onu düşürür
    if agent.pending_confirm():  # bilgisayar ajanı riskli adım için onay bekliyor
        if p:  # iki soru üst üste: "evet"in hangisine olduğu belli değil → ikisini de yapma
            return _say("ajan", "İki soru birden bekliyordu; diğerini düşürdüm. Ekrandaki adım için tekrar evet ya da hayır de.")
        if verb in ("uyut", "kilitle"):
            return _say("ajan", "Onu sormamıştım. Ekrandaki adım için evet ya da hayır de.")
        return _say("ajan", agent.answer_confirm(None, True))
    if not p:
        return None  # bekleyen soru yoksa "evet" Claude'a gider
    if p["kind"] == "power":
        action = p["data"]["action"]
        if verb and verb != "yap" and _FIIL_EYLEM.get(verb) != action:  # "kapatayım mı?" → "evet uyut" kapatmasın
            return _say("pc_guc", f"Sorum şuydu: {_GUC_SORU[action]} Farklı bir şey söyledin, hiçbirini yapmadım.")
        return _do_power(action)
    if p["kind"] == "close_app":
        if verb not in (None, "kapat", "yap"):
            return _say("uygulama", "Pencereleri kapatmayı sormuştum; farklı bir şey söyledin, dokunmadım.")
        from jarvis.agent import apps

        r = apps.close_app(p["data"]["name"])
        return _say("uygulama", r.soz() if r else "Kapatılacak pencere kalmamış.")
    if p["kind"] == "not_sil":
        if verb not in (None, "yap"):
            return _say("akil", "Notu silmeyi sormuştum; farklı bir şey söyledin, silmedim.")
        from jarvis.modules import kisisel

        return _say("akil", "Sildim." if kisisel.sil(p["data"]["metin"]) else "O not zaten yok.")
    if p["kind"] == "agent_task":
        if verb not in (None, "yap", "başlat", "aç"):
            return _say("ajan", "Ekrandaki görevi sormuştum; farklı bir şey söyledin, başlamadım.")
        return _say("ajan", agent.start(p["data"]["task"], from_phone=p["data"].get("phone", False)))
    if p["kind"] == "zamanli":
        if verb not in (None, "yap", "kapat", "başlat"):
            return _say("gecikmeli", "Komutu kurmayı sormuştum; farklı bir şey söyledin, kurmadım.")
        from jarvis.router import zamanli

        return zamanli.evet(p["data"])
    if p["kind"] == "benzer":
        from jarvis.router import benzer

        return benzer.evet(p["data"])
    for e in ekler():
        if p["kind"] in e.EVET:
            return e.EVET[p["kind"]](p["data"])
    return None


def _iptal(_: str) -> RouterReply | None:
    """Bekleyen NE VARSA durdurur: ajan, soru, geri sayan kapatma. (Eskiden ajan çalışırken "iptal" ajanı durdurup
    güç sorusunu bırakıyordu; sonraki "evet" bilgisayarı kapatıyordu.)"""
    from jarvis.agent import core as agent
    from jarvis.modules import pc
    from jarvis.router import pending

    said, intent = [], "pc_guc"
    p = pending.take()
    if agent.pending_confirm():
        said, intent = [agent.answer_confirm(None, False)], "ajan"
    elif agent.running():
        agent.stop()
        said, intent = ["Görevi durdurdum."], "ajan"
    if pc.cancel_shutdown():
        said.append("Kapatmayı iptal ettim.")
    if p and not said:
        said, intent = ["Tamam, vazgeçtim."], {"agent_task": "ajan", "not_sil": "akil"}.get(p["kind"], "pc_guc")
    if said:
        return _say(intent, " ".join(said))
    from jarvis.modules import publish  # bekleyen paylaşım varsa çıplak "iptal" de onu durdurur

    if publish.pending():
        return _say("paylasim_iptal", publish.cancel()[1])
    return None


def _dur(t: str) -> RouterReply | None:
    from jarvis.agent import core as agent
    from jarvis.router import pending

    from jarvis.modules import gosteri, kisayol, kurul

    if kurul.dur():
        return _say("kurul", "Kurulu durdurdum.")
    kaydi = kisayol.kaydir_dur()
    if gosteri.dur():
        return _say("gosteri", "Tamam, bitirdim.")
    if agent.running():
        pending.clear()
        agent.stop()
        return _say("ajan", "Durdum.")
    return _say("kaydir", "Durdum.") if kaydi else _iptal(t)


def _belirsiz(_: str) -> RouterReply | None:
    """Çıplak "tamam" onay sayılmaz ama soruyu da düşürmez."""
    from jarvis.agent import core as agent
    from jarvis.router import pending

    if agent.pending_confirm() or pending.peek():
        return _say("onay_sor", "Evet mi, hayır mı?")
    return _say("tamam", "Tamam.")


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
_YT_FIIL = r"(?:ara|arat|aç|bul|izle|oynat|(?:arar|açar) mısın|bulur musun|(?:aç|ara|bul)s[ae]n[ae]|açın)"
_YT_ANA = re.compile(r"^youtube(u|yu|a|ya)?( (aç|gir|git|başlat|açar mısın|açsana|açın|açalım|girsene|girer misin))?$|^youtubeda$")
_YOUTUBE = re.compile(rf"^youtube(da|dan|de|a|u|yu|ya)?( .+)?$|^.+ youtubedan? {_YT_FIIL}$")
_YT_ARAMA = re.compile(rf"^youtube(?:da|dan|de|a|u|yu|ya)? (?P<q>.+?) {_YT_FIIL}$|^(?P<q2>.+) youtubedan? {_YT_FIIL}$")
_YT_CIPLAK = re.compile(r"^youtube(?:da|de)? (?P<q>.+)$")  # "YouTube Dost Kayaoğlu": fiilsiz, kısa
_YT_CUMLE = re.compile(r"\b(çok|bozuk|yavaş|hızlı|bugün|var|yok|değil|diye|gibi|ama|bana|beni|sana|sence|premium|\w+t[ıi]rma|"
                       r"\w+m[ae]l[ıi]|m[ıiuü]|m[ıiuü]y[ıiuü]m|m[ıiuü]s[ıiuü]n)\b")


def _yt_query(t: str) -> str | None:
    """"" = ana sayfa, metin = arama, None = bu bir YouTube komutu değil ("youtube bozuk", "youtube'u açtım")."""
    if _YT_ANA.match(t):
        return ""
    m = _YT_ARAMA.match(t)
    if m:
        q = (m.group("q") or m.group("q2")).strip()
        return None if _YT_DEGIL.search(q) or len(q.split()) > 8 or re.search(r"\b(ve|aç|kapat)\b", q) else q
    m = _YT_CIPLAK.match(t)
    if not m or len(m.group("q").split()) > 5:
        return None
    q = m.group("q")
    return None if q in ("penceresine geç", "sekmesine geç") or _YT_DEGIL.search(q) or _YT_CUMLE.search(q) or _ANLATI.search(q) else q


def _youtube(t: str) -> RouterReply | None:
    from jarvis.modules import pc

    q = _yt_query(t)
    if q is None:
        return None
    if not q:
        ok = pc.open_url("https://www.youtube.com")
        return _say("youtube", "YouTube'u açtım." if ok else "YouTube'u açamadım.")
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


_CAL_DOLGU = re.compile(r"^((bana|ya|bi|hadi|şey|abi|lütfen|hemen|şimdi|artık) )+")
_CALGI = {"kapıyı", "kapı", "zili", "zil", "telefonumu", "telefonu", "telefon", "piyano", "gitar", "keman", "davul", "bağlama",
          "flüt", "ıslık", "islık", "ıslığı", "korna", "alarm", "saati", "saat", "bunu", "beni", "seni", "onu", "şunu"}


def _cal_query(q: str) -> str | None:
    """"bana duman" → "duman"; "zil", "yarın konserde gitar", "ışığı aç artık" müzik değil → None."""
    q = _CAL_DOLGU.sub("", q.strip())
    words = q.split()
    if not words or words[0] in _CALGI or words[-1] in _CALGI or re.search(r"\b(aç|kapat|ışığı|bilgisayarı)\b", q):
        return None
    return q


def _music(kind: str) -> Callable[[str], RouterReply | None]:
    """Spotify komutları. API bağlı değilse temel tuşlar klavyenin medya tuşlarıyla yapılır."""
    def handler(t: str) -> RouterReply | None:
        from jarvis.modules import pc, spotify

        m = _MUSIC[kind].match(t)
        api = spotify.configured()
        if kind in ("liste", "cal"):
            q = _cal_query(m.group("q")) if kind == "cal" else m.group("q").strip()
            if q is None:
                return None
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
            r = spotify.volume(int(n)) if n else spotify.volume(delta=20 if up else -20)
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
    "durdur": re.compile(r"^(müziği|şarkıyı|spotifyı|çalmayı) (durdur|duraklat|kapat|kes|sustur)$|^duraklat$"),
    "devam": re.compile(r"^(müziği|şarkıyı) (aç|başlat|devam ettir|oynat|çal)$|^spotifyı (devam ettir|oynat)$"
                        r"|^müziğe devam( et)?$"
                        r"|^(müzik|şarkı|bir şeyler) (aç|çal)$"),
    "sonraki": re.compile(r"^(sonraki|sıradaki) (şarkı|parça)(ya geç|yı aç)?$|^(bu )?(şarkıyı|parçayı|bunu) (geç|değiştir|atla)$"),
    "onceki": re.compile(r"^(bir )?önceki (şarkı|parça)(ya (dön|geç)|yı aç)?$"),
    # Sadece "müziğin/spotify'ın sesi": çıplak "sesi …" sistem sesi (16 Ara test raporu, hata 10)
    "ses": re.compile(r"^(müziğin|spotifyın|spotify|müzik) sesi(ni)? (yüzde )?(?P<n>\d{1,3})( yap| olsun)?$"
                      r"|^(müziğin|spotifyın|spotify|müzik) sesi(ni)? (?P<dir>aç|yükselt|artır|kıs|azalt|düşür)$"),
    "karistir": re.compile(r"^karıştır(mayı)?( (?P<s>aç|kapat))?$|^karışık çal$"),
    "ne": re.compile(r"^(şu an |şimdi )?(ne|hangi şarkı|hangi parça) çalıyor$|^(bu|çalan) şarkı(nın adı)? ne$|^(bu çalan ne|hangi şarkı bu|bu hangi şarkı)$"
                     r"|^spotifyda (çalan( şarkı)? ne|ne çalıyor)$"),
    "aktar": re.compile(r"^(müziği|şarkıyı|spotifyı) (?P<to>pcye|bilgisayara|telefona|telefonuma) (al|aktar|geçir|ver)$"),
    # "kapıyı çal", "telefonumu çal" müzik değil (16 Ara test raporu, hata 11)
    "cal": re.compile(rf"^(spotifyda |spotifydan )?(?P<q>.+?){_NEREDE} çal$"),
}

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


def _mod_adi(m: re.Match) -> str | None:
    from jarvis.modules import pc

    ad = (m.group("m") or m.group("m2")).strip().replace(" ", "_")
    # "güzin_film" → "guzin_film"; "film modu" → aynı adlı mod yoksa Güzin film (30 Kas: "bir aracım yok" demişti)
    return next((a for a in (ad, ad.translate(_ASCII), "guzin_" + ad.translate(_ASCII)) if a in pc.modes()), None)


def _mod(t: str) -> RouterReply | None:
    from jarvis.modules import pc

    name = _mod_adi(_MOD.match(t))
    if name is None:
        return None
    mode = pc.modes()[name]
    pc.run_mode_async(name)
    return _say("mod", mode.get("say") or f"{name.replace('_', ' ').capitalize()} modu açılıyor.")


# (isim, kalıp, işleyici). Sıra önemli: ilk eşleşen kazanır. Kalıplar normalize edilmiş
# metne uygulanır (küçük harf, kesme işareti ve noktalama yok). İşleyici None dönerse
# sıradaki kalıplara (en sonda Claude'a) geçilir.
# --- Bilgisayar ajanı (kuyruk 6b) ---
class _Original:
    """route() doldurur: ajana noktalama/URL bozulmadan gitsin; telefondan mı, Claude mu çevirdi. İstek başına (ContextVar):
    istekler asyncio.to_thread ile paralel koşuyor, modül genelindeki sözlük yarışıyordu (16 Ara, hata 4)."""

    def __getitem__(self, k: str):
        return _ctx.get().get(k, False)  # "onayli" yalnız vakti gelen gecikmeli komutta var


_ctx: ContextVar[dict] = ContextVar("route_ctx", default={"text": "", "phone": False, "model": False})
_original = _Original()
_GOREV_FIIL = (r"(?:aç|kapat|yaz|bul|tıkla|bas|seç|ara|oynat|durdur|indir|gir|git|yap|başlat|kaydet|kopyala|yapıştır|taşı|oluştur|"
               r"ekle|değiştir|düzenle|doldur|kur|güncelle|temizle|kaydır|oku|hesapla|sırala|filtrele|işaretle|izle|dinle|çal|gönder|"
               r"paylaş|yükle|çıkar|sürükle|büyüt|küçült|ayarla|hazırla|düzelt|sil|bak|göster|getir|topla|ayır|birleştir|yazdır|çevir|dön|geç|al|"
               r"özetle|incele|karşılaştır|listele|say|ver|et)")
# Emir kipiyle bitmeyen cümle görev değil: "bilgisayarda bir sorun var", "ekranda film var kapatma" fareyi alıyordu (23 Ara)
_AJAN = re.compile(rf"^(bilgisayarda|ekranda|pcde|pc de) (?P<task>.{{3,}} {_GOREV_FIIL})$"
                   rf"|^(?P<app>.{{2,40}}?) (aç|başlat) (ve )?(?P<rest>.{{2,}} {_GOREV_FIIL})$")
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
    if re.search(r"\b(yapma|açma|kapatma|elleme|dokunma|oynama|yazma|silme)\b", t):
        return None
    if m.group("app"):
        from jarvis.agent import apps

        # "X aç ve Y" ancak X gerçekten bir uygulama ya da site ise (yanlış eşleşmeyi Claude'a bırak)
        if not apps.resolve(m.group("app")) and not re.search(r"\b(com|net|org|tr|io)\b", t):
            return None
    task = _original["text"] or t
    from jarvis.modules import ultron

    if _original["model"] and not _original["phone"] and not ultron.aktif():
        # Claude'un çevirdiği ekran görevi, PC'de (sürekli dinleme) fareyi almadan önce sorulur
        from jarvis.router import pending

        pending.ask("agent_task", task=task, phone=False)
        return _say("ajan", f"Bunu ekranda yapayım mı: {task}?")
    return _say("ajan", agent.start(task, from_phone=_original["phone"]))


def _ajan_durum(t: str) -> RouterReply:
    from jarvis.agent import core as agent

    if t == "ne yapıyorsun" and not agent.running():
        return _say("selam", "Buradayım Deniz, bir şey istersen söyle.")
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
    from jarvis.modules import ultron

    if n[1] > 1 and not ultron.aktif() and not _original["onayli"]:  # "chrome kapat" bütün pencereleri onaysız kapatıyordu (16 Ara test raporu)
        pending.ask("close_app", name=name)
        return _say("uygulama", f"{n[1]} {n[0]} penceresi açık, hepsini kapatayım mı?")
    r = apps.close_app(name)
    return _say("uygulama", r.soz()) if r else None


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
            return _say("isik", smartthings.YOK if smartthings.cevrimdisi else "Işığın durumunu okuyamadım.")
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
    if not ok and smartthings.mesgul:
        return _say("isik", "Sen fareyi kullanırken ışığa dokunamadım. Bir daha söyle.")
    if not ok and smartthings.cevrimdisi:
        return _say("isik", smartthings.YOK)
    if not ok and real is not None and lv is not None:  # betik çalıştı ama seviye tutmadı: gerçeği söyle
        now = "kapalı" if real == 0 else f"yüzde {real}"
        return _say("isik", f"Işığı yüzde {lv} yapamadım, şu an {now}. Bir daha söylersen tekrar denerim.")
    if not ok:
        return _say("isik", "Işığı ayarlayamadım; SmartThings açılamadı ya da bilgisayar kilitli.")
    return _say("isik", "Işığı kapattım." if lv == 0 else "Işığı açtım." if lv == 100 else f"Işık yüzde {lv}.")


_SES = re.compile(r"^(bilgisayarın |pcnin |windowsun |windows |sistemin |sistem )?sesi(ni)? (?P<amt>biraz |az |çok |sonuna kadar |tamamen |tam )?"
                  r"(?P<op>aç|yükselt|artır|kıs|azalt|düşür|kapat)$"
                  r"|^(bilgisayarı |pcyi )?(?P<mute>sessize al|sesi sustur|sessizden çıkar|sesi geri aç)$"
                  r"|^(bilgisayarın |pcnin |windowsun |windows |sistemin |sistem )?sesi(ni)? (yüzde )?(?P<n>\d{1,3})( yap| olsun)?$")


def _spotify_sesi(m: re.Match) -> RouterReply:
    from jarvis.modules import pc, spotify

    op, amt = m.group("op"), (m.group("amt") or "").strip()
    up = op in ("aç", "yükselt", "artır")
    if up and pc.is_muted():  # "sessize al" dedikten sonra "sesi aç"
        pc.set_mute(False)
    if m.group("n"):
        r = spotify.volume(int(m.group("n")))
    elif op == "kapat" or amt in ("sonuna kadar", "tamamen", "tam"):
        r = spotify.volume(100 if up else 0)
    else:
        adim = {"biraz": 10, "az": 10, "çok": 30}.get(amt, 20)
        r = spotify.volume(delta=adim if up else -adim)
    if not r.ok and "açık değil" in r.text:
        return _say("ses", "Spotify açık değil, Windows sesine de dokunmadım. Onu istersen \"bilgisayarın sesini kıs\" de.")
    return _say("ses", r.text)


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
    if not re.match(r"(bilgisayar|pc|windows|sistem)", t):  # Deniz Windows sesini hep en yüksekte tutar (25 Ara): çıplak "ses" = Spotify
        return _spotify_sesi(m)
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


_ACMA = r"(?P<fiil>aç|açar mısın|açsana|başlat|çalıştır|gir|git|göster)"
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
        if m.group("fiil") == "göster":  # sadece klasör: "hava durumunu göster" bir şey açmasın
            continue
        if c in commands.SITES and not exact_app:
            ok = pc.open_url(commands.SITES[c])
            return _say("site", f"{c.capitalize()} açıldı." if ok else "Sayfayı açamadım.")
    if m.group("fiil") == "göster" or (m.group("fiil") in ("git", "gir") and not app):
        return None
    game = commands.find_game(x)
    if app and not (game and apps.norm(app[0]) not in cands):
        r = commands.bring_existing(x)  # açıksa öne getir, yeni pencere açma
        if r:
            return _say("uygulama", f"{r.ad} zaten açıktı" + (", öne getirdim." if r.durum == "onde" else " ama öne getiremedim."))
        r = apps.open_app(x)
        if r:
            return _say("uygulama", r.soz())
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


_OYUNLAR = re.compile(r"^(hangi oyunlar(ım)? (var|yüklü)|oyunlarım( neler)?|yüklü oyunlar(ım)?( neler)?|steamde (ne|hangi oyunlar) var|steamdeki oyunlar(ım)?( neler)?)$")


def _oyunlar(_: str) -> RouterReply:
    from jarvis.modules import commands

    names = sorted(g[0] for g in commands.steam_games().values())
    if not names:
        return _say("oyun", "Steam'de yüklü oyun bulamadım.")
    return _say("oyun", f"Yüklü oyunların: {', '.join(names)}.")


_ARA = re.compile(r"^(googledan?|internette|internetten|webde|googlea) (?P<q6>.+?) (diye (ara|arat|yaz)|yaz)$"
                  r"|^(googleda|internette|webde|googlea) (?P<q>.+?) (ara|arat|bak|araştır)$"
                  r"|^(?P<q2>.+?) (googleda|internette|googlea) (ara|arat|bak|araştır)$|^google (?P<q3>.+?) (ara|arat)$"
                  r"|^(googleda|internette) (ara|arat) (?P<q4>.+)$|^googleda (?P<q5>.+)$")


def _ara_query(t: str) -> str | None:
    g = _ARA.match(t).groupdict()
    q = next((v for v in g.values() if v), "").strip()
    if not q or q in ("aç", "chromeu aç", "arama") or re.match(r"ne(yi)? ", q):
        return None
    if g["q5"] and (_ANLATI.search(q) or re.search(r"\b(aç|kapat|\w+m[ae])$", q)):
        return None
    return q


def _ara(t: str) -> RouterReply | None:
    from jarvis.modules import commands

    q = _ara_query(t)
    if q is None:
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


_ZAMAN = re.compile(rf"^(bana )?{_n()} {_unit()}(ya|ye|a|e)?( sonra(ya)?| içinde)? (beni |bana )?(uyar|hatırlat|haber ver|söyle|uyandır)( bana| beni)?$"
                    rf"|^(bana )?{_n(2)} {_unit(2)} sonra(ya)? (bana )?(?P<what>.+?) (hatırlat|söyle|haber ver)$"
                    rf"|^{_n(3)} {_unit(3)}(lık|lik|ya|ye|a|e)? (zamanlayıcı|sayaç|alarm|geri sayım)( kur| başlat| ayarla)?$"
                    rf"|^(zamanlayıcı|sayaç|alarm|geri sayım) (kur |başlat )?{_n(4)} {_unit(4)}(ya|ye|a|e)?( kur| başlat)?$"
                    rf"|^(bana )?(?P<what5>.+?) {_n(5)} {_unit(5)} sonra(ya)? (bana )?(hatırlat|haber ver)$"
                    rf"|^{_n(6)} {_unit(6)} (kur|say)$")
_SAAT_HATIRLAT = re.compile(r"^((?P<day0>yarın|bugün|bu) )?((?P<pod>sabah|öğlen|öğleden sonra|akşam|gece) )?(?P<s>saat )?"
                            r"(?P<h>\d{1,2})( (?P<m>\d{2}))?(?P<ek> ?(de|da|te|ta|e|a|ye|ya))? "
                            r"((?P<day>yarın|bugün) )?(bana |beni )?((?P<what>.+?) )?"
                            r"(hatırlat|uyar|uyandır|haber ver|alarm kur|alarmı kur)$")


def _zaman(t: str) -> RouterReply | None:
    from jarvis.modules import commands

    g = _ZAMAN.match(t).groupdict()
    raw = next(g[k] for k in ("n", "n2", "n3", "n4", "n5", "n6") if g[k])
    unit = next(g[k] for k in ("u", "u2", "u3", "u4", "u5", "u6") if g[k])
    n = float(raw) if raw.isdigit() else _SAYI[raw]
    sec = int(n * {"saniye": 1, "dakika": 60, "dk": 60, "saat": 3600}[unit])
    if not 5 <= sec <= 24 * 3600:
        return None
    ham = (g.get("what") or g.get("what5") or "").strip()
    what = ham.removesuffix(" diye")  # "çöpü at diye hatırlat"
    unit_s = "dakika" if unit == "dk" else unit
    amount = ("yarım" if n == 0.5 else "çeyrek" if n == 0.25 else str(int(n)))
    soz, oku = _hatirlat_sozu(ham)
    text = oku or (f"Hatırlatma: {what}." if what else f"{amount} {unit_s} doldu.")
    at = commands.add_timer(sec, text, from_phone=_original["phone"])
    tail = "" if not ham else f" {ham}" if ham != what else f" {what} için"
    return _say("zamanlayici", f"Tamam, {amount} {unit_s} sonra{soz or tail + ' haber vereceğim'}.",
                f"⏱ {at:%H:%M:%S}: {text}")


def _hatirlat_sozu(what: str) -> tuple[str, str]:
    """("cevaptaki söz", "vakti gelince okunan"). "çayı kapatmamı söyle" → "çayı kapatmanı hatırlatacağım"."""
    if m := re.search(r"^(.*m[ae])m([ıi])$", what):
        sen = f"{m.group(1)}n{m.group(2)}"
        return f" {sen} hatırlatacağım", f"{sen[0].upper().replace('I', 'İ') if sen[0] == 'i' else sen[0].upper()}{sen[1:]} hatırlatmamı istemiştin."
    return "", ""


def _saat_hatirlat(t: str) -> RouterReply | None:
    from jarvis.modules import commands

    m = _SAAT_HATIRLAT.match(t)
    h, mi, pod = int(m.group("h")), int(m.group("m") or 0), m.group("pod")
    if h > 23 or mi > 59 or not (m.group("s") or pod or m.group("ek")):  # "5 kitap hatırlat" saat değil
        return None
    if (pod == "akşam" and 4 <= h < 12) or (pod in ("öğlen", "öğleden sonra") and 1 <= h <= 6) or (pod == "gece" and 8 <= h < 12):
        h += 12
    elif pod == "gece" and h == 12:
        h = 0
    now = datetime.now()
    at = now.replace(hour=h, minute=mi, second=0, microsecond=0)
    day = m.group("day0") or m.group("day")
    if day == "yarın":
        at += timedelta(days=1)
    elif at <= now:
        if day == "bugün":
            return _say("zamanlayici", f"Saat {h:02d}:{mi:02d} bugün geçti.")
        at += timedelta(days=1)
    ham = (m.group("what") or "").strip()
    what = ham.removesuffix(" diye")
    soz, oku = _hatirlat_sozu(ham)
    commands.add_timer(int((at - now).total_seconds()), oku or f"Hatırlatma: {what}." if what else f"Saat {h:02d}:{mi:02d} oldu.",
                       from_phone=_original["phone"])
    when = "yarın " if at.date() > now.date() else ""
    return _say("zamanlayici", f"Tamam, {when}saat {h:02d}:{mi:02d} civarı{soz or ('' if not ham else ' ' + ham if ham != what else ' ' + what + ' için') + ' haber vereceğim'}.")


def _zaman_durum(_: str) -> RouterReply:
    from jarvis.modules import commands

    ts = commands.timers()
    if not ts:
        return _say("zamanlayici", "Kurulu zamanlayıcı yok.")
    left = []
    for i in ts:
        s = int((i["at"] - datetime.now()).total_seconds())
        kalan = f"{s // 60} dakika {s % 60} saniye" if s >= 60 else f"{s} saniye"
        left.append(f"{kalan} sonra {i['text']}" if i.get("komut") else kalan)
    return _say("zamanlayici", "Kalan: " + ", ".join(left) + ".",
                "\n".join(f"{i['at']:%H:%M:%S}: {i['text']}" for i in ts))


def _zamanli_iptal(t: str) -> RouterReply | None:
    from jarvis.router import zamanli

    return zamanli.iptal(t) if zamanli.IPTAL.match(t) else None


def _zaman_iptal(_: str) -> RouterReply:
    from jarvis.modules import commands

    n = commands.cancel_timers()
    return _say("zamanlayici", f"{n} zamanlayıcıyı iptal ettim." if n else "Kurulu zamanlayıcı yoktu.")


_HAVA = re.compile(r"^((bugün|yarın|bu akşam|dışarıda) )?hava( durumu)?( nasıl( olacak)?( mı)?| ne durumda| kaç derece)?$"
                   r"|^(bugün |yarın |bu akşam )?(yağmur yağacak mı|kar yağacak mı|yağmur yağar mı|kar yağar mı|yağmur var mı|"
                   r"kar var mı|yağmurlu mu|karlı mı|güneşli mi|"
                   r"şemsiye (almalı mıyım|lazım mı|alayım mı)|(hava )?soğuk mu|sıcak mı)( bugün| yarın)?$"
                   r"|^((bugün|yarın|bu akşam) )?(dışarısı|dışarıda|dışarı) (kaç derece|soğuk mu|sıcak mı)$|^kaç derece$")


def _hava(t: str) -> RouterReply:
    from jarvis.modules import commands

    try:
        return _say("hava", commands.weather(1 if re.search(r"\byarın\b", t) else 0))
    except Exception:  # noqa: BLE001
        return _say("hava", "Hava durumuna şu an ulaşamadım.")


# Hedef: "yan monitöre", "ön ekranıma" ya da çıplak "önüme"/"karşıma" (= ana monitör; 16 Ara: "önüme Chrome
# diğer monitöre Cloud aç" ayrışmıyordu). Tek yakalama grubu: bölünce [metin, hedef, metin, hedef, ...].
_BARE_MON = ("önüme", "karşıma", "yanıma")
_MON = (r"(?:(?:ana|yan|ön|birinci|ikinci|1|2|sol|sağ|sağdaki|soldaki|önümdeki|öndeki|öbür|diğer|öteki) "
        r"(?:monitör|ekran)(?:ım|üm|ın|ün)?(?:e|a|de|da|ye|ya)|" + "|".join(_BARE_MON) + ")")
# "10 saniye sonra", "saat 11 de": komutu ileri bir zamana bırakma
_GECIKME = re.compile(r"\b(\d+|bir|yarım|çeyrek) (saniye|dakika|dk|saat) sonra(ya)?\b"
                      r"|\b(saat|sabah|akşam|gece|öğlen) \d{1,2}( \d{2})? ?(de|da|te|ta)\b")
_VERB = r"(aç|taşı|al|at|koy|yerleştir|gönder|geçir|getir)"
_YERLESIM = re.compile(rf"\b{_MON}\b.* {_VERB}$")
_MON_SPLIT = re.compile(rf"\b({_MON})\b")
_CLAUSE = re.compile(rf"(.+?) {_VERB}(?= |$)")
_BAGLAC = re.compile(r"^(ve|da|de|sonra|bir de|ayrıca) |( ve| da| de)$")


def _pairs(clause: str) -> list[tuple[str, str]] | None:
    """Bir cümlecik ("spotifyı yan monitöre", "ön monitörüme de chrome", "1 monitöre chromeu yan monitöre
    spotifyı") → [(monitör sözcüğü, uygulama)]."""
    parts = _MON_SPLIT.split(clause)   # [önce, hedef, sonra, hedef, ...]
    mons = ["yan" if p == "yanıma" else "ana" if p in _BARE_MON else p.split()[0] for p in parts[1::2]]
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
    if not pairs or any(not a or len(a.split()) > 4 or _GECIKME.search(a) for _m, a in pairs):
        return None  # "10 saniye sonra discord" bir uygulama adı değil
    if "yanıma" in targets and not all(_known_target(a) for m, a in pairs if m == "yan"):
        return None  # "yanıma şemsiye al" pencere işi değil
    done, missing = [], []
    for mword, app in pairs:
        key = commands.monitor_key(mword)
        if key is None:
            return _say("yerlesim", "Tek monitör görüyorum, taşıyacak yer yok.")
        name, where = commands.place(app, key) or (None, None)
        (done.append(_yerinde(name, where)) if name else missing.append(app))
    msg = (", ".join(done) + ".") if done else ""
    if missing and not done and not _original["model"]:
        return None  # adı yanlış duyulmuş olabilir: "kılavdu" (Claude) → Claude çözsün
    if missing:
        msg += f" {', '.join(missing)} bulamadım."
    return _say("yerlesim", msg.strip())


def _yerinde(name: str, where: str) -> str:
    return f"{name} {where} monitörde" if where else f"{name} başladı ama penceresini görmediğim için taşıyamadım"


_ONE_GETIR = re.compile(r"^(?P<x>.{2,30}?) (önüme|öne|ön plana|buraya) (getir|getirir|al|getirsene)$"
                        r"|^(?P<y>.{2,30}?)(nin|nın|nun|nün|in|ın|un|ün) (monitörünü|ekranını) değiştir$")


def _one_getir(t: str) -> RouterReply | None:
    from jarvis.modules import commands

    m = _ONE_GETIR.match(t)
    x, key = (m.group("x"), "ana") if m.group("x") else (m.group("y"), "diğer")
    if commands.monitor_key("yan") is None:  # tek monitör: sadece öne getir
        from jarvis.router.ek_pc import _onde

        r = commands.bring_existing(x)
        return _say("yerlesim", _onde(r)) if r else None
    r = commands.place(x, key)
    return _say("yerlesim", _yerinde(*r) + ".") if r else None


_YENI_PENCERE = re.compile(r"^yeni (?P<x>.{2,30}?) (penceresi|sekmesi) (aç|başlat)$|^(?P<y>.{2,30}?) yeni pencere(de)? aç$")


def _yeni_pencere(t: str) -> RouterReply | None:
    from jarvis.agent import apps

    m = _YENI_PENCERE.match(t)
    r = apps.open_app(m.group("x") or m.group("y"))
    return _say("uygulama", f"Yeni pencere açtım: {r.ad}." if r.durum == "onde" else r.soz()) if r else None


# ── Akılda tutma, pano, PC bakımı, misafir modu (24 Ara) ──
_AKIL_EKLE = re.compile(r"^(şunu |bunu )?(aklında tut|unutma|not al|not et|hafızana al)( ki)? (?P<x>.{3,})$|^(?P<y>.{3,}?) (bunu |diye )?(aklında tut|not al|not et)$")


def _akil_ekle(t: str) -> RouterReply | None:
    from jarvis.modules import kisisel

    m = _AKIL_EKLE.match(t)
    x = m.group("x") or m.group("y")
    ham = _original["text"].strip()  # büyük harf ve noktalama korunsun
    ham = re.sub(r"^(şunu |bunu )?(aklında tut|unutma|not al|not et|hafızana al)( ki)?\s*[:,]?\s*", "", ham, flags=re.I)
    ham = re.sub(r"[\s,]*(bunu |diye )?(aklında tut|not al|not et)[.!]*$", "", ham, flags=re.I)
    return _say("akil", kisisel.ekle(ham if normalize(ham) == x else x))


def _akil_liste(_: str) -> RouterReply:
    from jarvis.modules import kisisel

    v = kisisel.notlar()
    if not v:
        return _say("akil", "Aklımda bir not yok.")
    son = [n["m"] for n in v[-3:]][::-1]
    return _say("akil", f"{len(v)} not var. " + ". ".join(son) + ".", "\n".join(f"- {n['m']}" for n in v))


_AKIL_SIL = re.compile(r"^(?P<x>.{3,}?) (notunu|notumu) (sil|unut)$")


def _akil_sil(t: str) -> RouterReply:
    from jarvis.modules import kisisel

    from jarvis.router import pending

    n = kisisel.tek_bul(_AKIL_SIL.match(t).group("x"))
    if not n:
        return _say("akil", "Tek bir nota uymadı, silmedim. \"aklında ne var\" deyip bakabilirsin.")
    from jarvis.modules import ultron

    if ultron.aktif():
        kisisel.sil(n["m"])
        return _say("akil", f"Sildim: {n['m']}.")
    pending.ask("not_sil", metin=n["m"])
    return _say("akil", f"Şu notu sileyim mi: {n['m']}? Evet dersen silerim.")


def _pano(_: str) -> RouterReply:
    from jarvis.modules import kisisel

    p = kisisel.pano()
    if not p:
        return _say("pano", "Panoda yazı yok.")
    if kisisel.gizli_mi(p):
        return _say("pano", "Panoda şifre ya da kart gibi bir şey olabilir, okumuyorum.")
    return _say("pano", p[:400] + (" ve devamı var." if len(p) > 400 else ""), p[:3000])


def _pc_durum(_: str) -> RouterReply:
    from jarvis.modules import kisisel

    return _say("pc_durum", kisisel.pc_durumu())


def _pc_bellek(_: str) -> RouterReply:
    from jarvis.modules import kisisel

    v = kisisel.en_cok_bellek()
    return _say("pc_durum", "En çok bellek kullananlar: " + ", ".join(a for a, _m in v[:3]) + ".",
                "\n".join(f"- {a}: {m} MB" for a, m in v))


def _misafir(t: str) -> RouterReply:
    from jarvis.modules import kisisel

    ac = not re.search(r"gitti|kapat|yok", t)
    kisisel.misafir(ac)
    return _say("misafir", "Tamam, kişisel şeyleri sesli okumam, ekrana yazarım." if ac else "Tamam, yine sesli okurum.")


# ── Ekran, web, haber, mail (24 Ara) ──
_EKRAN_BAK = re.compile(
    r"^(şu an )?(ekranımda|ekranda|bu ekranda) (ne(ler)?|kim|hangi \w+) (var|yazıyor|görüyorsun|oluyor|açık|görünüyor|diyor)$"
    r"|^(ekranıma|ekrana|ekranımdakine) bak(\b.*)?$|^(ekranı|ekranımı|bu ekranı) (oku|özetle|açıkla|anlat|çevir|türkçeye çevir)$"
    r"|^(ekrandaki|ekranımdaki) .{2,}(ne|nedir|demek|oku|özetle|açıkla|anlat|çevir|diyor|çöz|nasıl \w+|yanlış|doğru)( mu| mı)?$"
    r"|^(bu|şu) hata(nın)? (ne|nedir|ne demek|anlamı ne|neden (çıktı|oldu|çıkıyor))$")


def _ekran_bak(_: str) -> RouterReply:
    from jarvis.modules import ekran

    s, d = ekran.bak(_original["text"])
    return _say("ekran", s, d)


_WEB = re.compile(r"^(internette|internetten|webde|webden) (?P<q>.{3,}?) (araştır|öğren|bak)$"
                  r"|^(?P<q2>.{3,}?) (internette|internetten|webde|webden) (araştır|öğren|bak)$"
                  r"|^(internette |internetten |webde )?(şunu |bunu )?araştır (?P<q3>.{3,})$|^(?P<q4>.{3,}?) araştır$")


def _web(t: str) -> RouterReply | None:
    q = next(v for v in _WEB.match(t).groupdict().values() if v)
    if q in ("şunu", "bunu", "onu", "internette", "internetten") or re.match(r"ne(yi)? ", q):
        return None
    from jarvis.modules import internet

    s, d = internet.arastir(q)
    return _say("web", s, d)


_HABER = re.compile(r"^aydınlat beni$|^((bugünün|bugünkü|günün|son|son dakika) )?haberler(i|de)?( neler| ne var| ne| oku| ver| söyle| anlat|(?P<o> özetle))?$"
                    r"|^gündem(i|de)?( ne(ler)? var| ne| oku|(?P<o2> özetle))$|^son dakika( ne var)?$"
                    r"|^(?P<k>(?!güzel |kötü )[a-zçğıöşü0-9 ]{2,30}?) haberleri( neler| oku| ver| söyle|(?P<o3> özetle))?$")


def _haber(t: str) -> RouterReply:
    from jarvis.modules import haber

    g = _HABER.match(t).groupdict()
    s, d = haber.basla(g["k"] or "", _original["phone"])
    return _say("haber", s, d)


_M = r"(?:mail|e ?posta|eposta)"
_KACINCI = r"(?:(?P<n>son|en son|bu|o|birinci|ikinci|üçüncü|dördüncü|beşinci|altıncı|yedinci|sekizinci|\d) )"
_MAIL_LISTE = re.compile(rf"^(yeni |okunmamış )?{_M}(im|ler|lerim)? (var mı|geldi mi|ne durumda|neler)$"
                         rf"|^(yeni |okunmamış |gelen )?{_M}(leri|lerimi|lere|lerime|larımı) (oku|bak|söyle|kontrol et|göster|listele)$"
                         rf"|^gelen kutuma bak$|^yeni {_M}(im|ler|lerim)?$")
_MAIL_KIMDEN = re.compile(rf"^(?P<k>[a-zçğıöşü0-9 .@]{{2,30}}?)(dan|den|tan|ten)? (yeni )?{_M} (var mı|geldi mi|attı mı|göndermiş mi|gönderdi mi)$")
_MAIL_OKU = re.compile(rf"^{_KACINCI}{_M}(i|yı|de ne (var|yazıyor|diyor))( oku| özetle| aç| anlat)?$")
_MAIL_CEVAP = re.compile(rf"^{_KACINCI}{_M}(e|ye|ya)( bir)? (cevap|yanıt)( taslağı)?(?P<v> yaz| hazırla| ver| gönder| at| yolla)(?P<x> .+)?$")
_MAIL_YAZ = re.compile(rf"^(bir |yeni )?{_M} taslağı (yaz|hazırla|oluştur)(?P<x> .+)?$")


def _kacinci(n: str) -> int:
    if n.isdigit():
        return int(n) - 1
    return _SIRA.index(n) if n in _SIRA else 0


def _mail(f: Callable[[], tuple[str, str]]) -> RouterReply:
    from jarvis.modules import posta

    try:
        s, d = f()
    except posta.PostaHata as e:
        s = d = str(e)
    return _say("mail", s, d)


def _mail_liste(t: str, kimden: str = "") -> RouterReply | None:
    from jarvis.modules import posta

    if not posta.bagli() and re.search(r" bak$", t):
        return None  # bağlı değilken "maillerime bak" eskisi gibi Gmail'i açar

    def f():
        v = posta.liste(kimden)
        if not v:
            s = f"Son bir ayda {kimden} mail atmamış." if kimden else "Okunmamış mailin yok."
            return s, s
        s = (f"{kimden} son bir ayda {len(v)} mail atmış" if kimden else f"{len(v)} okunmamış mailin var")
        ilk = ". ".join(f"{o['ad']}: {o['konu'][:80]}" for o in v[:3])
        return f"{s}. {ilk}.", "\n".join(f"{i}. **{o['ad']}** — {o['konu']}" for i, o in enumerate(v, 1))

    return _mail(f)


def _mail_kimden(t: str) -> RouterReply | None:
    k = _MAIL_KIMDEN.match(t).group("k").strip()
    if k in ("bana", "kimse", "yeni", "hiç", "okunmamış", "acaba"):
        return _mail_liste("mail")
    return _mail_liste(t, k)


def _mail_oku(t: str) -> RouterReply:
    from jarvis.modules import posta

    return _mail(lambda: posta.oku(_kacinci(_MAIL_OKU.match(t).group("n"))))


def _mail_cevap(t: str) -> RouterReply:
    from jarvis.modules import posta

    m = _MAIL_CEVAP.match(t)
    if not (m.group("x") or "").strip():
        return _say("mail", "Ne yazayım? \"Birinci maile cevap yaz, yarın gelemem\" gibi söyle.")
    return _mail(lambda: posta.taslak(m.group("x").strip(), _kacinci(m.group("n")),
                                      gonder=m.group("v").strip() in ("gönder", "at", "yolla") and _ultron()))


_MAIL_GONDER = re.compile(rf"^(?P<a>\S.{{3,60}}?)( adresine| ?[aeyn]{{0,2}})? (bir )?{_M} (gönder|at|yolla)(?P<x> .+)$")


def _mail_gonder(t: str) -> RouterReply | None:
    """"ali@x.com adresine mail gönder, …": Ultron modunda gönderir, Jarvis'te taslak kalır. Adres açıkça söylenmeli."""
    from jarvis.modules import posta

    ham = _original["text"]
    kime = re.search(r"[\w.+-]+@[\w-]+\.[\w.]*\w", ham)
    if not kime:
        return None
    x = re.split(r"(?:gönder|yolla|\bat)\b[\s,:]*", ham, maxsplit=1, flags=re.I)
    if len(x) < 2 or not x[1].strip():
        return None
    return _mail(lambda: posta.taslak(x[1].strip(), None, kime.group(0), gonder=_ultron()))


def _ultron() -> bool:
    from jarvis.modules import ultron

    return ultron.aktif()


def _mail_yaz(t: str) -> RouterReply:
    from jarvis.modules import posta

    x = (_MAIL_YAZ.match(t).group("x") or "").strip()
    if not x:
        return _say("mail", "Ne yazayım? \"Mail taslağı yaz, hocaya ödevin ek süresini sor\" gibi söyle.")
    kime = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", _original["text"])
    return _mail(lambda: posta.taslak(x, None, kime.group(0).rstrip(".") if kime else ""))


_KURE = re.compile(r"^((masaüstü )?küre(yi|sini)? (?P<a>göster|aç|gizle|kapat|kaldır)|(?P<i>insansı|insan|yüz) (görünüm|moda?)(e|ü|üne|una|u)?( geç| aç| dön)?"
                   r"|küre (görünüm|mod)(üne|una|ü|u|a)?( geç| aç| dön)?)$")


def _kure(t: str) -> RouterReply:
    from jarvis.modules import kure

    m = _KURE.match(t)
    if m.group("a") in ("gizle", "kapat", "kaldır"):
        kure.goster(False)
        return _say("kure", "Küreyi gizledim. \"Küreyi göster\" dersen geri gelir.")
    ok = kure.goster(True, None if m.group("a") else "insansi" if m.group("i") else "kure")
    return _say("kure", "Buradayım, masaüstünde." if ok else "Küreyi açamadım.")


_KURE_YER = re.compile(r"^küreyi (ekranın )?(?P<y>üste|yukarı|üst ortaya|orta üste|sağ alta|aşağı|alta|köşeye)( al| taşı| koy| getir)$")
_DINLEME = re.compile(r"^(sürekli |beni )?dinlemeyi (?P<v>aç|kapat|bırak|başlat|durdur)$|^(?P<h>beni dinleme|dinleme artık)$|^(?P<e>(hep|sürekli) dinle)$")


def _kure_yer(t: str) -> RouterReply:
    from jarvis.modules import kure

    ust = _KURE_YER.match(t).group("y") in ("üste", "yukarı", "üst ortaya", "orta üste")
    ok = kure.yer("ust" if ust else "alt")
    return _say("kure", ("Üst ortadayım." if ust else "Sağ alttayım.") if ok else "Küreyi açamadım.")


# "dur dinleme sus dur hiçbir şey yapma" (25 Ara: Claude'a gidip 2,5 sn sürmüştü)
_SUS = re.compile(r"^(?=.*\b(dur|sus|yeter)\b)(?=.*\b(dinleme|hiçbir şey yapma|bir şey yapma)\b)(?!.*\b(hatırlat|kaydet|çal|aç|sonra)\b)\S+(?: \S+){1,17}$")


def _sus(t: str) -> RouterReply:
    from jarvis.voice import wake

    wake.takip_kapat()
    return _dur(t) or _say("sus", "Tamam, sustum.")


def _dinleme(t: str) -> RouterReply:
    from jarvis.voice import kulak

    m = _DINLEME.match(t)
    ac = kulak.acik(bool(m.group("e")) or m.group("v") in ("aç", "başlat"))
    return _say("dinleme", "Dinliyorum. Adımla seslen yeter." if ac else "Sürekli dinlemeyi kapattım. Tab'a basılı tutunca yine duyarım.")


_RENK = re.compile(r"^(küre(nin|yi)?|jarvis|jarvisin|arayüz(ün|ü)?|hud(un|unu|u)?|temay?ı?|tema)? ?(rengi(ni)?|renk)? ?(?P<r>mavi|kırmızı|yeşil|mor|turuncu|pembe|beyaz)"
                   r"( renk)?( yap| olsun|ya çevir|ye çevir|ya dön)$")
_GORUNUM = re.compile(r"^(?P<a>halka|eski|parçacık|yeni) (hud |arayüz )?görünüm(e|ü|üne)?( geç| aç| dön| yap)?$")


def _renk(t: str) -> RouterReply | None:
    from jarvis.modules import ultron

    if not re.search(r"küre|jarvis|arayüz|hud|tema|reng|renk", t):
        return None  # çıplak "kırmızı yap" neyin rengi belli değil
    r = _RENK.match(t).group("r")
    ultron.renk_sec(r)
    return _say("renk", f"Rengim artık {r}." + (" Ultron modundan çıkınca görürsün." if ultron.aktif() else ""))


def _gorunum(t: str) -> RouterReply:
    from jarvis.storage.db import kv_set

    halka = _GORUNUM.match(t).group("a") in ("halka", "eski")
    kv_set("hud_gorunum", "halka" if halka else "parcacik")
    return _say("renk", "Halka görünümü." if halka else "Parçacık görünümü.")


INTENTS: list[tuple[str, re.Pattern, Callable[[str], RouterReply | None]]] = [
    ("kure", _KURE, _kure),
    ("kure_yer", _KURE_YER, _kure_yer),
    ("dinleme", _DINLEME, _dinleme),
    ("sus", _SUS, _sus),
    ("renk", _RENK, _renk),
    ("gorunum", _GORUNUM, _gorunum),
    ("ekran", _EKRAN_BAK, _ekran_bak),
    ("mail_cevap", _MAIL_CEVAP, _mail_cevap),
    ("mail_gonder", _MAIL_GONDER, _mail_gonder),
    ("mail_yaz", _MAIL_YAZ, _mail_yaz),
    ("mail_oku", _MAIL_OKU, _mail_oku),
    ("mail_liste", _MAIL_LISTE, _mail_liste),
    ("mail_kimden", _MAIL_KIMDEN, _mail_kimden),
    ("haber", _HABER, _haber),
    ("misafir", re.compile(r"^(misafir(im|ler|lerim)? (var|geldi|gitti|yok)|misafir modu(nu)?( aç| kapat)?)$"), _misafir),
    ("akil_liste", re.compile(r"^(aklında ne(ler)? var|neleri aklında tuttun|aklındaki notlar|aldığın notlar(ı oku)?)$"), _akil_liste),
    ("akil_sil", _AKIL_SIL, _akil_sil),
    ("akil_ekle", _AKIL_EKLE, _akil_ekle),
    ("pano", re.compile(r"^(panoda ne var|panoyu oku|kopyaladığımı oku)$"), _pano),
    ("pc_durum", re.compile(r"^(bilgisayar(ın)?|pc)( nin)? (durumu( ne| nasıl)?|ne durumda|nasıl)$|^diskte ne kadar yer (var|kaldı)$"), _pc_durum),
    ("pc_bellek", re.compile(r"^(en çok (belleği|ram|rami|ramı) (ne|kim|hangi program) (yiyor|kullanıyor)|(belleği|rami|ramı) (ne|kim) (yiyor|kullanıyor))$"), _pc_bellek),
    ("yeni_konu", re.compile(r"^(yeni (konu|sohbet)|konuyu değiştir(elim)?|baştan başla(yalım)?)$"), _reset),
    ("saat", re.compile(r"^(saat kaç|saat ne|saati söyle|saat kaçtayız|saate bak)( oldu)?$"), _time),
    ("tarih", re.compile(r"^(bugün )?(ayın kaçı|ayın kaçındayız|günlerden ne|tarih ne|bugünün tarihi|hangi gündeyiz|hangi gün|ne günü|tarih)$"), _date),
    ("ping", re.compile(r"^(orada mısın|burada mısın|uyanık mısın|beni duyuyor musun|sesim geliyor mu|ses kontrol|ping|test)$"), _ping),
    ("yardim", re.compile(r"^(yardım|yardım et|(sen )?neler? yapabil(irsin|iyorsun)|komutlar)$"), _help),
    ("odev_ac", re.compile(r"^(ödev(ler)?imi|ödevleri|ödev sayfalarını)( (pcde|pc de|bilgisayarda))? aç$"), _odev_ac),
    ("odev", re.compile(r"\b(ödevim var mı|ödevlerim|ödev var mı|kaç (testim|ödevim) var|teslim tarihleri|testlerim|ödev durumum|"
                        r"hangi ödevler(im)? var|ödevler ne durumda|ödevleri (söyle|oku)|yaklaşan (sınav|test)(ım|im)? var mı|bekleyen (ödev|iş)ler(im)?|yaklaşan teslimler)\b"),
     lambda t: _odev(t) if _veri_sorusu(t) else None),
    ("devamsizlik", re.compile(r"\b(devamsızlığım|devamsızlıklarım|devamsızlık durumum|devamsızlık hakkım|"
                               r"devamsızlık(ım)? ne durumda|kaç saat devamsızlığım var)\b"),
     lambda t: _devamsizlik(t) if _veri_sorusu(t) else None),
    ("not", re.compile(r"\b(notlarım|notum geldi mi|yeni not var mı|notlar(ım)? ne durumda)\b"),
     lambda t: _notlar(t) if _veri_sorusu(t) else None),
    ("takvim", _TAKVIM, _takvim),
    ("ozet", re.compile(r"^(sabah özeti|günün özeti|bugünün özeti|özet ver|özet geç|bana (bir )?özet (ver|geç)|"
                        r"günü özetle|günümü özetle|günüm nasıl|günün özetini (ver|geç|oku|söyle))$"
                        r"|^günaydın( (özet(leri|i)?( ver| geç)?|özetle|bugün ne var|neler var))?$"), _ozet),
    ("selam", re.compile(r"^(selam|selamlar|merhaba|salam|hey|selamün aleyküm|selamun aleykum)?"
                         r"( ?(nasılsın|naber|ne haber|iyi misin|nasıl gidiyor|ne var ne yok))?$"), _selam),
    ("tesekkur", re.compile(r"^(çok )?(teşekkürler|teşekkür ederim|sağ ?ol(asın)?|eyvallah|eline sağlık|harikasın)$"), _tesekkur),
    ("iyi_geceler", re.compile(r"^iyi geceler$"), _iyi_geceler),
    ("ekran_kapat", _EKRAN_KAPAT, _ekran_kapat),
    ("pc_guc", _PC_GUC, _pc_guc),
    ("onay", _ONAY, _onay),
    ("iptal", _IPTAL, _iptal),
    ("dur", _DUR, _dur),
    ("belirsiz", _BELIRSIZ, _belirsiz),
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
    ("zaman_iptal", re.compile(r"^(zamanlayıcı|zamanlayıcıyı|zamanlayıcıları|sayacı|alarmı|hatırlatmayı|hatırlatmaları|"
                               r"(kurulu |zamanlı |gecikmeli )?(komutu|komutları)) "
                               r"(iptal et|kapat|sil|durdur)$"), _zaman_iptal),
    ("zamanli_iptal", re.compile(r"m[ae]((y[ıi])? (iptal et|iptal|vazgeç)|(kt[ae]n|d[ae]n) vazgeç(tim)?)?$"), _zamanli_iptal),
    ("ekran_goruntusu", re.compile(r"^(ekran görüntüsü|ekran resmi|screenshot|ekranın (görüntüsünü|fotoğrafını|resmini))"
                                   r"( al| çek)?$"), _ekran_goruntusu),
    ("masaustu", re.compile(r"^(masaüstünü göster|masaüstüne (dön|git|geç)|(her şeyi|tüm pencereleri|pencereleri) "
                            r"(küçült|indir|gizle))$"), _masaustu),
    ("oyunlar", _OYUNLAR, _oyunlar),
    ("web", _WEB, _web),
    ("ara", _ARA, _ara),
    ("ayar", _AYAR, _ayar),
    *[(f"muzik_{k}", p, _music(k)) for k, p in _MUSIC.items()],
    ("kontrol", re.compile(r"^(kendini (kontrol et|bir kontrol et|test et)|sistem(in)? durumu( ne)?|her şey yolunda mı|"
                           r"sağlık (kontrolü|durumu)|öz kontrol)$"), _kontrol),
    ("ajan_goster", _GOSTER, _goster),
    ("ajan_durum", re.compile(r"^(görev|ajan|bilgisayar görevi) (ne durumda|durumu|bitti mi)$|^ne yapıyorsun$"),
     _ajan_durum),
    ("ajan", _AJAN, _ajan),
    ("oyna", _OYNA, _oyna),
    ("git", _GIT, _git),
    ("uygulama_kapat", _APP_KAPAT, _app_kapat),
]


def ekler() -> list:
    from jarvis.router import ek_ders, ek_dogal, ek_gelisim, ek_gunluk, ek_hafiza, ek_ogren, ek_pc

    return [ek_gunluk, ek_hafiza, ek_pc, ek_gelisim, ek_ogren, ek_ders, ek_dogal]


INTENTS[:0] = [i for _e in ekler() for i in _e.INTENTS]  # ek kalıplar dar tutulur, önce onlara bakılır


# ── Söyleyiş varyantları (16 Ara, test raporu: 30 söyleyiş yerelde yapılabilecekken Claude'a gidiyordu) ──
# Cümle olduğu gibi hiçbir kalıba uymazsa sadeleştirilmiş biçimleri denenir; çalışan cümleler etkilenmez.
_ONES = {"bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9}
_TENS = {"on": 10, "yirmi": 20, "otuz": 30, "kırk": 40, "elli": 50, "altmış": 60, "yetmiş": 70, "seksen": 80,
         "doksan": 90}
_NUMWORD = re.compile(r"\b(?:(?P<t>on|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan|yüz(?!de\b))"
                      r"(?: (?P<o>iki|üç|dört|beş|altı|yedi|sekiz|dokuz|bir)\b)?|(?P<o2>iki|üç|dört|beş|altı|yedi|sekiz|dokuz))"
                      r"(?P<suf>a|e|ya|ye|da|de|ta|te)?\b")
_POLITE = [
    # Whisper/klavye yazımları
    (r"\bf[iı]l[iı]m\b", "film"), (r"^g[üu]z[iıü]+n f[iı]l?m\b", "güzin film"), (r"^g[üu]z[iıü]+n (oyun|dizi)\b", r"güzin \1"),
    (r"\byut[uü][pb]e?(?=(u|yu|a|ya|da|dan)?\b)", "youtube"), (r"\bchat gpt\b|\bchatgbt\b", "chatgpt"),
    (r"\bvolumeu?\b", "sesi"), (r"\barttır\b", "artır"), (r"\bkapatt\b|\bkapa$", "kapat"), (r"^(sat|saat) ?kaç\b", "saat kaç"),
    (r"^(ışığı|ışıkları|sesi|müziği)(aç|kapat|kıs)$", r"\1 \2"), (r"^sessizden çık$", "sessizden çıkar"),
    (r"\bfulle$", "yüzde 100 yap"), (r"\byarıya (indir|getir|düşür|çek|kıs|al)$", "yüzde 50 yap"),
    (r"^odayı aydınlat$", "ışığı aç"), (r"^odayı karart$", "ışığı kapat"),
    (r"^(maillerime|mailime|maillere|gelen kutuma) bak$", "gmail aç"),
    (r"^tam dur$", "dur"),  # "tamam, dur"
    # "arkadaki müziği de kapatsana o sırada" (25 Ara)
    (r"^(?:o sırada|bu sırada|o arada|bu arada|bir yandan) | (?:o sırada|bu sırada|o arada|bu arada|bir yandan)$", ""),
    (r"\b(?:arkadaki|arkada çalan|arka plandaki) (?=müzi|şarkı)", ""),
    (r"^((?:\S+ )?\S+[ıiuü]) (?:da|de) (?=\S+$)", r"\1 "),
    # Dolgu ve kibarlık
    (r"\b(lütfen|acaba|bi zahmet|rica etsem|rica ediyorum|benim için|bi koşu)\b", ""),
    (r"\b(bi tık|bir tık|azıcık|biraz daha|bir az)\b", "biraz"),
    (r"\byarım saat(e)?\b", "30 dakika"), (r"\bçeyrek saat(e)?\b", "15 dakika"),
    (r"\bbir buçuk saat(e)?\b", "90 dakika"), (r"\b(\d+) 5 saat\b", lambda m: f"{int(m.group(1)) * 60 + 30} dakika"),
    (r"\b(\d+) buçuk saat\b", lambda m: f"{int(m.group(1)) * 60 + 30} dakika"),
    (r"^ses (aç|kapat|kıs|yükselt|artır|azalt|düşür)$", r"sesi \1"),
    (r"\bses seviyesini\b", "sesi"), (r"\bmüzik sesini\b", "müziğin sesini"),
    (r"\b(\w+?)(abilir|ebilir) (misin|misiniz)$", r"\1"), (r"\beder misin$", "et"),
]
_DOLGU = (r"ya|yaa|abi|be|lan|kanka|hocam|canım|hadi|haydi|hemen|artık|şey|tamam|peki|e|ee|bi|bana|hey|şimdi|bakayım|bakalım|"
          r"olur mu|tamam mı|şu an|bir zahmet|bence|sen|önce|ilk önce|hani")
_BAS_DOLGU = re.compile(rf"^(?:(?:{_DOLGU}) )+(?=\S)")
_SON_DOLGU = re.compile(rf"(?: (?:{_DOLGU}))+$")
# "açsana", "kapatalım", "kilitleyin" → emir kökü (sadece bilinen fiiller)
_FIILLER = {"aç", "kapat", "kıs", "yak", "söndür", "artır", "azalt", "düşür", "yükselt", "çal", "durdur", "duraklat", "başlat",
            "oynat", "geç", "atla", "kilitle", "uyut", "göster", "hatırlat", "uyar", "uyandır", "söyle", "oku", "taşı", "getir",
            "al", "at", "koy", "git", "gir", "ara", "bul", "kur", "bak", "çek", "indir", "oyna", "sustur", "ayarla", "yap",
            "ver", "özetle", "değiştir"}
_FIIL_EK = ("sana", "sene", "yalım", "yelim", "alım", "elim", "ıver", "iver", "uver", "üver", "yın", "yin", "ın", "in", "un", "ün")
# Türkçe harfsiz yazım ("isigi ac"): sık komut sözcükleri. Son çare; cümle başka türlü eşleşmezse denenir.
_HARFLI = """ışığı ışık ışıkları ışığımı ışıklarımı müziği müzik müziğe aç kıs çal şarkı şarkıyı şarkıya söndür yükselt düşür kaç kapatır
mısın misin açar açık ödevim ödevlerim ödevler notlarım bugün yarın akşam görüntüsü masaüstünü göster sıradaki önceki hatırlat uyandır
bilgisayarı ekranı yüzde yarım çeyrek günün özeti günaydın teşekkürler çok yağmur yağacak mı lambayı zamanlayıcı sayaç dakikalık
devamsızlığım yap ayarları sesini kapatayım klasörünü çıkar""".split()
_HARF_MAP = {w.translate(_ASCII): w for w in _HARFLI if w.translate(_ASCII) != w}


def _imperative(t: str) -> str:
    head, _, last = t.rpartition(" ")
    for ek in _FIIL_EK:
        root = last.removesuffix(ek)
        root = {"gid": "git"}.get(root, root)
        if root != last and root in _FIILLER:
            return f"{head} {root}".strip()
    return t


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


def _simplify(t: str) -> list[str]:
    base = t
    for pat, rep_ in _POLITE:
        base = re.sub(r"\s+", " ", re.sub(pat, rep_, base)).strip()
    base = re.sub(r"\s+", " ", _words_to_digits(base)).strip()
    out = []
    sade = _SON_DOLGU.sub("", _BAS_DOLGU.sub("", base))
    for b in dict.fromkeys((base, sade, re.sub(r"^(.+) biraz$", r"\1", sade))):
        m = _ASK.match(b)
        if m:  # "açar mısın" → "aç"; "kilitler misin" → "kilitle"
            pre, v, suf = m.group("pre"), m.group("v"), m.group("suf")
            v = {"gid": "git"}.get(v, v)
            out += [pre + v, pre + v + suf[:-1]] if len(suf) == 2 else [pre + v]
        else:
            out += [b, _imperative(b)]
    return out


def _variants(t: str) -> list[str]:
    """Kibar biçim, dolgu sözcük, yazıyla sayı, ek ve yazım farkı giderilmiş biçimler (asıl cümleden farklı olanlar)."""
    out = _simplify(t)
    harfli = " ".join(_HARF_MAP.get(w.translate(_ASCII), w) for w in t.split())
    if harfli != t:
        out += [harfli, *_simplify(harfli)]
    if m := re.match(r"^(?!.*\b(?:bilgisayar|pc|laptop|sistem|makine))(.{3,40}(?:[ıiuü])) (kapat|başlat|azalt)tı$", t):
        # Whisper "kapat"ı böyle yazıyor: "geri bildirim merkezini kapattı". Güç hariç: "bilgisayarı kapattı" bir anlatı olabilir, Ultron onay sormaz
        out.append(f"{m.group(1)} {m.group(2)}")
    if m := re.match(r"^(.{3,30}[ıiuü] (?:küçült|büyüt))tü$", t):  # "Chrome'u küçült" → "küçülttü" (27 Ara)
        out.append(m.group(1))
    if m := re.match(r"^(.{4,}?) (?:diyorum|dedim)(?: sana)?$", t):  # "iki kat daha hızlandır diyorum sana"
        out += [m.group(1), *_simplify(m.group(1))]
    return [v for v in dict.fromkeys(x.strip() for x in out) if v and v != t]


# Birleşik komut: "ışığı aç, sonra müziği çal", "sesi kıs ve müziği aç" → parçalar ayrı ayrı
_THEN = re.compile(r" ?(?:,|;|\bve\b|\bardından\b|(?<!dakika )(?<!saniye )(?<!saat )(?<!dk )\bsonra\b|\bbir de\b)(?: (?:ve|sonra|ardından|bir de|da|de)\b)*(?: |$)", re.I)
MAX_PARTS = 5
# Parça olabilecek niyetler: ne yapacağı kalıptan belli, tek adımlı olanlar (ajan, Claude'luk işler değil)
_PARCA = {"saat", "tarih", "odev", "odev_ac", "devamsizlik", "not", "takvim", "ozet", "iyi_geceler", "ekran_kapat", "pc_guc", "mod",
          "youtube", "isik", "ses", "hava", "zamanlayici", "saat_hatirlat", "zaman_iptal", "ekran_goruntusu",
          "masaustu", "ayar", "ara", "git", "uygulama_kapat", "tesekkur"}


def _clean(text: str) -> str:
    t = normalize(text)
    # Hitap kelimesi komutun parçası değil: "jarvis saat kaç", "orada mısın jarvis" (Whisper yazımlarıyla: carvis, cervis…)
    t = re.sub(rf"^(hey )?{NAME}\b\s*|\s*\b{NAME}$", "", t).strip()
    return re.sub(rf"\s+{NAME}\s+", " ", t)  # "günaydın jarvis özetleri ver"


def _planned(part: str, izin: Callable[[str], bool] = lambda ad: ad in _PARCA or ad.startswith("muzik_")) -> bool:
    return _plan(part, izin) is not None


def _plan(part: str, izin) -> str | None:
    """Parçayı yerelde yapacak niyetin adı. HİÇBİR ŞEY çalıştırmaz: eskiden ilk parça çalışıp ikincisi eşleşmeyince cümlenin
    tamamı bir de Claude'a gidiyordu ("bilgisayarı uyut, sonra fıkra anlat" → PC uyuyordu)."""
    from jarvis.router.liste import BEKCI

    if isinstance(izin, (set, frozenset)):
        izin = izin.__contains__
    t = _clean(part)
    from jarvis.modules import kurul
    if izin("kurul") and kurul.soru(part) is not None:
        return "kurul"
    if t in BEKCI and izin("bekci"):
        return "bekci"
    for v in (t, *_variants(t)):
        for name, pattern, _h in INTENTS:
            m = pattern.search(v)
            if not m or not izin(name):
                continue
            if name in ("odev", "devamsizlik", "not"):
                ok = _veri_sorusu(v)
            elif name == "youtube":
                ok = _yt_query(v) is not None
            elif name == "ara":
                ok = _ara_query(v) is not None
            elif name == "muzik_cal":
                ok = _cal_query(m.group("q")) is not None and len(v.split()) <= 6
            elif name == "mod":
                ok = _mod_adi(m) is not None
            elif name in ("git", "uygulama_kapat", "pencereye"):  # "yarın gelir misin" pencere değildir
                ok = _known_target(m.group("app") if name == "uygulama_kapat" else m.group("x"))
            else:
                ok = True
            if ok:
                return name
    return None


def _known_target(x: str) -> bool:
    from jarvis.agent import apps
    from jarvis.modules import commands

    if _SITE_ADI.search(x):
        return False  # adresli cümle ("Chrome'u aç, github.com'a git") bütün olarak ele alınır
    return bool(apps.resolve(x) or commands.find_game(x) or
                any(c in commands.FOLDERS or c in commands.SITES for c in apps._candidates(x)))


def route(text: str, phone: bool = False, from_model: bool = False) -> RouterReply | None:
    from jarvis.modules import ultron

    if not from_model:  # mod yalnız Deniz'in ağzından değişir; Claude'un `run`'ı değiştiremez
        m = ultron.komut(text)
        if m is not None:
            from jarvis.router import pending

            pending.clear()
            eski = ultron.aktif()
            ultron.gec(m)
            if m:
                return _say("ultron_ac", "Zaten buradayım." if eski else "Ultron devrede. Emrindeyim.")
            return _say("ultron_kapa", "Jarvis geri döndü." if eski else "Zaten Jarvis'im.")
        ad = ultron.hitap(text)
        if ad is not None and ad != ultron.aktif():
            ultron.gec(ad)  # "Ultron, ışığı aç" → Ultron yapar; "Jarvis, …" → Jarvis'e döner
        ultron.dokun()
    u = ultron.aktif()
    text = re.sub(r"^\s*(hey )?[uüoa]ltr[oa]n\b[\s,.:!?]*", "", text, flags=re.I) or "Jarvis"
    r = _route(text, phone, from_model)
    if r is not None and u:
        r.speak = ultron.sade(r.speak)
    if r is not None and not phone:
        from jarvis.modules import kisisel

        if r.intent in kisisel.OZEL and kisisel.misafir():
            r.speak = "Ekrana yazdım."
    return r


def _route(text: str, phone: bool = False, from_model: bool = False) -> RouterReply | None:
    """from_model: cümleyi Claude yazdı (`run` alanı) → güç ve ekran görevi önce sorulur."""
    # Boşluklar önce sadeleşir: 800 art arda boşluk _THEN'i ~20 sn kilitliyordu (tüm sunucu dururdu)
    text = re.sub(r"\s+", " ", text).strip()
    if not _ANSWER.match(_clean(text)):
        from jarvis.router import pending

        pending.clear()  # "bilgisayarı kapat" → "saat kaç" → "evet" artık kapatmaz
    from jarvis.router import zamanli

    # Soru kendi içinde başka komutlar içerebilir. Tamamını tek parça tut.
    from jarvis.modules import kurul
    if (s := kurul.soru(text)) is not None:
        if from_model:
            return _say("kurul", "Kurula sor deyip ardından sorunu söyle.")
        return _say("kurul", *kurul.sor(s, phone))
    from jarvis.modules import haber
    t = _clean(text)
    if t in (haber.EKRAN, "bunu telefona gönder"):
        if phone or from_model:
            return _say("haber", "Göndermek için PC’de doğrudan komut ver.")
        if t == haber.EKRAN:
            return _say("haber", haber.gonder())
        return _say("haber", haber.islem("send"))
    if not phone and not from_model and haber.suruyor():
        if t == "dur":
            haber.dur()
            return _say("haber", "Bülteni durdurdum.")
        if t in haber.KOMUT:
            return _say("haber", haber.islem(haber.KOMUT[t]))
        haber.dur()
    z = zamanli.dene(text, phone, from_model)  # kalıplardan önce: "5 dakika sonra Tarkan çal" hemen çalmasın
    if z is not None:
        return z
    parts = [p.strip() for p in _THEN.split(text) if p.strip()]
    if 2 <= len(parts) <= MAX_PARTS and all(_planned(p) for p in parts):
        replies = []
        for p in parts:
            r = _route_one(p, phone, from_model)
            replies.append(r or _say("olmadi", f"Şunu yapamadım: {p}."))
        urls = [u for r in replies for u in (r.urls or [])] or None
        return RouterReply(replies[0].intent, " ".join(r.speak for r in replies), "\n".join(r.display for r in replies),
                           next((r.action for r in replies if r.action), None), urls)
    return _route_one(text, phone, from_model)


def tek_komut(text: str, phone: bool = False) -> RouterReply | None:
    """Komut listesinden seçilmiş iş (router/liste.py): bölünmez, ajana not olarak eklenmez."""
    from jarvis.modules import ultron

    _ctx.set({"phone": phone, "model": True, "text": text})
    t = _clean(text)
    r = _match(t)
    for v in _variants(t) if r is None else []:
        r = r or _match(v)
    if r is not None and ultron.aktif():
        r.speak = ultron.sade(r.speak)
    return r


_DUZELTME = re.compile(r"^(?:hayır|yok|öyle|onu|onun|bunu|şunu|orada|oraya|biraz|daha|değil|ama|yanlış|bir de|önce|sonra|tamam)\b")


def _route_one(text: str, phone: bool = False, from_model: bool = False) -> RouterReply | None:
    _ctx.set({"phone": phone, "model": from_model,
              "text": re.sub(rf"^\s*(hey )?{NAME}\b[,:]?\s*", "", text, flags=re.I).strip()})
    t = _clean(text)
    if not t:
        return _say("ping", "Buradayım Deniz.") if normalize(text) else _say("bos", "Bir şey yazmadın.")
    reply = _match(t)
    if reply is None:
        for v in _variants(t):
            reply = _match(v)
            if reply is not None:
                break
    if reply is None and len(t.split()) >= 2:
        # Ajan görev üzerindeyken kalıba uymayan cümle bir düzeltmedir: göreve eklenir (Skydive raporu B2)
        from jarvis.agent import core as agent

        # Ayrı bir istek ("memelileri anlat") göreve eklenmez, Claude'a gider; o görevin sürdüğünü bilir (25 Ara: soru yutulmuştu)
        if agent.running() and re.search(r"^(?:\S+ ){0,4}(?:durdur|bırak|vazgeç)$", t):
            agent.stop()
            return _say("ajan", "Durdum.")
        if agent.running() and _DUZELTME.match(t) and agent.add_note(_original["text"] or text):
            return _say("ajan", "Tamam, göreve ekledim.")
    return reply


def _match(t: str) -> RouterReply | None:
    from jarvis.router.liste import BEKCI

    if t in BEKCI:
        from jarvis.modules import bekci, posta

        try:
            return _say("bekci", *bekci.komut(BEKCI[t]))
        except posta.PostaHata as e:
            return _say("bekci", str(e))
    for _name, pattern, handler in INTENTS:
        if pattern.search(t):
            reply = handler(t)
            if reply is not None:
                return reply
    return None
