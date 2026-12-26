"""Doğal söyleyişler (26 Ara gece): Claude'a giden ama cevabı zaten Jarvis'te olan gündelik cümleler ("yarın dersim var mı", "mont giyeyim mi").

Yeni iş yapmaz: cümleyi var olan işe çevirir. Tek yeni cevap giyim önerisidir (aynı hava verisi). Kalıplar bütün cümleyi ister, dar tut; vaka ve
yanlış eşleşmemesi gerekenler: tests/test_dogal.py."""

from __future__ import annotations

import re

_EK = r"(?: (?:acaba|sence|ki|ya))?$"
_G = r"(?P<g>bugün|yarın|öbür gün|pazartesi|salı|çarşamba|perşembe|cuma|cumartesi|pazar|bu hafta|haftaya|hafta sonu)(?: günü)?"


def _I():
    from jarvis.router import intents

    return intents


# ── Okul ve takvim ──
_DERS = re.compile(rf"^(?:{_G} )?(?:(?:hiç |kaç |hangi )?ders(?:im|lerim)? (?:var mı(?:ydı)?|var|neler?|hangileri)|(?:ilk )?dersim? (?:saat )?kaçta(?: başlıyor)?"
                   rf"|(?:saat )?kaçta(?: ilk)? dersim? (?:var|başlıyor)|okul(?:um)? (?:var mı|kaçta)|okula gidiyor muyum){_EK}")
_NE_BEKLIYOR = re.compile(rf"^(?:bugün (?:beni )?(?:neler|ne) bekliyor|beni (?:bugün )?(?:neler|ne) bekliyor(?: bugün)?|bugün neler yapmam (?:gerek|lazım)){_EK}")
_ODEV = re.compile(rf"^(?:(?:ieu ?)?(?:learn|lörn)(?:de|da) (?:ne |bir )?ödevim (?:var|var mı|ne)|(?:bir )?ödev var mıydı|teslim etmem gereken (?:bir şey|ödev|ne) (?:kaldı mı|var mı|var|kaldı)"
                   rf"|(?:yapmam gereken|teslim etmediğim|yetişmesi gereken) (?:bir )?ödev(?:im)? (?:var mı|kaldı mı)|(?:hangi|ne) ödev(?:im|ler|lerim)? (?:var|kaldı)|ödevim kaldı mı"
                   rf"|en yakın (?:teslim|ödev)(?:im)? (?:ne zaman|ne|hangisi)){_EK}")
_NOT = re.compile(rf"^(?:(?:sınav )?sonuçlar(?:ım|ı)? (?:açıklandı mı|açıklanmış mı|belli oldu mu)|(?:sınav )?not(?:lar(?:ım|ı)?|um|ları) (?:açıklandı mı|açıklanmış mı|girildi mi|girilmiş mi|belli oldu mu)){_EK}")
_DEVAM = re.compile(rf"^(?:(?:kaç saat|ne kadar) devamsızlık (?:yaptım|yapmışım)|devamsızlıktan (?:kalır mıyım|kalıyor muyum|kaldım mı)|devamsızlık(?:lar)? ne durumda"
                    rf"|(?:kaç saat|ne kadar) (?:daha )?devamsızlık (?:hakkım (?:var|kaldı)|yapabilirim)){_EK}")

# ── Hava ──
_GIYIM = re.compile(rf"^(?:(?P<g>bugün|yarın|bu akşam) )?(?:(?:hava nasıl(?: olacak)?|dışarı(?:sı|da)?|dışarı çıkarken|okula giderken) )?"
                    rf"(?:(?:kalın )?(?:mont|kaban|hırka|ceket|kazak|bere|atkı)(?:umu|ımı|imi)? (?:giyeyim|giymeli|giysem|alayım|almalı|alsam|takayım|lazım)(?: mi| mı| mıyım| miyim)?"
                    rf"|ne giyeyim|ne giysem|ne giymeliyim|üşür müyüm){_EK}")
_SEHIR = re.compile(r"^(?P<s>[a-zçğıöşü]+?)(?:de|da|te|ta) (?:(?P<g>bugün|yarın) )?hava(?: durumu)? (?:nasıl(?: olacak)?|kaç derece|ne durumda)$")

# ── PC ve gün sonu ──
_YAT = re.compile(r"^(?:tamam |hadi |neyse )?(?:ben (?:artık )?(?:yatıyorum|yatmaya gidiyorum|uyuyorum|uyumaya gidiyorum)|(?:artık )?yatıyorum|uyumaya gidiyorum)(?: artık)?(?: iyi geceler)?(?: (?P<pc>.+))?$"
                  r"|^iyi geceler (?:ben )?(?:yatıyorum|uyuyorum)(?: (?P<pc2>.+))?$|^iyi geceler (?P<pc3>.+)$")
_ISIK_AL = re.compile(r"^(?P<ad>(?:odanın |odamın )?(?:ışığı|ışığımı|ışıkları|ışıklarımı|lambayı|ışık seviyesini)) (?:yüzde )?(?P<n>\d{1,3}) ?(?:a|e|ya|ye)?(?: kadar)? (?:al|getir|çek|düşür|indir|çıkar|kıs|yükselt|sabitle)$")
_SES_COK = re.compile(r"^(?:ses|müzik|müziğin sesi) (?:çok |fazla )(?P<y>yüksek|açık|gürültülü|kısık|az|düşük)(?: (?:bunu |şunu |biraz )?(?:kıs|azalt|aç|yükselt|artır)(?: (?:şunu|bunu|biraz))?)?$")
_PENCERE = re.compile(r"^(?P<x>.{2,30}?) (?P<m>yan|diğer|öbür|ana|ön) (?:pencereye|tarafa) (?P<f>taşı|al|at|gönder|geçir|götür)$")
_DUY = re.compile(r"^(?:(?:sen )?ben(?:i)? duyuyor musun|duyuyor musun(?: beni)?|sesimi (?:alıyor|duyuyor) musun|orada da mısın|hâlâ orada mısın|hala orada mısın)$")


def _ders(t: str):
    g = _DERS.match(t).group("g")
    return _I()._takvim(f"{g or 'bugün'} ne var")


def _giyim(t: str):
    from jarvis.modules import commands

    yarin = _GIYIM.match(t).group("g") == "yarın"
    try:
        return _I()._say("hava", commands.giyim(1 if yarin else 0))
    except Exception:  # noqa: BLE001
        return _I()._say("hava", "Hava durumuna şu an ulaşamadım.")


def _sehir(t: str):
    """Yalnız kendi şehri: başka şehir Claude'a gider, İzmir'in havası onun yerine söylenmez."""
    from jarvis.config import load_config

    m = _SEHIR.match(t)
    if m.group("s") != _I().normalize(load_config().pc.weather_city):
        return None
    return _I()._hava("yarın hava nasıl" if m.group("g") == "yarın" else "hava nasıl")


def _yat(t: str):
    I = _I()
    m = _YAT.match(t)
    pc = m.group("pc") or m.group("pc2") or m.group("pc3")
    if pc and not (I._PC_GUC.match(pc) or I._EKRAN_KAPAT.match(pc)):
        return None  # "iyi geceler hikayesi anlat" Claude'un işi
    gece = I._iyi_geceler(t)
    if not pc:
        return gece
    r = I._pc_guc(pc) if I._PC_GUC.match(pc) else I._ekran_kapat(pc)  # kapatma her zamanki gibi sorulur
    r.speak, r.display = f"{gece.speak} {r.speak}", f"{gece.display}\n\n{r.display}"
    return r


def _isik_al(t: str):
    m = _ISIK_AL.match(t)
    return _I()._isik(f"ışığı yüzde {min(100, int(m.group('n')))} yap")


def _ses_cok(t: str):
    kis = _SES_COK.match(t).group("y") in ("yüksek", "açık", "gürültülü")
    if re.search(r"\b(?:aç|yükselt|artır)\b", t) if kis else re.search(r"\b(?:kıs|azalt)\b", t):
        return None  # "ses çok yüksek aç": ne istediği belli değil
    return _I()._ses("sesi kıs" if kis else "sesi aç")


def _pencere(t: str):
    m = _PENCERE.match(t)
    if not _I()._known_target(m.group("x")):
        return None
    return _I()._yerlesim(f"{m.group('x')} {m.group('m')} monitöre taşı")


INTENTS = [
    ("takvim", _DERS, _ders),
    ("ozet", _NE_BEKLIYOR, lambda _: _I()._ozet("günün özeti")),
    ("odev", _ODEV, lambda t: _I()._odev(t)),
    ("not", _NOT, lambda t: _I()._notlar(t)),
    ("devamsizlik", _DEVAM, lambda t: _I()._devamsizlik(t)),
    ("hava", _GIYIM, _giyim),
    ("hava_sehir", _SEHIR, _sehir),
    ("gece_guc", _YAT, _yat),
    ("isik", _ISIK_AL, _isik_al),
    ("ses", _SES_COK, _ses_cok),
    ("pencere_tasi", _PENCERE, _pencere),
    ("ping", _DUY, lambda t: _I()._ping(t)),
]
EVET: dict = {}


def isler(s) -> None:
    pass


def sonra(soru: str, cevap: str) -> None:
    pass
