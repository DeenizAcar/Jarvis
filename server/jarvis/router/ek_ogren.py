"""Yönlendirici ek kalıpları: Deniz'i öğrenme (ses düzeltmeleri, alışkanlık, tarz, Deniz sayfası, özellik fikri) ve Wispr.

Hepsi yalnız Deniz'in ağzından çalışır: cümleyi Claude yazdıysa (`run`) kalıplar None döner.
"""

from __future__ import annotations

import logging
import re

log = logging.getLogger("jarvis.ek_ogren")


def _say(text: str, display: str | None = None, intent: str = "ogren"):
    from jarvis.router import intents

    return intents._say(intent, text, display)


def _denizden(fn):
    def _(t: str):
        from jarvis.router import intents

        return None if intents._ctx.get()["model"] else fn(t)
    return _


def _sil_sor(tur: str, kimlik: str, ne: str):
    """Jarvis'te sorar, Ultron'da doğrudan siler."""
    from jarvis.modules import tanima, ultron
    from jarvis.router import pending

    if ultron.aktif():
        tanima.sil(tur, kimlik)
        return _say(f"Sildim: {ne}.")
    pending.ask("ogren_sil", tur=tur, id=kimlik)
    return _say(f"Şunu sileyim mi: {ne}?")


def _evet_sil(d: dict):
    from jarvis.modules import tanima

    return _say("Sildim." if tanima.sil(d["tur"], d["id"]) else "O zaten yok.")


# ── Ses düzeltmeleri ──
_OGRET = re.compile(r"^(ben )?(?P<y>.{3,40}?) (dersem|dediğimde|duyarsan|duyduğunda) (?P<d>.{3,40}?) (anla|olarak anla|demek istiyorum|yaz)$")


def _ogret(t: str):
    from jarvis.modules import sozluk

    m = _OGRET.match(t)
    return _say(sozluk.ogret(m.group("y"), m.group("d")))


def _duzeltmeler(_: str):
    from jarvis.modules import sozluk

    v = [x for x in sozluk.liste() if x["n"] >= sozluk.ESIK]
    if not v:
        return _say("Henüz öğrendiğim bir ses düzeltmesi yok. \"X dersem Y anla\" diye öğretebilirsin.")
    return _say(f"{len(v)} ses düzeltmesi öğrendim.", "\n".join(f"- \"{x['y']}\" → {x['d']}" for x in reversed(v)))


_DUZELTME_SIL = re.compile(r"^(?P<y>.{3,40}?) düzeltmesini (unut|sil)$")


def _duzeltme_sil(t: str):
    from jarvis.modules import sozluk

    y = sozluk._k(_DUZELTME_SIL.match(t).group("y"))
    x = next((x for x in sozluk.liste() if x["y"] == y or sozluk._k(x["d"]) == y), None)
    return _sil_sor("ses", x["y"], f"\"{x['y']}\" → {x['d']}") if x else _say("Öyle bir düzeltme yok.")


# ── Alışkanlıklar ──
def _aliskanliklar(_: str):
    from jarvis.modules import aliskanlik

    v = aliskanlik.liste()
    if not v:
        return _say("Henüz belirgin bir alışkanlığını görmedim. Aynı işi birkaç gün aynı saatte istersen öğrenirim.")
    s = "\n".join(f"{i}. {aliskanlik.anlat(a)} ({'kendim yapıyorum' if a['emin'] else 'önce soruyorum'})" for i, a in enumerate(v, 1))
    return _say(f"{len(v)} alışkanlığını biliyorum. İlki: {aliskanlik.anlat(v[0])}.", s, "sure")


_AL_SIL = re.compile(r"^(?P<q>.{3,60}?) alışkanlığ(ını|ımı) (unut|sil|bırak)$")
_SIRA = {"birinci": 0, "ilk": 0, "ikinci": 1, "üçüncü": 2, "dördüncü": 3, "beşinci": 4}


def _aliskanlik_sil(t: str):
    from jarvis.modules import aliskanlik

    q, v = _AL_SIL.match(t).group("q"), aliskanlik.liste()
    i = _SIRA.get(q, int(q) - 1 if q.isdigit() else -1)
    a = v[i] if 0 <= i < len(v) else next((a for a in v if q in a["c"] or a["c"] in q), None)
    return _sil_sor("aliskanlik", a["k"], aliskanlik.anlat(a)) if a else _say("Öyle bir alışkanlık bulamadım.")


def _bunu_yapma(_: str):
    from jarvis.modules import aliskanlik

    s = aliskanlik.bunu_yapma()
    return _say(s) if s else None


def _al_ac(t: str):
    from jarvis.modules import aliskanlik

    if aliskanlik.acik(not t.endswith("kapat")):
        return _say("Tamam, alışkanlıklarını kendim yapacağım, emin olmadığımı soracağım.")
    return _say("Tamam, kendiliğimden bir şey yapmayacağım.")


def _evet_aliskanlik(d: dict):
    from jarvis.modules import aliskanlik

    return _say(aliskanlik.evet(d["k"], d["c"]))


# ── Tarz ──
_FIIL = r"(konuş|konuşma|cevap ver|cevap verme|de|deme|söyle|söyleme|anlat|anlatma|hitap et|hitap etme|yaz|yazma|espri yap|espri yapma)"
_TARZ = re.compile(rf"^((bundan sonra|artık|her zaman|bir daha(?=.*m[ae]$)) (?P<a>.{{2,80}}? {_FIIL}|{_FIIL})|(?P<b>(daha |biraz daha )?(kısa|uzun|ayrıntılı|detaylı|resmi|samimi|yavaş yavaş|sade) (konuş|cevap ver|anlat)))$")


def _tarz(t: str):
    from jarvis.modules import tarz

    m = _TARZ.match(t)
    s = m.group("a") or m.group("b")
    if t.startswith("bir daha") or (t.startswith("artık") and s.endswith("me")):
        s = "bir daha " + s if t.startswith("bir daha") else s
    return _say(tarz.ekle(s))


def _tarzlar(_: str):
    from jarvis.modules import tarz

    v = tarz.liste()
    return _say(f"{len(v)} tarz kuralın var: " + ", ".join(x["m"] for x in v[:4]) + ".", "\n".join(f"- {x['m']}" for x in v)) if v else \
        _say("Tarz kuralın yok. \"Bundan sonra kısa konuş\" gibi söyleyebilirsin.")


_TARZ_SIL = re.compile(r"^(?P<q>.{2,80}?) (tarz )?kuralını (unut|sil|kaldır)$")


def _tarz_sil(t: str):
    from jarvis.modules import kisisel, tarz

    q = _TARZ_SIL.match(t).group("q")
    x = next((x for x in tarz.liste() if q in kisisel._kucuk(x["m"])), None)
    return _sil_sor("tarz", x["m"], x["m"]) if x else None


# ── Deniz sayfası, mail, fikir, Wispr ──
def _sayfa(_: str):
    from jarvis.modules import pc
    from jarvis.router import intents

    if intents._ctx.get()["phone"]:
        return _say("Deniz sayfası yalnız bilgisayarda açılıyor. Burada \"hakkımda ne biliyorsun\" diyebilirsin.")
    from jarvis.config import load_config

    pc.open_url(f"http://127.0.0.1:{load_config().server.port}/deniz")
    return _say("Hakkında bildiklerimi açtım. Oradan düzeltebilir ya da silebilirsin.")


def _mail(t: str):
    from jarvis.modules import posta, tanima

    if not tanima.mail_acik(not t.endswith("me")):
        return _say("Tamam, maillerinden öğrenmeyeceğim.")
    return _say("Tamam, maillerinin yalnız kimden geldiğine ve konusuna bakıp öğreneceğim." +
                ("" if posta.bagli() else " Ama Gmail şifresi henüz girilmemiş."))


def _fikir(_: str):
    from jarvis.modules import tanima

    f = tanima.fikir()
    if not f:
        return _say("Şu an yeni bir özellik fikrim yok.", intent="gelistir")
    return _say(f"{f['fikir']} İstersen \"fikrini yap\" de.", f"**{f['fikir']}**\n{f['neden']}\n\nYazacağım: {f['istek']}", "gelistir")


def _fikir_yap(_: str):
    from jarvis.modules import gelistir, tanima

    f = tanima.fikir()
    if not f:
        return None
    s = gelistir.basla(f["istek"])
    if s.startswith("Başladım"):
        tanima.fikir_sil()
    return _say(s, intent="gelistir")


def _fikir_yok(_: str):
    from jarvis.modules import tanima

    if not tanima.fikir():
        return None
    tanima.fikir_sil()
    return _say("Tamam, onu bıraktım. Haftaya başka bir şey düşünürüm.", intent="gelistir")


def _wispr(t: str):
    from jarvis.voice import wispr

    if t.endswith("kapat"):
        wispr.acik(False)
        return _say("Tamam, Tab'da da yalnız bilgisayardaki ses tanıma dinleyecek.")
    wispr.acik(True)
    return _say("Tamam, Tab'a basılı tutunca Wispr da dinleyecek." + ("" if wispr.calisiyor() else " Ama Wispr şu an açık değil."))


INTENTS: list = [(ad, k, _denizden(f)) for ad, k, f in [
    ("ogren", _OGRET, _ogret),
    ("ogren", re.compile(r"^(ses|öğrendiğin) düzeltmeler(ini|in|i)( (göster|söyle|neler))?$"), _duzeltmeler),
    ("ogren", _DUZELTME_SIL, _duzeltme_sil),
    ("sure", re.compile(r"^(benim )?(hangi )?alışkanlıklarım(ı)?( neler| ne| göster| söyle| biliyor musun)?$"), _aliskanliklar),
    ("ogren", re.compile(r"^(alışkanlıkları(mı)?|alışkanlıklarımı) (kendin yapmayı |yapmayı |öğrenmeyi )?(aç|kapat)$"), _al_ac),
    ("ogren", _AL_SIL, _aliskanlik_sil),
    ("ogren", re.compile(r"^(bunu|onu) (bir daha |artık |kendin |kendiliğinden )*yapma$"), _bunu_yapma),
    ("ogren", _TARZ, _tarz),
    ("ogren", re.compile(r"^(tarz|konuşma) kurallar(ım|ın|ı)( neler| göster)?$"), _tarzlar),
    ("ogren", _TARZ_SIL, _tarz_sil),
    ("ogren", re.compile(r"^(deniz sayfasını|hakkımdaki sayfayı|hakkımda bildiklerini) (aç|göster)$"), _sayfa),
    ("ogren", re.compile(r"^mail(ler)?(im|imi|lerim|lerimi)?den (öğren|öğrenme)$"), _mail),
    ("gelistir", re.compile(r"^(yeni )?(bir )?(özellik )?fikrin (ne|var mı|neydi)$"), _fikir),
    ("gelistir", re.compile(r"^(bu )?fikrini (yap|uygula|yaz|ekle)$"), _fikir_yap),
    ("gelistir", re.compile(r"^(bu )?fikrini (istemiyorum|beğenmedim|boşver|sil|yapma)$"), _fikir_yok),
    ("ogren", re.compile(r"^(wispr|whispr|whisper|visper|wisper)( flow)? (ile dinlemeyi (kapat|aç)|bağlantısını (kapat|aç)|ile dinle)$"), _wispr),
]]
EVET: dict = {"ogren_sil": _evet_sil, "aliskanlik": _evet_aliskanlik}


def isler(s) -> None:
    from jarvis.modules import aliskanlik, tanima

    s.add_job(aliskanlik.bak, "interval", minutes=5, id="aliskanlik", coalesce=True, max_instances=1)
    # Saat başı bakılır, günde/haftada bir çalışır: PC o saatte kapalıysa kaçmasın
    s.add_job(tanima.gunluk, "interval", hours=1, id="tanima", coalesce=True, max_instances=1)
    s.add_job(tanima.haftalik, "interval", hours=3, id="ozellik_fikri", coalesce=True, max_instances=1)


def sonra(soru: str, cevap: str) -> None:
    pass
