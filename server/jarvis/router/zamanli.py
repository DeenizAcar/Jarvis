"""Gecikmeli komut (24 Ara, Deniz: "ışık, ses, uygulama gibi komutlar 5 dakika sonra deyince zamanı gelince çalışır").

"5 dakika sonra ışığı kapat", "saat 23'te bilgisayarı kapat", "ışığı aç, 5 dakika sonra kapat". Yalnız IZINLI niyetler: ajan, mail, silme
ve paylaşım asla ileri zamana kurulmaz. PC'yi kapatmak gibi onaylı işler KURULURKEN sorulur (vakti gelince Deniz başında olmayabilir).
Saklama ve zamanı gelince çalıştırma `modules/commands.py`'de (hatırlatmalarla aynı kalıcı liste).
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from jarvis.router import intents as I

IZINLI = {"isik", "ses", "mod", "youtube", "ekran_kapat", "pc_guc", "git", "uygulama_kapat", "masaustu", "ekran_goruntusu", "ayar"}
_BIRIM = {"saniye": 1, "dakika": 60, "dk": 60, "saat": 3600}
_ZAMAN = re.compile(
    r"\b(?:(?P<s>\d{1,2}|bir) saat )?(?P<n>\d+|bir|yarım|çeyrek) (?P<u>saniye|dakika|dk|saat)(?: sonra(?:ya)?|ya|ye|e)\b"
    r"|\b(?:(?P<gun>bugün|yarın|bu) )?(?P<dilim>saat|sabah|akşam|gece|öğlen|öğleden sonra)(?: saat)? (?P<h>\d{1,2})"
    r"(?: (?P<m>\d{2}|buçuk))? ?(?:de|da|te|ta)\b")
_IPUCU = re.compile(r"\b(saniye|dakika|dk|saat|sabah|akşam|gece|öğlen|öğleden)")
_HER = re.compile(r"\bher (gün|sabah|akşam|gece|hafta|saat)\b ?")
_SORU = re.compile(r"\b(mı|mi|mu|mü|mısın|misin|musun|müsün|ne|neden|nasıl|kaç|kim)\b")
_FIIL = I._FIILLER | {"oyna"}


def _an(m: re.Match, simdi: datetime) -> datetime | str:
    if m.group("n"):
        n = {"bir": 1, "yarım": 0.5, "çeyrek": 0.25}.get(m.group("n")) or float(m.group("n"))
        sn = n * _BIRIM[m.group("u")] + 3600 * int({"bir": 1}.get(m.group("s"), m.group("s") or 0))
        if not 5 <= sn <= 24 * 3600:
            return "En az 5 saniye, en çok 24 saat sonrasına komut kurabiliyorum. Bunu kurmadım."
        return simdi + timedelta(seconds=sn)
    h, dilim, gun = int(m.group("h")), m.group("dilim"), m.group("gun")
    dk = 30 if m.group("m") == "buçuk" else int(m.group("m") or 0)
    if h > 23 or dk > 59:
        return "Bu saati anlayamadım, komutu kurmadım."
    ciplak = dilim == "saat" and 1 <= h <= 12
    if (dilim == "akşam" and 4 <= h < 12) or (dilim in ("öğlen", "öğleden sonra") and 1 <= h <= 6) or (dilim == "gece" and 8 <= h < 12):
        h += 12
    elif dilim == "gece" and h == 12:
        h = 0
    at = simdi.replace(hour=h, minute=dk, second=0, microsecond=0)
    if gun == "yarın":
        return at + timedelta(days=1)
    if ciplak:  # 22:00'de "saat 11'de" 23:00'tür: en yakın gelecek saat
        at = at.replace(hour=h % 12)
        while at <= simdi:
            at += timedelta(hours=12)
    elif at <= simdi:
        if gun:
            return f"Saat {at:%H:%M} geçti, komutu kurmadım."
        at += timedelta(days=1)
    if gun and at.date() != simdi.date():
        return "O saat bugün geçti, komutu kurmadım."
    return at


def _yerlesim_mi(t: str) -> bool:
    ciftler = [I._pairs(c.group(1).strip()) for c in I._CLAUSE.finditer(t)]
    return bool(ciftler) and all(p and all(a and I._known_target(a) for _, a in p) for p in ciftler)


def kurulabilir(t: str) -> bool:
    """Bu (sade) komut ileri zamana kurulabilir mi? HİÇBİR ŞEY çalıştırmaz."""
    if _SORU.search(t) or _ZAMAN.search(t) or _HER.search(t):
        return False
    m = I._PC_GUC.match(t)
    if m and m.group("c") == "aç":
        return False
    if I._YERLESIM.search(t):
        return _yerlesim_mi(t)
    m = re.match(r"(.+) (aç|oyna)$", t)
    if m and I._known_target(m.group(1)):
        return True
    return I._planned(t, lambda ad: ad in IZINLI or (ad.startswith("muzik_") and ad != "muzik_ne"))


def _nesneli(fiil: str, onceki: str) -> str | None:
    """"ışığı aç, 5 dakika sonra kapat": tek kalan fiil önceki komutun nesnesini alır → "ışığı kapat"."""
    if fiil not in _FIIL:
        return None
    k = onceki.split()[:-1]
    return next((c for n in range(len(k), 0, -1) if kurulabilir(c := " ".join([*k[:n], fiil]))), None)


def _parca(p: str, onceki: str, simdi: datetime) -> list[tuple[datetime | None, str, bool]] | str | None:
    """İçinde zaman geçen parça → [(an | None = şimdi, komut, zaman başta mıydı)]; çıkarılamazsa None."""
    t = I._clean(p)
    for v in (t, *I._variants(t)):
        m = _ZAMAN.search(v)
        if not m:
            continue
        once, sonra = v[:m.start()].strip(), re.sub(r"^((da|de|geri|tekrar|yeniden) )+", "", v[m.end():].strip())
        if once and (once.split()[-1].isdigit() or once.split()[-1] in I._TENS):
            continue  # "1 5 saat", "yirmi bir dakika": sayı eksik okundu, sade biçimi denenecek
        an = _an(m, simdi)
        if once and sonra and once.split()[-1] in _FIIL and I._planned(once):  # "ışığı aç 5 dakika sonra kapat"
            k = sonra if kurulabilir(sonra) else _nesneli(sonra, once)
            if k:
                return an if isinstance(an, str) else [(None, once, False), (an, k, True)]
        k = re.sub(r"\s+", " ", f"{once} {sonra}").strip()
        if not kurulabilir(k):
            k = _nesneli(k, onceki) or ""
        if k:
            return an if isinstance(an, str) else [(an, k, not once)]
    return None


def plan(text: str, simdi: datetime | None = None) -> list[tuple[datetime | None, str]] | str | None:
    """[(an | None = hemen, komut)]; söylenecek hata metni; ya da None (gecikmeli komut değil)."""
    simdi = simdi or datetime.now()
    if not _IPUCU.search(I.tr_lower(text)):
        return None
    text = re.sub(r"(\d)[.,:](\d)", r"\1 \2", text)  # "1,5 saat" virgülden bölünmesin
    parts = [p.strip() for p in I._THEN.split(text) if I._clean(p)]  # "Jarvis, …": yalnız hitap olan parça atılır
    if not 1 <= len(parts) <= I.MAX_PARTS:
        return None
    out: list[tuple[datetime | None, str]] = []
    suren: datetime | None = None  # "5 dakika sonra ışığı kapat ve müziği durdur": baştaki zaman ikisine de geçer
    for p in parts:
        t = I._clean(p)
        r = _parca(p, out[-1][1] if out else "", simdi)
        if isinstance(r, str):
            return r
        if r:
            for an, k, basta in r:
                out.append((an, k))
                suren = an if basta else suren
            continue
        zamanli = any(_ZAMAN.search(v) for v in (t, *I._variants(t)))
        k = None if zamanli or not suren else next((v for v in (t, *I._variants(t)) if kurulabilir(v)), None)
        if k:
            out.append((suren, k))
        elif I._planned(p) and (zamanli or not suren):  # hemen yapılacak iş ya da kendi zamanı olan hatırlatma
            out.append((None, t))
        else:
            return None
    return out if any(an for an, _ in out) else None


def _ne_zaman(at: datetime, simdi: datetime, saatli: bool) -> str:
    if saatli:
        return f"{'yarın ' if at.date() > simdi.date() else ''}saat {at:%H:%M} civarı"
    sn = round((at - simdi).total_seconds())
    if sn < 60 or (sn < 120 and sn % 60):
        return f"{sn} saniye sonra"
    h, dk = divmod(round(sn / 60), 60)
    return " ".join(x for x in (f"{h} saat" if h else "", f"{dk} dakika" if dk else "") if x) + " sonra"


def _sorulur(k: str, from_model: bool) -> bool:
    """Bu komut hemen söylenseydi onay ister miydi? (kapatma, çok pencereli uygulama)"""
    from jarvis.agent import apps
    from jarvis.config import load_config
    from jarvis.modules import ultron

    if ultron.aktif():
        return False
    m = I._PC_GUC.match(k)
    if m:
        e = "kilitle" if m.group("a") else "uyut" if m.group("b") else "yeniden_baslat" if m.group("c").startswith("yeniden") else "kapat"
        return from_model or e in load_config().pc.confirm
    m = I._APP_KAPAT.match(k)
    n = apps.count_windows(m.group("app")) if m and not I._ISIK.match(k) and not I._SES.match(k) else None
    return bool(n and n[1] > 1)


def _kur(satirlar: list[list], phone: bool, onayli: bool) -> None:
    from jarvis.modules import commands

    for iso, k in satirlar:
        commands.add_command(datetime.fromisoformat(iso), k, from_phone=phone, onayli=onayli)


def dene(text: str, phone: bool, from_model: bool) -> I.RouterReply | None:
    simdi = datetime.now()
    p = plan(text, simdi)
    if p is None:
        if _HER.search(I._clean(text)) and isinstance(plan(re.sub(r"\bher (gün |hafta )?", "", I._clean(text)), simdi), list):
            return I._say("gecikmeli", "Tekrarlanan komut kuramıyorum, şimdi de yapmadım. Tek seferlik istersen her demeden söyle.")
        return None
    if isinstance(p, str):
        return I._say("gecikmeli", p)
    hemen = [I._route_one(k, phone, from_model) or I._say("olmadi", f"Şunu yapamadım: {k}.") for an, k in p if an is None]
    ileri = [(an, k) for an, k in p if an]
    saatli = not re.search(r"\b(saniye|dakika|dk)|saat(e| sonra)", " ".join((I._clean(text), *I._variants(I._clean(text)))))
    ne = "; ".join(f"{_ne_zaman(an, simdi, saatli)}: {k}" for an, k in ileri)
    satir = [[an.isoformat(), k] for an, k in ileri]
    if any(_sorulur(k, from_model) for _, k in ileri):
        from jarvis.router import pending

        pending.ask("zamanli", rows=satir, phone=phone)
        son = I._say("gecikmeli", f"Şunu kurayım mı? {ne}. Vakti gelince bir daha sormam.")
    else:
        _kur(satir, phone, False)
        son = I._say("gecikmeli", f"Tamam, {ne}.", "\n".join(f"⏱ {an:%H:%M:%S}: {k}" for an, k in ileri))
    r = [*hemen, son]
    return I.RouterReply("gecikmeli", " ".join(x.speak for x in r), "\n".join(x.display for x in r),
                         next((x.action for x in r if x.action), None), [u for x in r for u in (x.urls or [])] or None)


def evet(data: dict) -> I.RouterReply:
    _kur(data["rows"], data.get("phone", False), True)
    return I._say("gecikmeli", "Kurdum. Vazgeçersen zamanlayıcıyı iptal et de.")


def calistir(komut: str, phone: bool, onayli: bool) -> I.RouterReply | None:
    """Vakti gelen komut. route() değil: Deniz'in o sırada cevap beklediği soruyu düşürmesin."""
    I._ctx.set({"phone": phone, "model": False, "text": komut, "onayli": onayli})
    try:
        return next((r for v in (komut, *I._variants(komut)) if (r := I._match(v))), None)
    finally:
        I._ctx.set({"phone": False, "model": False, "text": "", "onayli": False})


# "ışığı kapatmayı iptal et", "bilgisayarı kapatma", "kapatmayı iptal et"
IPTAL = re.compile(r"^(?P<k>.+?)m[ae]((y[ıi])? (iptal et|iptal|vazgeç)|(kt[ae]n|d[ae]n) vazgeç(tim)?)?$")


def iptal(t: str) -> I.RouterReply | None:
    from jarvis.modules import commands

    k = IPTAL.match(t).group("k")
    v = commands.cancel_commands(lambda c: c == k or (" " not in k and c.split()[-1] == k))
    return I._say("gecikmeli", "İptal ettim: " + ", ".join(v) + ".") if v else None
