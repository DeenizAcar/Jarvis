"""Sürekli dinleme (HUD): duyulan cümle Jarvis'e mi söylendi?

Kural (yerel, model yok; odadaki konuşmalar hiçbir yere gitmez, kaydedilmez):
- Cümlenin BAŞINDA ("Jarvis, saat kaç", "Hey Jarvis …") ya da SONUNDA ("saat kaç Jarvis") çıplak "Jarvis" hitabı varsa evet.
- Ortada ya da ekli geçerse ("dün Jarvis'e sordum", "Jarvis'in sesi") Jarvis'ten BAHSEDİLİYOR: hayır.
- Takip penceresi (Jarvis konuştuktan hemen sonra, follow=True): isim söylemeden en az 2 kelimelik cümle ya da
  "evet/hayır/dur" gibi kısa cevap da sayılır. Sonraki 30 sn'de (`takip`) yalnız istek gibi duran cümle ("kapatır mısın", "sesi kıs").
  Adsız cümle Claude'a kadar giderse Claude da bakar: Deniz'e/başkasına söylenmişse Jarvis susar (`adsiz`, şemada not_for_me).
- Deniz başka programda sesli görüşmedeyse (`gorusme.py`) yalnız adla BAŞLAYAN cümle sayılır.
Whisper adı farklı yazabiliyor (Carvis, Cervis, Jarvıs…): hepsi aynı sayılır.
"""

from __future__ import annotations

import re
import time

from jarvis.router.intents import NAME as _NAME, normalize

# Hitap biçimleri `intents.NAME`'de (yönlendirici de aynısını atar): jarvis, carvis, cervis, çarvis, jervis, jarviz…
_ON = r"(?:hey|hay|ey|hi|selam|tamam|ya|peki|e|ee|şimdi|lan|abi|hadi|bak|günaydın|iyi geceler|merhaba)"
_START = re.compile(rf"^(?P<on>(?:{_ON}\s+)*){_NAME}(?:\s+|$)(?P<rest>.*)$")
# Jarvis'ten BAHSETME: "projemin adı Jarvis", "bunu yapan Jarvis", "Jarvis değil de başka bir şey"
_ABOUT_END = re.compile(r"\b(adı|ismi|bu|şu|o|yapan|olan|yardımcısı|asistanı|gibi|denen)$")
_ABOUT_START = re.compile(r"^(değil|diye|gibi|adı|ismi|adında|isminde|projesi|ne güzel (isim|ad))\b")
_SHORT = {"evet", "hayır", "dur", "durdur", "iptal", "tamam", "yeter", "vazgeç", "teşekkürler", "sağ ol"}
_END = re.compile(rf"^(?P<rest>.*?)\s+(?:hey\s+)?{_NAME}$")


_AD_BASTA = re.compile(rf"^(?:hey\s+)?(?:{_NAME}|[uüoa]ltr[oa]n)\b[\s,.!?:;]*", re.I)


def hitap_cumlesi(text: str) -> str | None:
    """"Vay be. Ultron videoyu durdur." → "Ultron videoyu durdur." (25 Ara: baştaki söz yüzünden 15 sn'lik ajana gitmişti)."""
    v = re.split(r"(?<=[.!?…])\s+", text.strip())
    i = next((i for i in range(len(v) - 1, -1, -1) if _AD_BASTA.match(v[i])), None)
    return None if i is None else " ".join(v[i:])


def _gorusmede() -> bool:
    from jarvis.voice import gorusme

    return gorusme.var()


# Yanındakine gösterme, hayret: "bak bak şu efektlere", "vay be", "gördün mü" (25 Ara: Claude "ekranı göremiyorum" diye karıştı)
_SEYIR = re.compile(r"^(?:(?:bak|baksana) (?:bak\b|(?:şu|şuna|buna|bu)\b)|(?:vay|oha|vuhu|of of|aa+|gördün mü|görüyor musun|izle bak)\b)")


# Whisper kısacık "dur"u böyle yazabiliyor ("Ultron, dost.", 25 Ara). Yalnız kaydırma/görev sürerken ve tek sözcükse durdurma sayılır
_DUR_GIBI = {"dost", "dor", "dür", "duru", "durr", "dul", "dut", "tur", "dır", "dırr", "durun", "durdu"}


def _dur_gibi(t: str) -> bool:
    return t in _DUR_GIBI and durdurulacak()


def yanki(text: str, okunan: str) -> bool:
    """Jarvis sustuğu anda alınan parça kendi son cümlesi mi? ("Jarvis geri döndü" deyip kendine cevap verdi, 25 Ara.)
    Tek sözcük, okunanın tamamı değilse yankı sayılmaz: "Evet dersen başlarım"a verilen "evet" gerçektir."""
    from difflib import SequenceMatcher

    t, o = normalize(text).split(), normalize(okunan).split()
    if not t or not o:
        return False
    if t == o:
        return True
    ayni = sum(b.size for b in SequenceMatcher(None, t, o, False).get_matching_blocks())
    return len(t) >= 3 and ayni >= 0.8 * len(t)


def addressed(text: str, follow: bool = False) -> tuple[bool, str]:
    """(Jarvis'e mi söylendi, hitap çıkarılmış komut). Komut boş olabilir ("Jarvis?" → sadece seslenme)."""
    t = normalize(text)
    if not t:
        return False, ""
    if "ltr" in t:  # "Ultron, …" iki modda da hitaptır (24 Ara, Deniz); mod değiştiren tam cümle olduğu gibi geçer
        from jarvis.modules import ultron

        if ultron.komut(text) is not None and len(t.split()) >= 2 and t != "ultron modu":
            return True, text.strip()
        text = re.sub(r"^((?:\W*hey\s+)?)[uüoa]ltr[oa]n\b|\b[uüoa]ltr[oa]n(?=[\s.!?]*$)", r"\1 Jarvis", text, flags=re.I).strip()
        t = normalize(text)
    if re.search(r"^(hey )?jarvise (dön|geç)|^jarvis modu", t):
        return True, text.strip()
    m = _START.match(t)
    if m:
        rest = m.group("rest")
        if _ABOUT_START.match(rest):
            return False, ""
        if _dur_gibi(rest):
            return True, "dur"
        greet = re.match(r"(?:.*\s)?(günaydın|iyi geceler)\s+$", m.group("on"))
        if greet:  # "Günaydın Jarvis" / "İyi geceler Jarvis": selam komutun kendisi
            return True, f"{greet.group(1)} {rest}".strip()
        return True, _strip_original(text, rest)
    if (h := hitap_cumlesi(text)) and h != text.strip():
        rest = normalize(_AD_BASTA.sub("", h))
        if len(rest.split()) >= 2 and not _ABOUT_START.match(rest) and istek_gibi(rest) and not _gorusmede():
            return True, _AD_BASTA.sub("", h).strip()
    from jarvis.voice import gorusme

    if gorusme.var():  # Discord'da arkadaşına anlatıyor olabilir: "bak bunu yapan Jarvis"
        return False, ""
    m = _END.match(t)
    if m and not _ABOUT_END.search(m.group("rest")):
        return True, _strip_original(text, m.group("rest"))
    from jarvis.modules import haber
    if haber.aktif() and t in haber.KOMUT and time.monotonic() >= _sus:
        return _adsiz_kabul(text)
    if _DUR.match(t) and durdurulacak():  # "Dur deyince dururum": üstünden ne kadar geçerse geçsin ad gerekmez
        return True, text.strip()
    if follow and time.monotonic() < _sus:
        return False, ""
    if follow and _is_var() and t not in _SHORT and not _istek(text):
        return False, ""  # iş sürerken odadaki sohbet göreve karışmasın; ama açık istek adsız da geçer ("videoyu durdur" 3 kez atılmıştı, 25 Ara)
    if follow and _SEYIR.match(t) and (t.endswith(" bak") or not istek_gibi(text)):
        return False, ""
    if follow and (len(t.split()) >= 2 or t in _SHORT or t in _SIK and _sinavda() or t in _TEK):
        return _adsiz_kabul(text)
    return False, ""


# Tek başına da istek olan sözler
_TEK = {"kapat", "durdur", "aç", "devam", "geç", "sonraki", "önceki", "tekrarla"}
_RICA = re.compile(r"(?:^|\s)\w*[aeıiuüoö]?r m[ıiuü]s[ıiuü]n(?:[ıi]z)?(?: \w+)?$")
# "gelir misin", "ister misin", "bilir misin": arkadaşa da söylenir, istek sayılmaz
_SOHBET = re.compile(r"\b(?:gelir|gider|ister|sever|bilir|inanır|hatırlar|oynar|çıkar|içer|yer|girer|kalır) m[ıiuü]s[ıiuü]n")
_ISTEK = {"yaz", "seç", "bitir", "tıkla", "kaydır", "sil", "gönder", "dön", "anlat", "hızlandır", "yavaşlat", "aç", "kapat", "başlat"}
# Kalıbı var diye istek sayılmayanlar: arkadaşa da söylenir
_SOHBET_NIYET = {"selam", "tamam", "ping", "tesekkur", "saat", "tarih", "iyi_geceler", "bos", "pc_guc", "pc_guc_onay", "evet", "hayir", "iptal", "sus"}
_adsiz: tuple[str, float] = ("", -1e9)


def _adsiz_kabul(text: str) -> tuple[bool, str]:
    global _adsiz
    _adsiz = (normalize(text), time.monotonic())
    return True, text.strip()


def adsiz(text: str) -> bool:
    """Bu cümle az önce ad söylenmeden mi kabul edildi?"""
    return bool(_adsiz[0]) and normalize(text) == _adsiz[0] and time.monotonic() - _adsiz[1] < 60


def _istek(text: str) -> bool:
    """Adsız söz için: istek gibi ya da sesi bir komuta çok benziyor ("sesi kız"). `kes`te kullanılmaz: Jarvis'in kendi sesi bozuk duyulup benzetilmesin."""
    from jarvis.router import benzer

    return istek_gibi(text) or bool((b := benzer.bul(text)) and b[1])


def istek_gibi(text: str) -> bool:
    """Jarvis'e verilen bir iş gibi mi duruyor? (yerel, hiçbir şey çalıştırmaz)"""
    from jarvis.router import intents

    t = normalize(text)
    if not t or len(t.split()) > 25:
        return False
    if t in _TEK or intents._planned(t) or len(t.split()) >= 2 and intents._planned(t, lambda ad: ad not in _SOHBET_NIYET):
        return True
    for c in re.split(r"[.,;:!?]+", text):  # "Durdur, yeni video açma. Videoyu durdur." / "Claude'a şöyle yaz. Selam…"
        w = [x for x in normalize(c).split() if x not in ("artık", "lütfen", "ya", "hadi", "işte")]
        if w and (w[-1] in ("durdur", "dur") or len(w) >= 2 and (w[-1] in _ISTEK or _is_var() and re.search(r"\w{3}s[ae]n$", w[-1]))):
            return True
    if _SOHBET.search(t):
        return False
    return bool(_RICA.search(t)) or len(t.split()) >= 2 and intents._imperative(t).rpartition(" ")[2] in intents._FIILLER


def takip(text: str, yeni: bool) -> tuple[bool, str]:
    """Jarvis konuştuktan sonraki 30 sn. yeni: ilk 8 sn."""
    if _dur_gibi(normalize(text)):
        return True, "dur"
    ok = addressed(text, yeni)
    if ok[0] or yeni:
        return ok
    from jarvis.router import pending
    from jarvis.voice import gorusme

    if gorusme.var() or time.monotonic() < _sus:
        return False, ""
    if _istek(text) or normalize(text) in _SHORT and pending.peek():
        return _adsiz_kabul(text)
    return False, ""


_sus = 0.0


def takip_kapat(sn: float = 60) -> None:
    """Deniz "sus, dinleme" dedi: bir süre adsız cümle kabul edilmez."""
    global _sus
    _sus = time.monotonic() + sn


def _is_var() -> bool:
    from jarvis.agent import core

    return core.running() is not None


_SIK = {"a", "b", "c", "d", "be", "ce", "de", "birinci", "ikinci", "üçüncü", "dördüncü", "pas", "geç", "bilmiyorum"}


def _sinavda() -> bool:
    from jarvis.modules import sinav

    return sinav.tekrar() is not None


_KES = re.compile(rf"^(?:(?:{_NAME}|ultron|tamam|hey|ya|hop|artık|lütfen|bir dakika|bi dakika) )*(?:dur|durdur|dursana|sus|susar mısın|sussana|yeter|kes|kes sesini|"
                  rf"bekle|stop|anladım|tamamdır)(?: (?:{_NAME}|ultron|artık|lütfen|tamam|dur|sus|yeter|bir dakika|bi dakika))*$")


_DUR = re.compile(r"^(?:(?:tamam|hey|ya|hop|artık|lütfen) )*(?:dur|durdur|dursana|yeter|stop)(?: (?:artık|lütfen|tamam|dur|yeter))*$")


def durdurulacak() -> bool:
    """Süren bir iş var mı (ekran görevi, sürekli kaydırma, gösteri)?"""
    from jarvis.modules import gosteri, haber, kisayol, kurul

    return haber.suruyor() or kurul.suruyor() or _is_var() or gosteri.suruyor() or kisayol._kay["acik"]


def dur_mu(text: str) -> bool:
    """Yalnız açık "dur/yeter/sus": "anladım", "bekle" gibi sözler düşünürken cevabı düşürmesin."""
    t = normalize(text)
    return bool(_DUR.match(t) or re.match(r"^(?:tamam |artık )*sus(?: artık)?$", t))


def yankida_dur(text: str, okunan: str) -> bool:
    """Jarvis konuşurken alınan son 1,5 sn: kendi sesinin yankısı + "dur". Yankı sözcükleri atılınca geriye yalnız "dur" kalmalı."""
    t, soz = normalize(text).split(), set(normalize(okunan).split())
    son = [w for w in t if not any(o.startswith(w) for o in soz)]  # "Durum…" sözünün yarısı "dur" değildir
    return bool(son) and dur_mu(" ".join(son))


def kes(text: str, okunan: str, emin: bool = False) -> tuple[bool, str]:
    """Jarvis konuşurken duyulan parça onu susturur mu? (evet mi, varsa yeni komut). `okunan`: o an okunan metin; parçanın bütün
    sözcükleri onun içindeyse kendi yankısıdır. Yalnız "dur/sus/yeter…" ya da açık "Jarvis, …" keser."""
    t = normalize(text)
    if not t:
        return False, ""
    dur = bool(_KES.match(t))
    soz = set(normalize(okunan).split())
    if all(w in soz for w in t.split()):
        return False, ""
    if dur:
        return True, ""
    # Soru okunurken verilen cevap (27 Ara: "Evet" ve "Hayır" atılıyordu). Soruda bu sözcük geçiyorsa yukarıda yankı sayılıp elenir
    if emin and t in ("evet", "hayır", "iptal", "vazgeç"):
        from jarvis.router import pending

        return (True, text.strip()) if pending.peek() else (False, "")
    ok, komut = addressed(text)
    if ok:
        return (True, komut) if komut and len(normalize(komut).split()) <= 25 else (False, "")
    # "GitHub Desktop'ı açtım" okunurken "kapatır mısın" (25 Ara: duyulup eleniyordu). Kendi sesinin parçası olmasın.
    from jarvis.voice import gorusme

    w = t.split()
    if emin and (len(w) > 1 or t in _TEK) and not gorusme.var() and sum(x in soz for x in w) * 2 < len(w) and istek_gibi(text):
        return _adsiz_kabul(text)
    return False, ""


def _strip_original(original: str, rest_norm: str) -> str:
    """Komutu özgün yazılışıyla döndürür (noktalama/URL bozulmasın): hitap kelimesini baştan/sondan atar."""
    o = original.strip()
    o = re.sub(rf"^\s*(?:{_ON}[\s,]+)*{_NAME}[\s,.!?:;]*", "", o, flags=re.I)
    o = re.sub(rf"[\s,]+(?:hey\s+)?{_NAME}[\s.!?]*$", "", o, flags=re.I)
    return o.strip() if normalize(o) == rest_norm else rest_norm
