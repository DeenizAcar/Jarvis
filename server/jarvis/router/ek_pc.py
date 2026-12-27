"""Yönlendirici ek kalıpları: pc. intents.py kendiliğinden toplar; her sohbet yalnız kendi dosyasını düzenler.

INTENTS: (isim, derlenmiş kalıp, işleyici) — intents.INTENTS ile aynı biçim. Kalıp normalize edilmiş cümleye uygulanır.
EVET: {pending türü: işleyici(data) -> RouterReply} — "evet" denince çağrılır (router/pending.ask(tür, **data)).
isler(s): APScheduler'a iş ekler.   sonra(soru, cevap): Claude'la her sohbet cevabından sonra arka planda çağrılır.

PC kamerası, bakım (geçici dosyalar, açılış programları, geri dönüşüm kutusu) ve uygulama süresi.
"""

from __future__ import annotations

import re
from datetime import date, timedelta

from jarvis.modules import bakim, kamera, sure


def _say(intent: str, text: str, display: str | None = None):
    from jarvis.router import intents  # intents bu dosyayı içe aktarıyor

    return intents._say(intent, text, display)


def _ctx() -> dict:
    from jarvis.router import intents

    return intents._ctx.get()


def _ultron() -> bool:
    from jarvis.modules import ultron

    return ultron.aktif()


def _onayla(intent: str, soru: str, is_: str, **data):
    """Jarvis modunda önce sorar; Ultron'da doğrudan yapar (cümleyi Claude çevirdiyse de: 25 Ara, Deniz "ödeme dışında onay istemesin")."""
    from jarvis.modules import ultron
    from jarvis.router import pending

    if ultron.aktif():
        return EVET[is_](data)
    pending.ask(is_, **data)
    return _say(intent, soru)


# ── Kamera ──

def _kamera(t: str):
    c = _ctx()
    if c["phone"]:
        return None  # telefondan soruluyorsa PC kamerası değil
    soru = c["text"] or t
    from jarvis.modules import canli

    if r := canli.sor(soru):  # kamera zaten açık: ikinci kez açılamaz
        return _say("kamera", *r[1:])
    if c["model"] and not _ultron():  # kamerayı yalnız Deniz'in sözü açar
        from jarvis.router import pending

        pending.ask("kamera", soru=soru)
        return _say("kamera", "Bilgisayarın kamerasıyla bakayım mı?")
    return _say("kamera", *kamera.bak(soru))


def _kamera_evet(d: dict):
    return _say("kamera", *kamera.bak(d["soru"]))


# ── Bakım ──

def _temp(_: str):
    kok = bakim.temp_koku()
    if kok is None:
        return _say("bakim", "Geçici dosya klasörünü bulamadım.")
    dosyalar, _k = bakim.tara(kok)
    if not dosyalar:
        return _say("bakim", "Temizlenecek eski geçici dosya yok.")
    ozet = f"{len(dosyalar)} dosya, yaklaşık {bakim.boyut(sum(b for _, b in dosyalar))}"
    return _onayla("bakim", f"Geçici klasörde 24 saatten eski {ozet} var. Kalıcı olarak sileyim mi?", "temp_temizle")


def _temp_evet(_: dict):
    n, bayt, atlanan = bakim.temizle()
    ek = f" {atlanan} dosya kullanımda olduğu için kaldı." if atlanan else ""
    return _say("bakim", f"{n} geçici dosya silindi, {bakim.boyut(bayt)} yer açıldı.{ek}")


def _acilis_liste(_: str):
    g = bakim.girdiler()
    acik = [bakim.guzel_ad(x["ad"]) for x in g if x["acik"]]
    kapali = [bakim.guzel_ad(x["ad"]) for x in g if not x["acik"]]
    if not g:
        return _say("acilis", "Hesabının açılış listesi boş.")
    metin = f"Açılışta {len(acik)} program açılıyor: {', '.join(acik)}." if acik else "Açılışta açılan program yok."
    ek = f"\nKapalı olanlar: {', '.join(kapali)}." if kapali else ""
    return _say("acilis", metin, metin + ek)


def _acilis(t: str, ac: bool, x: str):
    bulunan = bakim.bul(x)
    if not bulunan:
        adlar = ", ".join(bakim.guzel_ad(g["ad"]) for g in bakim.girdiler()) or "hiçbiri"
        return _say("acilis", f"Açılış listende {x} diye bir şey yok.", f"Açılış listende {x} yok. Olanlar: {adlar}.")
    if len(bulunan) > 1:
        return _say("acilis", "Birden çok eşleşti: " + ", ".join(bakim.guzel_ad(g["ad"]) for g in bulunan)
                    + ". Hangisi?")
    g = bulunan[0]
    ad = bakim.guzel_ad(g["ad"])
    if not ac and bakim.jarvis_mi(g):
        return _say("acilis", "Kendimi açılıştan kaldırmıyorum.")
    if g["acik"] == ac:
        return _say("acilis", f"{ad} zaten açılışta {'açılıyor' if ac else 'kapalı'}.")
    soru = f"{ad} bilgisayar açılınca {'yine açılsın' if ac else 'artık açılmasın'}, öyle mi?"
    return _onayla("acilis", soru, "acilis", tur=g["tur"], ad=g["ad"], ac=ac)


def _acilis_evet(d: dict):
    ad = bakim.guzel_ad(d["ad"])
    if not bakim.acilis_yaz(d["tur"], d["ad"], d["ac"]):
        return _say("acilis", f"{ad} için açılış ayarını değiştiremedim.")
    return _say("acilis", f"{ad} {'yine açılışta açılacak' if d['ac'] else 'artık açılışta açılmayacak'}.")


_KAPAT_P = re.compile(r"^(?:açılışta (?P<a>.+?)|(?P<b>.+?) (?:bilgisayar )?(?:açılışta|açılırken|başlangıçta))(?: artık)? "
                      r"(?:açılmasın|başlamasın|çalışmasın)(?: artık)?$")
_AC_P = re.compile(r"^(?P<b>.+?) (?:bilgisayar )?(?:açılışta|açılırken|başlangıçta) (?:yine|tekrar|yeniden) "
                   r"(?:açılsın|başlasın|çalışsın)$|^(?P<a>.+?) (?:yine|tekrar|yeniden) açılışta (?:açılsın|başlasın)$")


def _acilis_degis(kalip: re.Pattern, ac: bool):
    def f(t: str):
        m = kalip.match(t)
        x = (m.group("a") or m.group("b")).strip()
        return None if len(x.split()) > 4 else _acilis(t, ac, x)
    return f


def _cop(_: str):
    d = bakim.cop_durumu()
    if d is None:
        return _say("bakim", "Geri dönüşüm kutusunu okuyamadım.")
    if not d[0]:
        return _say("bakim", "Geri dönüşüm kutusu zaten boş.")
    return _onayla("bakim", f"Geri dönüşüm kutusunda {d[0]} öğe ({bakim.boyut(d[1])}) var. Kalıcı olarak sileyim mi?",
                   "cop_bosalt")


def _cop_evet(_: dict):
    ok = bakim.cop_bosalt()
    return _say("bakim", "Geri dönüşüm kutusu boşaltıldı." if ok else "Geri dönüşüm kutusunu boşaltamadım.")


# ── Uygulama süresi ──

def _aralik(soz: str) -> tuple[date, date, str]:
    b = date.today()
    if soz == "dün":
        return b - timedelta(days=1), b - timedelta(days=1), "Dün"
    if soz == "bu hafta":
        return b - timedelta(days=b.weekday()), b, "Bu hafta"
    return b, b, "Bugün"


def _bos(etiket: str):
    ek = "" if sure.acik() else " Süre takibi kapalı."
    return _say("sure", f"{etiket} için süre kaydı yok.{ek}")


_ZAMAN = r"(?P<z>bugün|dün|bu hafta)"
_EN = re.compile(rf"^{_ZAMAN} (?:(?:bilgisayarda|pcde) )?(?:en (?:çok|fazla) (?:neye baktım|ne(?:yi)? kullandım|"
                 rf"hangi (?:programı|uygulamayı) kullandım|nede vakit geçirdim)|(?:bilgisayarda )?neye ne kadar baktım)$")
_OYUN = re.compile(rf"^{_ZAMAN} (?:ne kadar|kaç saat) oyun oynadım$")
_PROG = re.compile(rf"^{_ZAMAN} (?:ne kadar|kaç saat) (?P<x>.+?) (?:kullandım|oynadım|baktım|açıktı)$"
                   rf"|^(?P<x2>.+?) {_ZAMAN.replace('z', 'z2')} (?:ne kadar|kaç saat) (?:kullandım|oynadım)$")


def _en(t: str):
    bas, son, etiket = _aralik(_EN.match(t).group("z"))
    d = sure.toplam(bas, son)
    birlesik: dict[str, float] = {}
    for ad, sn in d.items():
        birlesik[sure.guzel(ad)] = birlesik.get(sure.guzel(ad), 0) + sn
    sirali = sorted(birlesik.items(), key=lambda x: -x[1])[:5]
    if not sirali:
        return _bos(etiket)
    ad, sn = sirali[0]
    liste = "\n".join(f"- {a}: {sure.metin(s)}" for a, s in sirali)
    return _say("sure", f"{etiket} en çok {ad}: {sure.metin(sn)}.", f"{etiket}:\n{liste}")


def _oyun(t: str):
    bas, son, etiket = _aralik(_OYUN.match(t).group("z"))
    oyunlar = sorted(((a[1:], s) for a, s in sure.toplam(bas, son).items() if a.startswith("*")), key=lambda x: -x[1])
    if not oyunlar:
        return _say("sure", f"{etiket} oyun süresi kaydım yok." + ("" if sure.acik() else " Süre takibi kapalı."))
    metin = f"{etiket} toplam {sure.metin(sum(s for _, s in oyunlar))} oyun oynadın."
    return _say("sure", metin, metin + "\n" + "\n".join(f"- {a}: {sure.metin(s)}" for a, s in oyunlar))


def _prog(t: str):
    m = _PROG.match(t)
    x, z = m.group("x") or m.group("x2"), m.group("z") or m.group("z2")
    bas, son, etiket = _aralik(z)
    d = sure.toplam(bas, son)
    q = bakim._sade(x)
    adlar = {q, *(q[: -len(e)] for e in ("yi", "yu", "i", "u") if q.endswith(e) and len(q) > len(e) + 2)}
    esit = lambda ad: bakim._sade(sure.guzel(ad)) in adlar or bakim._sade(ad) in adlar  # noqa: E731
    bulunan = [a for a in d if esit(a)]
    if not bulunan:
        bilinen = [a for a in sure.ADLAR if esit(a)]
        if not bilinen:
            return None  # "bugün ne kadar su kullandım" süre sorusu değil
        return _say("sure", f"{etiket} {sure.guzel(bilinen[0])} kullandığını görmedim.")
    return _say("sure", f"{etiket} {sure.guzel(bulunan[0])}: {sure.metin(sum(d[a] for a in bulunan))}.")


def _takip(t: str):
    ac = t.endswith(("aç", "başlat"))
    sure.ayarla(ac)
    return _say("sure", "Süre takibi açık." if ac else "Süre takibini kapattım.")


def _sil(_: str):
    return _onayla("sure", "Bütün uygulama süresi kayıtlarını sileyim mi? Geri alınamaz.", "sure_sil")


def _sil_evet(_: dict):
    sure.sil()
    return _say("sure", "Süre kayıtlarını sildim.")


_KISA = re.compile(r"^(?:bu |şu |öndeki |açık )?(?:(?P<a>sekmeyi kapat|kapanan sekmeyi (?:geri )?aç|yeni sekme aç|sonraki sekme|önceki sekme|sayfayı yenile|önceki sayfa|sonraki sayfa|"
                   r"aşağı kaydır|yukarı kaydır|esc bas|pencereyi (?:büyüt|küçült|eski boyutuna getir))|(?P<e>sonraki sekmeye geç|önceki sekmeye geç|sayfayı aşağı kaydır|"
                   r"sayfayı yukarı kaydır|tam ekran yap|esc ?(?:ye|e) bas|sekmeyi geri aç|kapat sekmeyi|"
                   r"(?:(?:bana|bir|bi|tane|başka|boş|yeni) )+sekme aç))$")
_ES = {"sonraki sekmeye geç": "sonraki sekme", "önceki sekmeye geç": "önceki sekme", "sayfayı aşağı kaydır": "aşağı kaydır", "sayfayı yukarı kaydır": "yukarı kaydır",
       "tam ekran yap": "pencereyi büyüt", "sekmeyi geri aç": "kapanan sekmeyi aç", "kapat sekmeyi": "sekmeyi kapat"}


def _kisayol(t: str):
    from jarvis.modules import kisayol

    m = _KISA.match(t)
    ad = (m.group("a") or "").replace("sekmeyi geri aç", "sekmeyi aç") or ("yeni sekme aç" if (m.group("e") or "").endswith(" sekme aç") else _ES.get(m.group("e"), "esc bas"))
    return _say("kisayol", kisayol.yap(ad))


_SUREKLI = {"ve", "hafif", "hafifçe", "usulca", "usul", "ağır", "sayfa", "sürekli", "devamlı", "durmadan", "otomatik", "yavaş", "yavaşça", "hızlı", "hızlıca", "aşağı", "aşağıya", "yukarı", "yukarıya", "doğru", "kaydır", "kay",
            "sayfayı", "sayfada", "ekranı", "şekilde", "bir", "biraz", "iki", "üç", "kat", "katı", "buçuk", "hızla", "hızlanarak", "yavaşlayarak", "kaydırma", "kaydırmaya", "devam", "et", "başla"}


def _kaydir(t: str):
    from jarvis.modules import kisayol

    s = set(t.split())
    if s & {"kaydırma", "kaydırmaya"} and not ({"devam", "et"} <= s or "başla" in s):  # "aşağı kaydırma" = kaydırma!
        return None
    if not s <= _SUREKLI or not s & {"devam", "başla", "hızlı", "hızlıca", "hızla", "hızlanarak", "sürekli", "devamlı", "durmadan", "otomatik", "yavaş", "yavaşça", "hafifçe", "usulca"}:
        return None
    return _say("kaydir", kisayol.kaydir(1 if s & {"yukarı", "yukarıya"} else -1, 0 if s & {"yavaş", "yavaşça", "hafif", "hafifçe", "usulca", "usul", "ağır"} else 3 if s & {"hızlı", "hızlıca", "hızla", "hızlanarak"} else 1))


def _kaydir_hiz(t: str):
    from jarvis.modules import kisayol

    soz = kisayol.kaydir_hiz((-1 if "yavaş" in t else 1) * (2 if re.search(r"\b(?:üç|dört|[34])\b.* kat", t) else 1))
    return _say("kaydir", soz) if soz else None


def _kaydir_dur(_: str):
    from jarvis.agent import core
    from jarvis.modules import kisayol

    vardi = kisayol.kaydir_dur()
    if core.running():
        core.stop()
        vardi = True
    return _say("kaydir", "Durdum." if vardi else "Zaten kaydırmıyorum.")


def _ayni(t: str):
    from jarvis.modules import kisayol
    from jarvis.router import intents

    m = _AYNI.match(t)
    izin = kisayol.AYNI.set(True)
    try:
        return intents._match(f"{m.group('x') or m.group('y')} aç")
    finally:
        kisayol.AYNI.reset(izin)


def _video(t: str):
    from jarvis.agent import core
    from jarvis.modules import kisayol

    soz = kisayol.video(t)
    if soz and "dur" in t.replace("video", "") and core.running():  # "videoyu durdur": video açmaya uğraşan görev de bırakılsın
        core.stop()
    return _say("video", soz) if soz else None


def _sar(t: str):
    from jarvis.modules import kisayol

    m = _SAR.match(t)
    soz = kisayol.video_sar(int(m.group("n")), not m.group("y").startswith("g"))
    return _say("video", soz) if soz else None


_VIDEO_SOZ = {"hadi", "bana", "ekrandaki", "ekrandan", "buradaki", "buradan", "şuradan", "oradan", "videolardan", "videolarından", "herhangi", "rastgele", "bir", "tane",
              "tanesini", "tanesine", "birini", "birine", "başka", "video", "videoya", "ilk", "artık", "lütfen", "aç", "oynat", "tıkla", "seç", "izle", "youtubedan"}


def _video_ac(t: str):
    from jarvis.modules import kisayol

    if not set(t.split()) <= _VIDEO_SOZ:
        return None
    soz = kisayol.video_ac("rastgele" in t or "başka" in t)
    return _say("video", soz) if soz else None


# Ekranda görünene adıyla tıklama (modules/tikla.py). Bulunamazsa: Deniz söylediyse Claude'a kalır, Claude seçtiyse ajan yapar
_TIKLA = re.compile(r"^(?P<ac>(?:(?:bu |şu )?videonun )?açıklama(?:s[ıi]n[ıi]|lar[ıi]n[ıi]|lar[ıi]|y[ıi]) (?:aç|göster)(?: videonun| videomu)?)$"
                    r"|^(?P<v>.{3,80}?) (?:(?:başlıklı|adlı|isimli|yazan|diye)(?: bir)?(?: tane)? video(?:yu|ya|su|sunu)?|videosu(?:nu|na)) (?:aç|oynat|izle|tıkla|gir)$"
                    r"|^(?P<t>.{3,80}?) tıkla$|^(?P<b>.{3,60}? (?:düğmesine|butonuna)) bas$")


def _tikla(t: str):
    from jarvis.modules import tikla
    from jarvis.router import intents

    m = _TIKLA.match(t)
    x = m.group("v") or m.group("t") or m.group("b") or ""
    if re.search(r"\b(?:sağ|çift|iki kez|kere|sonra)\b", x):
        return None
    aciklama = bool(m.group("ac")) or bool(re.match(r"^(?:ekrandaki )?(?:video\w* )?açıklama\w*(?: yazısına)?$", x))
    soz = tikla.tikla(x, bool(m.group("v")), aciklama) or (tikla.tikla(x, True) if intents._original["model"] and not aciklama else None)
    if soz:
        return _say("tikla", soz)
    return intents._ajan(f"bilgisayarda {t}") if intents._original["model"] else None


_NO = {"ilk": 1, "birinci": 1, "ikinci": 2, "üçüncü": 3, "dördüncü": 4, "beşinci": 5, "altıncı": 6, "yedinci": 7, "sekizinci": 8, "son": 9, "en son": 9}


def _sekme_no(t: str):
    from jarvis.modules import kisayol

    n = _SEKME_NO.match(t).group("n")
    return _say("kisayol", kisayol.sekme_no(_NO.get(n) or int(n)))


# "otuz saniye ileri al" bazen "otuz saniyeleri al" duyuluyor
_SAR = re.compile(r"^(?:videoyu |videoda )?(?P<n>\d{1,3}) saniye ?(?P<y>i?leri|geri)(?:ye|ye doğru)? (?:al|sar|git|atla)$")
_SEKME_NO = re.compile(r"^(?:(?:chrome|chromeun|chromeda|tarayıcının|tarayıcıda) )?(?P<n>ilk|birinci|ikinci|üçüncü|dördüncü|beşinci|altıncı|yedinci|sekizinci|son|en son|[1-8]) "
                       r"sekme(?:ye|sine)(?: geri)? (?:dön|geç|git|gel)$")


# "Chrome'a geri gel": penceresi neredeyse orada öne gelir (25 Ara: ana monitöre taşınmıştı). Açık değilse Claude'a kalır
_PENCERE = re.compile(r"^(?P<x>.{2,30}?) (?:penceresine |uygulamasına )?(?:geri )?(?:gel|dön|geç)$")


def _pencere_boyut(t: str):
    """"Chrome'u küçült" (27 Ara: Claude'a gidip 8 sn sürmüştü)."""
    from jarvis.modules import commands

    m = _BOYUT.match(t)
    ad = commands.pencere_boyut(m.group("x"), 6 if m.group("f") == "küçült" else 3)
    return _say("pencere", f"{ad} penceresini {'küçülttüm' if m.group('f') == 'küçült' else 'büyüttüm'}.") if ad else None


_BOYUT = re.compile(r"^(?!.*\b(?:pencere|yazı|sayfa|küre|ekran|resim|resmi)\w*)(?P<x>\S+(?: \S+){0,2}?[ıiuü]) (?P<f>küçült|büyüt)$")
_SITE_KAPAT = re.compile(r"^(?P<x>youtube|netflix|twitch|reddit|instagram|gmail|trendyol|hepsiburada|linkedin)(?:yi|yı|yu|i|ı|u|ü)? kapat$")


def _site_kapat(t: str):
    from jarvis.modules import kisayol

    x = _SITE_KAPAT.match(t).group("x")
    return _say("kisayol", kisayol.site_kapat(x) or f"{'YouTube' if x == 'youtube' else x.capitalize()} şu an önde görünen bir sekmede değil. Sekmesine geçersen kapatırım.")


_CIPLAK_MON = re.compile(r"^(?:(?:onu|bunu|şunu|şimdi|tamam) )*(?P<m>yan|ana|ön|öbür|diğer|sol|sağ|ikinci|birinci) (?:monitöre|monitörüme|ekrana|ekranıma) (?:taşı|al|at|geçir|götür)$")


def _son_monitor(t: str):
    """"Spotify'ı ön monitöre taşı" → "yan monitöre taşı": az önce sözü geçen uygulama (27 Ara: ekran görevi teklif ediyordu)."""
    from jarvis.router import ek_gunluk, intents

    niyet, metin = ek_gunluk._son_is()
    x = re.match(r"(?:Açtım|Başlattım): (.+?)(?: ama .*|\.?)$|(.+?) zaten açıktı|(.+?) (?:ana|yan) monitörde\.$|(.+?) önde\.$", metin) if niyet in ("uygulama", "yerlesim") else None
    ad = next((g for g in x.groups() if g), "") if x else ""
    return intents._match(f"{intents.normalize(ad)} {_CIPLAK_MON.match(t).group('m')} monitöre taşı") if ad and "," not in ad else None


def _onde(r) -> str:
    return f"{r.ad} önde." if r.durum == "onde" else f"{r.ad} açık ama öne getiremedim."


def _pencereye(t: str):
    from jarvis.modules import commands

    x = _PENCERE.match(t).group("x")
    if len(x.split()) > 3 or re.search(r"\b(?:sekme|sayfa|monitör|ekran|mod|şarkı|video|jarvis|ultron)\w*", x):
        return None
    ad = commands.bring_existing(x)
    return _say("uygulama", _onde(ad)) if ad else None


def _gorev_ek(t: str):
    from jarvis.agent import core

    return _say("ajan", "Tamam, göreve ekledim." if core.add_note(t.removeprefix("göreve ekle ")) else "Şu an süren bir görev yok.")


_AYNI = re.compile(r"^(?:aynı|bu|şu anki|açık olan) sekmede (?P<y>(?!yeni\b).+?) aç$|^(?P<x>(?!yeni\b).+?) (?:aynı|bu|şu anki|açık olan) sekmede aç$")


def _pano(_: str):
    from jarvis.modules import kisayol

    return _say("pano", kisayol.pano())


INTENTS: list = [
    ("kaydir", re.compile(r"^(?=.*\b(?:kaydır|kay)$|.*\bkaydır\b|.*\bkaydırma(?:ya)? (?:devam et|başla)$)(?=.*\b(?:aşağı|yukarı)).+$"), _kaydir),
    ("kaydir", re.compile(r"^(?:(?:biraz|daha|çok|iyice|şimdiki|şu anki|haline|halinin|halinden|hızını|hızının|kaydırmayı|onu|bunu|bir|iki|üç|dört|buçuk|\d(?:[.,]\d)?|kat|katı|katına|kadar) )*(?:hızlı|hızlan|hızlandır|yavaş|yavaşla|yavaşlat)(?: kaydır)?$"), _kaydir_hiz),
    ("kaydir", re.compile(r"^(?:tamam |artık )?(?:kaydırmayı (?:durdur|bırak|kes|kapat)|kaydırma)(?: artık)?$"), _kaydir_dur),
    ("ayni_sekme", _AYNI, _ayni),
    ("video", re.compile(r"^(?:bu |şu )?(?:videoyu|videoya|video) (?P<f>durdur|duraklat|devam et|devam ettir|oynat|başlat)$|^(?:durdur|duraklat|oynat) (?:bu |şu )?videoyu$"), _video),
    ("video", _SAR, _sar),
    ("video", re.compile(r"^(?=.*\b(?:video\w*|bir tanesin[ie]|birini|birine)\b).+ (?:aç|oynat|tıkla|seç|izle)(?: artık| lütfen)?$"), _video_ac),
    ("tikla", _TIKLA, _tikla),
    ("kisayol", _SEKME_NO, _sekme_no),
    ("pencereye", _PENCERE, _pencereye),
    ("pencere", _BOYUT, _pencere_boyut),
    ("kisayol", _SITE_KAPAT, _site_kapat),
    ("yerlesim", _CIPLAK_MON, _son_monitor),
    ("ajan_ek", re.compile(r"^göreve ekle .+$"), _gorev_ek),
    ("pano", re.compile(r"^(?:jarvis'?i?n? |ultron'?u?n? |senin )?(?:hud|hud'?u|panoyu|pano|panonu|panelini)(?: ekranını)? (?:aç|göster|getir)$"), _pano),
    ("kisayol", _KISA, _kisayol),
    ("kamera", re.compile(r"^(?!.*\b(?:deme|demedim|dedi|dediğimde|bakma)\b)(?:(?:şu )?elimdeki(?: şey)? (?:ne|nedir)(?: bu)?"
                          r"|elimde (?:ne var|tuttuğum (?:şey )?(?:ne|nedir))"
                          r"|(?:kameraya|kameradan) (?:bir |bi )?bak(?: .+)?)$"), _kamera),
    ("bakim", re.compile(r"^(?:(?:bilgisayardaki|pcdeki) )?(?:geçici|temp) dosyalar(?:ı|ını)? (?:temizle|sil)$"
                         r"|^temp klasörünü temizle$"), _temp),
    ("acilis", re.compile(r"^(?:bilgisayar )?(?:açılışta|açılırken|başlangıçta) (?:neler|ne|hangi (?:programlar|uygulamalar)) "
                          r"(?:açılıyor|başlıyor|çalışıyor)$|^(?:açılış|başlangıç) (?:programları|uygulamaları)"
                          r"(?:nı (?:göster|söyle)| neler)?$"), _acilis_liste),
    ("acilis", _KAPAT_P, _acilis_degis(_KAPAT_P, False)),
    ("acilis", _AC_P, _acilis_degis(_AC_P, True)),
    ("bakim", re.compile(r"^(?:geri dönüşüm|çöp) kutusunu (?:boşalt|temizle)$"), _cop),
    ("sure", _EN, _en),
    ("sure", _OYUN, _oyun),
    ("sure", _PROG, _prog),
    ("sure", re.compile(r"^(?:uygulama )?süre takibini (?:kapat|durdur|aç|başlat)$"), _takip),
    ("sure", re.compile(r"^(?:uygulama )?süre kayıtlarını (?:sil|temizle|sıfırla)$"), _sil),
]
EVET: dict = {"kamera": _kamera_evet, "temp_temizle": _temp_evet, "acilis": _acilis_evet, "cop_bosalt": _cop_evet,
              "sure_sil": _sil_evet}


def isler(s) -> None:
    sure.baslat()


def sonra(soru: str, cevap: str) -> None:
    pass
