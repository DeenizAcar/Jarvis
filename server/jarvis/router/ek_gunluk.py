"""Yönlendirici ek kalıpları (25 Ara akşamı, Deniz'in denemesinden): takvimden silme, "kapatır mısın" (az önceki şeyi),
Spotify'ın kendi sesi, okunuş öğretme."""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta


def _say(intent: str, text: str, display: str | None = None):
    from jarvis.router import intents

    return intents._say(intent, text, display)


def _onayla(intent: str, soru: str, is_: str, **data):
    from jarvis.modules import ultron
    from jarvis.router import pending

    if ultron.aktif():
        return EVET[is_](data)
    pending.ask(is_, **data)
    return _say(intent, soru)


# ── Takvim ──
_SIL = re.compile(r"^(?:(?:benim )?takvim(?:im|in)?(?:den|deki|de olan) (?P<a>.+?)|(?P<b>.+?) takvim(?:im|in)?den) (?:sil|kaldır|çıkar)$")


def _takvim_sil(t: str):
    from jarvis.modules import calendar as cal, takvim_sil as ts

    m = _SIL.match(t)
    soz = m.group("a") or m.group("b")
    v, taze = ts.bul_taze(soz)
    if not v and not taze:
        return _say("takvim_sil", "Telefondan güncel takvimi alamadım, elimdeki listede de bu yok. Telefonda Jarvis'i açıp tekrar söyle.")
    if not v:
        return _say("takvim_sil", "Takviminde buna uyan bir etkinlik bulamadım, hiçbir şey silmedim.")
    if any(not e.id for e in v):
        return _say("takvim_sil", "Takvimden silebilmem için telefondaki Jarvis'i güncelleyip bir kez açman gerek.")
    if len(v) > 1 and not ts.cogul(soz):
        return _say("takvim_sil", f"{len(v)} etkinlik uyuyor, hangisi? " + ", ".join(ts.ad(e) for e in v[:4]) + ".")
    if any(e.repeats for e in v):
        return _say("takvim_sil", f"{next(e for e in v if e.repeats).title} tekrarlayan bir etkinlik, yanlışlıkla hepsini silmeyeyim. Onu takvimden sen sil.")
    return _onayla("takvim_sil", "Takvimden sileyim mi: " + ", ".join(ts.ad(e) for e in v) + "?", "takvim_sil", ids=[e.id for e in v], ek=ts.bos_gunler(soz, v))


def _sil_evet(d: dict):
    from jarvis.modules import takvim_sil as ts

    return _say("takvim_sil", (ts.sil(d["ids"]) + " " + d.get("ek", "")).strip())


def _takvim_geri(_: str):
    from jarvis.modules import takvim_sil as ts

    return _say("takvim_sil", ts.geri())


# ── Dosyayı adıyla silme ──
_YER = r"(?:masa ?üstü(?:nde(?:ki)?|mdeki|mde|nden)?|indirilenler(?:de(?:ki)?|imdeki|den)?|belgeler(?:de(?:ki)?|imdeki|den)?)"
_TUR = r"(?P<tur>kısa ?yol|dosya|klasör)(?:unu|sını|ünü|u|yı|ü)"
_DOSYA = re.compile(rf"^(?:(?P<yer>{_YER}) (?:(?:olan|duran) )?(?P<a>.+?)(?: {_TUR})?|(?P<b>.+?) {_TUR.replace('tur', 'tur2')}) sil$")


def _dosya_sil(t: str):
    from jarvis.modules import dosya_sil as ds

    m = _DOSYA.match(t)
    ad, tur = m.group("a") or m.group("b"), (m.group("tur") or m.group("tur2") or "").replace("kısa yol", "kısayol")
    if re.match(r"(?:bu|şu|o|bunu|şunu|onu|her şeyi|hepsini|tüm|bütün|geçici|seçili)\b", ad):
        return None
    yol, yakin = ds.bul(ad, (m.group("yer") or "").replace("masa üstü", "masaüstü"), tur if tur != "dosya" else "")
    if not yol and not m.group("tur") and not m.group("tur2"):  # "masaüstündeki maskot güncelle'yi sil"
        yol, yakin = ds.bul(re.sub(r"(?:yi|yı|yu|yü|i|ı|u|ü)$", "", ad), m.group("yer") or "", "")
    if not yol:
        return _say("dosya_sil", f"\"{ad}\" adında tek bir dosya bulamadım, hiçbir şey silmedim."
                    + (" Şunlar benziyor: " + ", ".join(p.stem for p in yakin) + "." if yakin else ""))
    return _onayla("dosya_sil", f"Sileyim mi: {yol.name}? Geri Dönüşüm Kutusu'na gider.", "dosya_sil", yol=str(yol))


def _dosya_evet(d: dict):
    from jarvis.modules import dosya_sil as ds

    return _say("dosya_sil", ds.sil(d["yol"]))


def _dosya_geri(_: str):
    from jarvis.modules import dosya_sil as ds

    return _say("dosya_sil", ds.geri())


def _yanlis(_: str):
    """"Yanlış dosyayı sildin": görevi durdur, son silinen benimse geri getir."""
    from jarvis.agent import core
    from jarvis.modules import dosya_sil as ds

    if core.running():
        core.stop()
        return _say("dosya_sil", "Durdum. Ekrandan bir şey sildiysem Geri Dönüşüm Kutusu'ndadır, adını söyle bakayım.")
    return _say("dosya_sil", ds.geri())


# ── "Kapatır mısın": az önce açılan ──
# Sayfa/sekme işleri de sayılır: yoksa "YouTube aç" → "kapat" daha önce açılan Chrome'u bütün sekmeleriyle kapatırdı
_ISLER = ("uygulama", "muzik", "isik", "youtube", "site", "ayni_sekme", "kisayol", "geri_al", "yerlesim")


def _son_is() -> tuple[str, str]:
    """Son 5 dakikada Jarvis'in yaptığı son iş: (niyet, metin)."""
    from sqlmodel import select

    from jarvis.storage.db import Message, session

    with session() as s:
        for m in s.exec(select(Message).where(Message.role == "jarvis").order_by(Message.id.desc()).limit(4)):
            if datetime.now() - _yerel(m.created_at) > timedelta(minutes=5):
                break
            if m.intent in _ISLER:
                return m.intent, m.text
    return "", ""


def _yerel(d: datetime) -> datetime:
    from datetime import timezone

    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone().replace(tzinfo=None)


def _kapat(_: str):
    from jarvis.router import intents

    niyet, metin = _son_is()
    m = re.match(r"(?:Açtım|Başlattım): (.+?)(?: ama .*|\.?)$|(.+?) zaten açıktı", metin)
    if niyet == "uygulama" and m:
        return intents._match(f"{intents.normalize(m.group(1) or m.group(2))} kapat")
    if niyet == "yerlesim" and (y := re.match(r"(.+?) (?:ana|yan) monitörde\.$", metin)):
        return intents._match(f"{intents.normalize(y.group(1))} kapat")
    if niyet in ("youtube", "site", "ayni_sekme") or "ekme" in metin and re.search(r"açtım", metin):  # sayfa/sekme açılmıştı
        return intents._match("sekmeyi kapat")
    if niyet == "muzik":
        return intents._match("müziği durdur")
    if niyet == "isik" and "kapa" not in metin.lower():
        return intents._match("ışığı kapat")
    return None


def _yinele(t: str):
    from jarvis.modules import geri
    from jarvis.router import intents

    f = t.rpartition(" ")[2]
    r = [intents._match(c) for c in geri.yinele(f)]
    if r and all(r):
        return _say(r[0].intent, " ".join(x.speak for x in r))
    return _kapat(t) if f == "kapat" else None


# ── Spotify'ın kendi sesi ──
_SES = re.compile(r"^(?:müziğin|müzik|şarkının|spotify|spotifyın|spotifydaki|spotifyda) ses(?:i|ini|ine|inin)?(?: seviye(?:si|sini|sine))? "
                  r"(?:(?:yüzde )?(?P<n>\d{1,3})(?:e|a|ye|ya)? ?(?P<is>art[t]?ır|yükselt|aç|azalt|kıs|düşür|yap|olsun|getir|ayarla)?|(?P<yon>art[t]?ır|yükselt|aç|azalt|kıs|düşür))$")


def _ses(t: str):
    from jarvis.modules import spotify

    m = _SES.match(t)
    n, is_ = int(m.group("n") or 20), m.group("is") or m.group("yon") or "yap"
    kis = is_ in ("azalt", "kıs", "düşür")
    kesin = m.group("n") and is_ in ("yap", "olsun", "getir", "ayarla")
    return _say("muzik", (spotify.volume(n) if kesin else spotify.volume(delta=-n if kis else n)).text)


# ── Okunuş öğretme: "learn kelimesini lörn diye oku" ──
_OKU = re.compile(r"^(?P<a>.{2,40}?) (?:kelimesini|sözünü|yazısını|kısaltmasını) (?P<b>.{1,40}?) (?:diye|şeklinde) (?:oku|söyle|telaffuz et)$")
_OKUMA = re.compile(r"^(?P<a>.{2,40}?) (?:okunuşunu|telaffuzunu) (?:unut|sil)$")


def _oku(t: str):
    from jarvis.router import intents
    from jarvis.storage.db import kv_set
    from jarvis.voice import speech_text as st

    if intents._ctx.get()["model"]:
        return None
    m, sil = _OKU.match(t), False
    if not m:
        m, sil = _OKUMA.match(t), True
    d = st.ogretilen()
    if sil:
        if d.pop(m.group("a"), None) is None:
            return _say("okunus", "Öyle bir okunuş öğretmemiştin.")
    else:
        d[m.group("a")] = m.group("b")
    kv_set(st.KV_OKUNUS, json.dumps(dict(list(d.items())[-200:]), ensure_ascii=False))
    return _say("okunus", "Unuttum." if sil else f"Tamam, artık böyle okuyacağım: {m.group('b')}.")


# ── Eğlence: müziğe laf ──
def _muzik(ad: str):
    def _(t: str):
        from jarvis.modules import muzik_yorum as my

        if ad in ("ac", "kapat"):
            my.acik(ad == "ac")
            return _say("muzik_yorum", "Tamam, arada laf atarım." if ad == "ac" else "Tamam, şarkılarına karışmıyorum.")
        return _say("muzik_yorum", {"simdi": my.simdi, "puan": my.puanla, "kapis": my.kapis}[ad]())
    return _


_SARKI = r"(?:bu |çalan |şu an çalan |şu )?(?:şarkı|müzik|parça|beat)"

def _geri_al(t: str):
    from jarvis.modules import geri

    return _say("geri_al", geri.al("aç" if t.endswith("geri aç") else ""))


def _deneme(t: str):
    from jarvis.router import intents
    from jarvis.voice import deneme

    if intents._ctx.get()["model"]:  # kayıt yalnız Deniz'in ağzından başlar ya da silinir
        return None
    if t.endswith("sil"):
        n = deneme.var()
        return _onayla("deneme", f"{n} deneme kaydını sileyim mi?", "deneme_sil") if n else _say("deneme", "Deneme kaydı yok.")
    return _say("deneme", deneme.baslat() if re.search(r" (?:başla|aç)", t) else deneme.bitir())


def _kaydi_bitir(_: str):
    """Çıplak "kaydı durdur", deneme kaydı açıkken onu bitirir (27 Ara: ekran kaydı sanıp OBS'i aramayı teklif etti)."""
    from jarvis.voice import deneme

    return _say("deneme", deneme.bitir()) if deneme.acik() else None


def _gosteri(t: str):
    from jarvis.modules import gosteri

    return _say("gosteri", gosteri.basla())


INTENTS = [
    ("gosteri", re.compile(r"^(?:(?:hadi|haydi|bize|bana|onlara|ona|arkadaş(?:ım|lar|larım)a|misafirlere|herkese|biraz|bir) )*(?:kendini (?:göster|tanıt)|(?:gösterini|gösteriyi) (?:yap|başlat)|gösteri (?:yap|modu|moduna geç)|(?:kendini )?şov yap)$"), _gosteri),
    ("deneme", re.compile(r"^(?:(?:tamam|şimdi|hadi|bir) )?(?:deneme|test) kay(?:dını|dı|ıtlarını|ıtları|dına|ıdını|ıt) (?:başla(?!ma|tma)\w*|aç(?!ma)\w*|bitir|bitirdi|kapat|kapattı|durdur|durdurdu|sil)(?: mısın)?$"), _deneme),
    ("deneme", re.compile(r"^(?:(?:tamam|şimdi|hadi|artık) )?kaydı (?:bitir|kapat|durdur)$"), _kaydi_bitir),
    ("geri_al", re.compile(r"^(?:(?:hayır|yok|öyle değil|yanlış|yanlış oldu|yanlış yaptın|olmadı) )?(?:(?:bunu|onu|şunu|hepsini|yaptığını|son yaptığını|az önce(?:ki)?(?:ni| yaptığını| işi)?|son işi) )?"
                           r"(?:geri al|eski haline (?:getir|döndür)|eskisi gibi yap)$|^(?:öyle değil|yanlış yaptın|yanlış oldu)$|^(?:hayır )?(?:onu |bunu |tekrar |yeniden )*geri (?:aç|getir)$"), _geri_al),
    ("muzik_yorum", re.compile(rf"^(?:{_SARKI}(?:yı|yi|ı|i)? (?:nasıl|nasıl buldun|sevdin mi|beğendin mi|hakkında ne düşünüyorsun|yorumla|güzel mi)"
                               rf"|{_SARKI}(?:ya|ye|a|e) (?:laf at|yorum yap|ne diyorsun))$"), _muzik("simdi")),
    ("muzik_yorum", re.compile(r"^(?:benim )?müzik zevkim(?:i|e)? (?:puanla|puan ver|nasıl|yorumla|kaç puan)$"), _muzik("puan")),
    ("muzik_yorum", re.compile(r"^(?:(?:şarkı|müzik|bu şarkı) (?:için|hakkında|üzerine) )?(?:(?:jarvis|ultron) (?:ile|ve) (?:jarvis|ultron) )?(?:kapışın|kapışsın|atışın|tartışın)$"), _muzik("kapis")),
    ("muzik_yorum", re.compile(r"^(?:şarkılar(?:ım)?a|müziğ(?:im)?e) (?:laf atma|karışma|yorum yapma)$|^müzik yorumlarını kapat$"), _muzik("kapat")),
    ("muzik_yorum", re.compile(r"^(?:şarkılar(?:ım)?a|müziğ(?:im)?e) (?:(?:yine |arada )?laf at|karış|yorum yap)$|^müzik yorumlarını aç$"), _muzik("ac")),
    ("takvim_sil", _SIL, _takvim_sil),
    ("takvim_sil", re.compile(r"^(?:takvimi|takvimden sildiğini|sildiğin etkinliği|sildiğin etkinlikleri) geri (?:al|getir|yükle)$"), _takvim_geri),
    ("uygulama", re.compile(r"^(?:(?:onu|bunu|şunu|geri|hemen|tamam|şimdi) )*kapat$"), _kapat),
    ("tekrar", re.compile(r"^(?:(?:onu|bunu|şunu|hemen|tamam|şimdi) )*(?:tekrar|yine|yeniden|gene)(?: (?:onu|bunu))? (?P<f>kapat|aç|yap|kıs|artır)$"), _yinele),
    ("dosya_sil", _DOSYA, _dosya_sil),
    ("dosya_sil", re.compile(r"^(?:sildiğin(?:i| dosyayı| şeyi| kısayolu| klasörü)|son sildiğini) (?:geri (?:al|getir|yükle))$"), _dosya_geri),
    ("dosya_sil", re.compile(r"^(?:hayır )?yanlış (?:dosyayı|şeyi|kısayolu|klasörü|şey|yeri) sil(?:din|dim|iyorsun|dik)$"), _yanlis),
    ("muzik_ses", _SES, _ses),
    ("okunus", _OKU, _oku),
    ("okunus", _OKUMA, _oku),
]
EVET: dict = {"takvim_sil": _sil_evet, "dosya_sil": _dosya_evet, "deneme_sil": lambda _: _deneme_sil()}


def _deneme_sil():
    from jarvis.voice import deneme

    return _say("deneme", deneme.sil())


def isler(s) -> None:
    from jarvis.voice import deneme
    from jarvis.modules import muzik_yorum
    from jarvis.modules import school

    s.add_job(lambda: school._safe(deneme.eskiyi_sil), "interval", hours=6, id="deneme_sil", coalesce=True, max_instances=1)
    s.add_job(lambda: school._safe(muzik_yorum.bak), "interval", seconds=10, id="muzik_yorum", coalesce=True, max_instances=1)


def sonra(soru: str, cevap: str) -> None:
    pass
