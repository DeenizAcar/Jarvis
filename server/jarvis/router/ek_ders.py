"""Yönlendirici ek kalıpları: ders kaydı, belgelere soru, sınav, konu takibi, İndirilenler düzeni, yazıya tıklama, canlı kamera (24 Ara).

Biçim ek_pc.py ile aynı: INTENTS, EVET, isler, sonra. Kayıt ve kamera yalnız Deniz'in sözüyle başlar (cümleyi Claude yazdıysa sorulur).
"""

from __future__ import annotations

import re
import time
from datetime import datetime, timedelta
from pathlib import Path

from jarvis.modules import belge, canli, ders, dosya, duzen, sinav, takip
from jarvis.router.ek_pc import _ctx, _say


def _ultron() -> bool:
    from jarvis.modules import ultron

    return ultron.aktif()


def _onayla(intent: str, soru: str | tuple[str, str], is_: str, **data):
    """Jarvis modunda önce sorar; Ultron'da doğrudan yapar (cümleyi Claude çevirdiyse de: 25 Ara, Deniz "ödeme dışında onay istemesin")."""
    from jarvis.modules import ultron
    from jarvis.router import pending

    if ultron.aktif():
        return EVET[is_](data)
    pending.ask(is_, **data)
    return _say(intent, *((soru,) if isinstance(soru, str) else soru))


def _asil(kalip: str) -> str | None:
    """Konu adı Deniz'in yazdığı biçimiyle ("Unity 6"): kalıp özgün cümlede de denenir."""
    m = re.search(kalip, _ctx().get("text") or "", re.I)
    return m.group(1).strip(" ,.:;\"'“”") if m else None


# ── Ders kaydı ──
_KAYDET = re.compile(r"^(?:şimdi )?(?:(?P<ad>(?!(?:bu|şu|o|son|bugünkü|yarınki|ilk)\b).{2,30}?) )?ders(?:i|ini) (?:kaydet|kayda al|kaydetmeye başla)$"
                     r"|^(?:bu |şu )?dersi (?:kaydet|kayda al|kaydetmeye başla)$|^ders kayd(?:ını|ı) (?:başlat|aç)$")


def _kaydet(t: str):
    c = _ctx()
    if c["phone"]:
        return _say("ders", "Telefondan ders kaydı için Jarvis uygulamasını güncellemen gerekiyor.")
    ad = (_KAYDET.match(t).group("ad") or "").strip()
    ad = ad[:1].replace("i", "İ").upper() + ad[1:]
    if c["model"] and not _ultron():
        from jarvis.router import pending

        pending.ask("ders_kaydet", ad=ad)
        return _say("ders", "Dersi kaydetmeye başlayayım mı?")
    return _say("ders", ders.basla(ad))


def _bitir(_: str):
    s = ders.durdur()
    return _say("ders", s) if s else None


def _ders_durum(_: str):
    return _say("ders", *ders.anlat())


_NOT_AC = re.compile(r"^(?:son )?(?:(?P<ad>.{2,30}?) )?ders(?:in|inin|imin)? not(?:u|unu|umu|larını|larımı) (?:aç|göster)$")


def _not_ac(t: str):
    x = ders.bul(_NOT_AC.match(t).group("ad") or "")
    if not x:
        return _say("ders", "Öyle bir ders notu bulamadım.")
    return _say("ders", dosya.ac(Path(x["not"])))


def _ses_sil(_: str):
    v = ders.sesler()
    if not v:
        return _say("ders", "Silinecek ders sesi yok.")
    mb = sum(p.stat().st_size for p in v) / 2**20
    return _onayla("ders", f"{len(v)} dersin ses kaydını ({mb:.0f} MB) kalıcı olarak sileyim mi? Yazılı notların kalır.", "ders_sil")


# ── Belgelere soru ──
_NEREDE = re.compile(r"^(?P<k>.+?) (?:hangi|kaçıncı) (?:slaytta|slaydda|slaytlarda|sayfada|sayfalarda|pdfte|pdfde|belgede|ders notunda|notta|slaytındaydı|sayfadaydı)"
                     r"(?: (?:geçiyor|geçiyordu|anlatılıyor|anlatılıyordu|var|vardı|yazıyor|yazıyordu))?$")
_BELGE = re.compile(r"^(?:ders )?(?:not|belge|slayt|pdf|kitap)(?:larım|lerim|larımda|lerimde|larımdan|lerimden|larıma göre|lerime göre|larda|lerde|lara göre|lere göre)"
                    r"(?<=da|de|an|en|re) (?P<k>.{4,})$")


def _nerede(t: str):
    k = _NEREDE.match(t).group("k")
    return _say("belge", *belge.nerede(k)) if belge._kokler(k) else None


def _belge(t: str):
    k = _BELGE.match(t).group("k")
    return _say("belge", *belge.sor(k)) if belge._kokler(k) else None


def _sayfa_ac(_: str):
    s = belge.sayfayi_ac()
    return _say("belge", s) if s else None


def _belge_oku(_: str):
    n, kalan = belge.guncelle(sure=20)
    d, s = belge.sayi()
    ek = f" {kalan} belge arka planda sürüyor." if kalan else ""
    return _say("belge", f"{n} yeni belge okudum. Toplam {d} belge, {s} sayfa hazır.{ek}")


# ── Sınav ──
_SINA = re.compile(r"^(?:beni )?(?P<k>.+?)(?: konusundan| notlarımdan| notlarından| dersinden)? (?:beni )?(?:sına|test et|sınav yap)$")
_CEVAP = re.compile(r"^(?:bence |cevap |cevabım )?(?:(?P<h>[abcd]|be|ce|de)(?: şıkkı| olsun| diyorum)?|(?P<s>birinci|ikinci|üçüncü|dördüncü)(?: şık| olan)?"
                    r"|(?P<b>bilmiyorum|pas|geç|bunu geç|fikrim yok))$")


def _sina(t: str):
    m = _SINA.match(t)
    k = m.group("k").strip()
    if "beni" not in t.split() and "konusundan" not in t and "not" not in t:
        return None  # "programı test et" bizim işimiz değil
    if not belge._kokler(k):
        return _say("sinav", "Hangi konudan? \"Beni kalıtımdan sına\" gibi söyle.")
    return _say("sinav", *sinav.basla(k))


def _cevap(t: str):
    m = _CEVAP.match(t)
    i = None if m.group("b") else {"a": 0, "b": 1, "be": 1, "c": 2, "ce": 2, "d": 3, "de": 3, "birinci": 0, "ikinci": 1, "üçüncü": 2,
                                   "dördüncü": 3}[m.group("h") or m.group("s")]
    r = sinav.cevapla(i)
    return _say("sinav", *r) if r else None


def _soru_tekrar(_: str):
    r = sinav.tekrar()
    return _say("sinav", *r) if r else None


def _sinav_bitir(_: str):
    s = sinav.bitir()
    return _say("sinav", s) if s else None


# ── Konu takibi ──
_TAKIP = re.compile(r"^(?:(?:şunu|bunu|şu konuyu) takip et (?P<a>.+)|(?P<b>.+?) takip et)$")
_TAKIP_YOK = re.compile(r"^(?:beni|onu|bunu|şunu|kargo\w*|ödev\w*|not\w*|süre\w*|uyku\w*|kilo\w*|mail\w*)\b|(?:gram|tiktok|twitter|youtube|spotify|twitch|x|facebook)(?:da|de|ta|te)\b")
_BIRAK = re.compile(r"^(?P<k>.+?) (?:takibini (?:bırak|sil|kes)|takip etme|takip etmeyi bırak)$|^(?P<k2>.+?) takipten çıkar$")


def _takip(t: str):
    m = _TAKIP.match(t)
    if _TAKIP_YOK.search(m.group("a") or m.group("b")):
        return None
    k = _asil(r"takip et[\s,:.]+(.+)$") if m.group("a") else _asil(r"^(.+?)\s+takip et\b")
    k = k or m.group("a") or m.group("b")
    k = re.sub(r"['’](?:y?[ıiuü]|n[ıiuü])$", "", k)
    k = re.sub(r"\s+(?:konusunu|haberlerini|hakkındaki haberleri|gelişmelerini|gündemini)$", "", re.sub(r"(l[ae]r[ıi])n[ıi]$", r"\1", k), flags=re.I)
    k = re.sub(r"\s+haberleri$", "", k, flags=re.I).strip()
    return _say("takip", takip.ekle(k[:80])) if 2 <= len(k) and len(k.split()) <= 8 else None


def _birak(t: str):
    m = _BIRAK.match(t)
    x = takip.bul(m.group("k") or m.group("k2"))
    return _onayla("takip", f"{x['k']} takibini bırakayım mı?", "takip_birak", k=x["k"]) if x else None


def _takip_bak(_: str):
    if not takip.liste():
        return _say("takip", *takip.anlat())
    return _say("takip", takip.bak(zorla=True) or "Takip ettiklerinde yeni bir şey yok.")


# ── İndirilenler ──
_SECILI = re.compile(r"\b(?:bunu|bunları|şunu|şunları|seçili dosya(?:yı|ları)|seçtiğim dosya(?:yı|ları)) (?P<k>(?!(?:bunu|şunu|kapat|sil)\b)\S+(?: \S+)?) klasörüne (?:at|taşı|koy|gönder)$")
_son_duzen = 0.0  # "hepsini klasörle" yalnız İndirilenler konuşulurken İndirilenler demektir


def _duzenle(t: str):
    global _son_duzen
    hepsi = bool(re.search(r"\b(hepsini|tümünü|her şeyi)\b", t))
    if hepsi and "indirilen" not in t and time.monotonic() - _son_duzen > 300:
        return None
    _son_duzen = time.monotonic()
    k = duzen.kok()
    v = duzen.plan(k, hepsi=hepsi) if k else []
    return _onayla("duzen", duzen.anlat(v), "duzen", hepsi=hepsi) if v else _say("duzen", "İndirilenler zaten düzenli, taşınacak dosya yok.")


def _secili(t: str):
    ad = _SECILI.search(t).group("k")
    s = duzen.secili()
    if not s:
        return _say("duzen", "Hangi dosya? Dosya Gezgini'nde seç, sonra tekrar söyle.")
    acik, v = s
    if not v or not all(duzen.izinli(p) for p in v):
        return _say("duzen", "Yalnız İndirilenler, Masaüstü ve Belgeler'deki dosyaları taşırım.")
    hedef = duzen.klasor_bul(ad, acik)
    ne = v[0].name if len(v) == 1 else f"{len(v)} öğe"
    if _ctx()["model"]:
        return _onayla("duzen", f"{ne}, {hedef.name} klasörüne taşınsın mı?", "secili_tasi", acik=str(acik), v=[str(p) for p in v], hedef=str(hedef))
    return _secili_evet({"v": [str(p) for p in v], "hedef": str(hedef)})


def _secili_evet(d: dict):
    v, hedef = [Path(p) for p in d["v"]], Path(d["hedef"])
    n = duzen.tasi(hedef.parent, [(p, hedef.name) for p in v])
    if not n:
        return _say("duzen", "Taşıyamadım; dosya açık olabilir.")
    return _say("duzen", f"{v[0].name if len(v) == 1 else f'{n} öğe'} artık {hedef.name} klasöründe. Vazgeçersen \"taşımayı geri al\" de.")


def _duzenle_evet(d: dict):
    k = duzen.kok()
    n = duzen.tasi(k, duzen.plan(k, hepsi=bool(d.get("hepsi")))) if k else 0
    return _say("duzen", f"{n} dosyayı klasörlere taşıdım. Beğenmezsen \"indirilenleri geri al\" de.")


def _duzen_geri(_: str):
    r = duzen.geri()
    if r is None:
        return _say("duzen", "Geri alınacak bir taşıma yok.")
    return _say("duzen", f"{r[0]} dosyayı eski yerine koydum." + (f" {r[1]} dosya yerinde yoktu." if r[1] else ""))


def _ayni(_: str):
    k = duzen.kok()
    v = [p for p, h in duzen.plan(k) if h == duzen.AYNI] if k else []
    if not v:
        return _say("duzen", "İndirilenler'de birebir aynı dosya yok.")
    mb = sum(p.stat().st_size for p in v) / 2**20
    s = f"İndirilenler'de {len(v)} dosya başka bir dosyanın birebir aynısı, {mb:.0f} MB. \"İndirilenleri düzenle\" dersen ayrı klasöre koyarım."
    return _say("duzen", s, s + "\n" + "\n".join(f"- {p.name}" for p in v[:20]))


# ── Yazıya tıklama ──
_TIKLA = r"^(?:ekranda(?:ki)?\s+)?(.{1,40}?)\s+(?:yazısına|yazan yere|yazana|düğmesine|butonuna|linkine)\s+(?:bas|tıkla)$"


def _tikla(t: str):
    from jarvis.agent import ocr

    if _ctx()["phone"] and "ekranda" not in t:
        return None
    ne = _asil(_TIKLA.replace("tıkla)$", r"tıkla)[\s.!]*$")) or re.match(_TIKLA, t).group(1)
    if _ctx()["model"] and not _ultron():
        return _onayla("tikla", f"Ekranda \"{ne}\" yazısına tıklayayım mı?", "tikla", ne=ne)
    s, risk = ocr.tikla(ne)
    if risk:  # Ultron'da buraya yalnız ödeme düşer: o her zaman sorulur
        from jarvis.router import pending

        pending.ask("tikla", ne=ne)
        return _say("tikla", f"Bu şunu yapacak: {risk}. Tıklayayım mı?")
    return _say("tikla", s) if s else None  # bulunamadı: bilgisayar ajanı ya da Claude denesin


def _tikla_evet(d: dict):
    from jarvis.agent import ocr

    return _say("tikla", ocr.tikla(d["ne"], onayli=True)[0] or f"Ekranda \"{d['ne']}\" yazısını bulamadım.")


# ── Canlı kamera ──
def _kamera_ac(_: str):
    c = _ctx()
    if c["phone"]:
        return None
    if c["model"] and not _ultron():
        from jarvis.router import pending

        pending.ask("canli_kamera")
        return _say("kamera", "Bilgisayarın kamerasını açayım mı?")
    return _say("kamera", canli.ac())


def _kamera_kapat(_: str):
    return _say("kamera", "Kamerayı kapattım.") if canli.kapat() else None


INTENTS: list = [
    ("ders", _KAYDET, _kaydet),
    ("ders", re.compile(r"^(?:ders(?:i| kaydı| kaydını)? (?:bitir|bitti|durdur|kapat|sonlandır)|dersi kaydetmeyi (?:bitir|bırak|durdur)|kaydı (?:bitir|durdur))$"), _bitir),
    ("ders", re.compile(r"^(?:son )?ders(?:in|imin)? (?:notu|notum|özeti|kaydı) (?:ne durumda|hazır mı|ne|nedir|neydi)$|^(?:son )?dersi özetle$"
                        r"|^ders kayıtlarım(?:ı)?(?: neler| göster| listele)?$"), _ders_durum),
    ("ders", _NOT_AC, _not_ac),
    ("ders", re.compile(r"^ders (?:ses |sesi )?kayıtlar(?:ını|ımı|ı) (?:sil|temizle)$"), _ses_sil),
    ("belge", _NEREDE, _nerede),
    ("belge", _BELGE, _belge),
    ("belge", re.compile(r"^(?:o|bu|şu) (?:sayfayı|slaytı|slaydı) aç$"), _sayfa_ac),
    ("belge", re.compile(r"^(?:belgelerimi|ders notlarımı|slaytlarımı) (?:oku|tara|öğren|güncelle)$"), _belge_oku),
    ("sinav", _SINA, _sina),
    ("sinav", _CEVAP, _cevap),
    ("sinav", re.compile(r"^soruyu (?:tekrarla|tekrar oku|tekrar et|tekrar söyle|bir daha oku)$"), _soru_tekrar),
    ("sinav", re.compile(r"^(?:sınavı|testi) (?:bitir|bırak|kapat|durdur)$"), _sinav_bitir),
    ("takip", re.compile(r"^(?:neleri|hangi konuları|neyi) takip ediyorsun$|^takip ettiklerim(?: neler)?$|^takip listem(?:i göster)?$"), lambda _: _say("takip", *takip.anlat())),
    ("takip", re.compile(r"^takip ettiklerime bak$|^takip ettiklerimde (?:yeni (?:bir )?(?:şey|haber) var mı|ne var)$"), _takip_bak),
    ("takip", _BIRAK, _birak),
    ("takip", _TAKIP, _takip),
    ("duzen", re.compile(r"^(?:indirilenleri(?:mi)?|indirilenler klasörü(?:nü|mü|m)) (?:(?:bir|bi|komple|tamamen|güzelce) )?(?:düzenle|toparla|topla|derle|düzene sok|klasörle|klasörlere ayır)$"), _duzenle),
    ("duzen", re.compile(r"^(?!.*\b(?:masaüstü|belgeler|sil)).{0,60}\b(?:hepsini|tümünü|her şeyi) (?:klasörle|klasörlere ayır|düzenle)\b.{0,80}$"), _duzenle),
    ("duzen", _SECILI, _secili),
    ("duzen", re.compile(r"^(?:indirilenleri|taşımayı|taşıdığını) (?:geri al|eski haline (?:getir|döndür))$"), _duzen_geri),
    ("duzen", re.compile(r"^(?:indirilenler(?:de|deki) )?aynı (?:olan )?dosya(?:ları|lar) (?:bul|göster|var mı)$"), _ayni),
    ("tikla", re.compile(_TIKLA), _tikla),
    ("kamera", re.compile(r"^(?:canlı )?kamera(?:yı|mı)? aç$|^canlı kamera(?:yı aç)?$"), _kamera_ac),
    ("kamera", re.compile(r"^(?:canlı )?kamera(?:yı|mı)? kapat$"), _kamera_kapat),
]
EVET: dict = {
    "ders_kaydet": lambda d: _say("ders", ders.basla(d["ad"])),
    "ders_sil": lambda _: _say("ders", f"{ders.sesleri_sil()} ders sesini sildim, notların duruyor."),
    "takip_birak": lambda d: _say("takip", f"{d['k']} takibini bıraktım." if takip.birak(d["k"]) else "O konu zaten takipte değil."),
    "duzen": _duzenle_evet, "secili_tasi": _secili_evet,
    "tikla": _tikla_evet,
    "canli_kamera": lambda _: _say("kamera", canli.ac()),
}


def isler(s) -> None:
    az = datetime.now() + timedelta(minutes=2)
    s.add_job(ders.isle, "interval", minutes=20, id="ders", next_run_time=az, coalesce=True, max_instances=1)
    s.add_job(belge.guncelle, "interval", minutes=30, id="belge", next_run_time=az + timedelta(minutes=1), args=[180], coalesce=True, max_instances=1)
    s.add_job(takip.bak, "interval", hours=1, id="takip", next_run_time=az + timedelta(minutes=2), coalesce=True, max_instances=1)


def sonra(soru: str, cevap: str) -> None:
    pass
