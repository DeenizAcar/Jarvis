"""Yönlendirici ek kalıpları: hafiza. intents.py kendiliğinden toplar; her sohbet yalnız kendi dosyasını düzenler.

INTENTS: (isim, derlenmiş kalıp, işleyici) — intents.INTENTS ile aynı biçim. Kalıp normalize edilmiş cümleye uygulanır.
EVET: {pending türü: işleyici(data) -> RouterReply} — "evet" denince çağrılır (router/pending.ask(tür, **data)).
isler(s): APScheduler'a iş ekler.   sonra(soru, cevap): Claude'la her sohbet cevabından sonra arka planda çağrılır.
"""

from __future__ import annotations

import logging
import re

log = logging.getLogger("jarvis.ek_hafiza")


def _say(intent: str, speak: str, display: str | None = None):
    from jarvis.router.intents import RouterReply

    return RouterReply(intent, speak, display or speak)


# ── Hafıza ──
def _biliyorsun(_: str):
    from jarvis.modules import kisisel

    v = kisisel.notlar()
    if not v:
        return _say("hafiza", "Henüz hakkında not ettiğim bir şey yok.")
    son = ". ".join(n["m"] for n in v[::-1][:3])
    satir = "\n".join(f"- {n['m']}" + (f" (kendim not ettim, {n.get('t', '')[:10]})" if n.get("k") else "") for n in v)
    return _say("hafiza", f"{len(v)} şey biliyorum. {son}.", satir)


def _unut(_: str):
    from jarvis.modules import hafiza, kisisel, ultron
    from jarvis.router import pending

    m = hafiza.son_ogrenilen()
    if not m:
        return _say("hafiza", "Kendiliğimden öğrendiğim bir not yok.")
    if ultron.aktif():
        kisisel.sil(m)
        return _say("hafiza", f"Sildim: {m}.")
    pending.ask("hafiza_sil", metin=m)
    return _say("hafiza", f"Şu notu sileyim mi: {m}? Evet dersen silerim.")


def _unut_evet(data: dict):
    from jarvis.modules import kisisel

    return _say("hafiza", "Sildim." if kisisel.sil(data["metin"]) else "O not zaten yok.")


def _ac_kapa(t: str):
    from jarvis.modules import hafiza

    if hafiza.acik(not t.endswith("kapat")):
        return _say("hafiza", "Tamam, önemli bulduklarımı kendiliğimden not edeceğim.")
    return _say("hafiza", "Tamam, kendiliğimden not almayacağım. \"Aklında tut\" yine çalışır.")


# ── Dosyalar ──
_AD = r"(pdf|dosya|belge|rapor|sunum|slayt|doküman|dokuman|excel|word|özgeçmiş|fatura|cv\b)\w*"
_ZAMAN = r"(indirdiğim|bugünkü|dünkü|geçen (hafta|ay)\w*|bu (haftaki|ayki))"
# İnternet, ekran, posta, pano işleri buraya girmez
_DIS = r"(?!.*\b(youtube\w*|google\w*|internet\w*|spotify|ekran\w*|tarayıcı\w*|site\w*|mail\w*|pano\w*|nasıl|değil)\b)"
_Q = rf"{_DIS}(?P<q>(.*\b{_AD}( \w+)?)|(.*\b{_ZAMAN} .*(fotoğraf|resim|video|ödev)\w*)|((en )?son indirdiğim\w*))"
_SIRA = {"ilkini": 0, "birincisini": 0, "ikincisini": 1, "üçüncüsünü": 2, "dördüncüsünü": 3, "beşincisini": 4,
         "sonuncusunu": -1}
_GOSTERGE = rf"(?P<s>{'|'.join(_SIRA)}|onu|(bu|şu|o) (dosyayı|belgeyi|pdfi|sunumu|raporu))"


def _satirlar(v) -> str:
    from jarvis.modules import dosya

    return "\n".join(f"{i}. {y.name} ({dosya.tarih(y)}, {y.parent.name})" for i, y in enumerate(v, 1))


def _bul(t: str):
    from jarvis.modules import dosya

    v = dosya.ara(_BUL.match(t).group("q"))
    if not v:
        return _say("dosya", "Öyle bir dosya bulamadım. İndirilenler, Masaüstü ve Belgeler'e baktım.")
    dosya.son_yaz(v)
    bas = f"Buldum: {v[0].stem}, {dosya.tarih(v[0])}." if len(v) == 1 else \
        f"{len(v)} dosya buldum. İlki {v[0].stem}, {dosya.tarih(v[0])}."
    return _say("dosya", bas, _satirlar(v))


def _son_indirilen(t: str):
    """"son indirdiğim dosyayı/pdf'i aç / özetle"."""
    from jarvis.modules import dosya

    m = _SON.match(t)
    v = dosya.ara(f"indirdiğim {m.group('tur') or ''}", en_cok=1)
    if not v:
        return _say("dosya", "İndirilenler'de öyle bir dosya bulamadım.")
    dosya.son_yaz(v)
    return _yap(v[0], m.group("is"))


def _yap(yol, is_: str):
    from jarvis.modules import dosya

    if is_ == "aç":
        return _say("dosya", dosya.ac(yol))
    speak, display = dosya.ozetle(yol)
    return _say("dosya", speak, display)


def _gosterge(t: str):
    """"ilkini özetle", "onu aç": yalnız taze bir arama listesi varsa; yoksa cümle Claude'a gider."""
    from jarvis.modules import dosya

    m = _GOSTER.match(t)
    v, secili = dosya.son_al()
    if not v:
        return None
    i = _SIRA.get(m.group("s"), secili)
    if i >= len(v):
        return _say("dosya", f"Listede {len(v)} dosya var.")
    i %= len(v)
    dosya.son_yaz(v, i)
    return _yap(v[i], m.group("is"))


def _adla_ozetle(t: str):
    from jarvis.modules import dosya

    q = _OZET.match(t).group("q")
    # "bu belgeyi", "pdf'i": hangi dosya belli değil → rastgele bir dosya gönderme
    if re.match(r"(bu|şu|o) ", q) or re.fullmatch(r"(pdf|dosya|belge|sunum|slayt|doküman|dokuman|excel|word)\w*", q):
        return None
    v = dosya.ara(q)
    if not v:
        return None
    dosya.son_yaz(v)
    return _yap(v[0], "özetle")


def _klasor(_: str):
    from jarvis.modules import dosya

    v, secili = dosya.son_al()
    return _say("dosya", dosya.klasor_ac(v[secili])) if v else None


_BUL = re.compile(rf"^{_Q} (bul|bulur musun|bulsana|nerede)$")
_SON = re.compile(r"^(en )?son indirdiğim(i| (?P<tur>dosya|pdf|belge|sunum|word|excel|fotoğraf|resim|video)\w*) "
                  r"(?P<is>aç|özetle)$")
_GOSTER = re.compile(rf"^{_GOSTERGE} (?P<is>aç|özetle)$")
_OZET = re.compile(rf"^{_Q} özetle$")

INTENTS: list = [
    ("hafiza", re.compile(r"^(sen )?(benim )?hakkımda (ne|neler) (biliyorsun|öğrendin|hatırlıyorsun)$"), _biliyorsun),
    ("hafiza", re.compile(r"^(en )?son öğrendiğini (unut|sil)$"), _unut),
    ("hafiza", re.compile(r"^kendiliğinden (hatırlamayı|hatırlamanı|not almayı|öğrenmeyi) (kapat|aç)$"), _ac_kapa),
    ("dosya", _SON, _son_indirilen),
    ("dosya", _GOSTER, _gosterge),
    ("dosya", re.compile(r"^((onun|bunun|dosyanın) )?klasörünü (aç|göster)$"), _klasor),
    ("dosya", _BUL, _bul),
    ("dosya", _OZET, _adla_ozetle),
]
EVET: dict = {"hafiza_sil": _unut_evet}


def isler(s) -> None:
    from jarvis.modules import hafiza

    s.add_job(hafiza.bosalt, "interval", minutes=30, id="hafiza_bosalt", replace_existing=True)


def sonra(soru: str, cevap: str) -> None:
    from jarvis.modules import hafiza

    try:
        hafiza.gozle(soru)
    except Exception:  # hafıza hatası diğer eklerin sonra() işini kesmesin
        log.exception("Kendiliğinden hafıza başarısız")
