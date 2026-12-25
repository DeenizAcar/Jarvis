"""Sesi benzeyen komut (26 Ara, 2. tur): "sesi kız" → "sesi kıs", "Ultronos ekmeyi kapattı" → "sekmeyi kapat".

Kalıba uymayan söz bilinen komutlarla SES olarak karşılaştırılır (harf değil: z/s, d/t, ı/i ucuz; boşluk neredeyse bedava, Whisper sözcükleri kaydırıyor).
Model yok, birkaç ms. Çok yakınsa ve ikinci aday uzaksa yapılır; arada kalırsa Jarvis sorar ("… mi dedin?"), Ultron'da Claude'a ipucu olarak gider.
Burada yalnız geri alınabilir, zararsız işler var; güç işi hep sorulur, silme/gönderme/ajan hiç aday olmaz. Ölçüm: scripts/olcum/ses_dogruluk.py"""

from __future__ import annotations

import json
import re
import time
from functools import lru_cache

# Sorulmadan yapılabilen niyetler. Serbest metin alanlar ("… çal", "… ara") YOK: her söz onlara benzetilebilir
HEMEN = {"isik", "ses", "muzik_ses", "muzik_durdur", "muzik_devam", "muzik_sonraki", "muzik_onceki", "muzik_ne", "kaydir", "video", "kisayol", "git", "youtube",
         "masaustu", "ekran_goruntusu", "saat", "tarih", "hava", "takvim", "odev", "not", "devamsizlik", "haber", "pano", "zaman_durum", "pc_durum", "kontrol",
         "mail_liste", "pencereye", "oyunlar"}
# Tek sözcüğü düzelterek varılabilenler: kalıbı gevşek olanlar ("hava attı bana" → hava) burada yok
TEK = {"isik", "ses", "muzik_ses", "muzik_durdur", "muzik_devam", "muzik_sonraki", "muzik_onceki", "kaydir", "video", "kisayol", "git", "youtube", "uygulama_kapat"}
SOR = {"pc_guc", "ekran_kapat", "uygulama_kapat", "zaman_iptal"}  # yalnız "… mi dedin?" ile
KESIN, BELKI, ARA = 0.115, 0.18, 0.05
_ASLA = re.compile(r"^bilgisayarı (?:kapat|uyut|yeniden)|^pcyi (?:kapat|uyut|yeniden)")  # yanlış duyuş bunları sordurmasın bile
KV, EN_COK = "benzer_evet", 100

_UYG = ("chrome", "spotify", "youtube", "discord", "steam", "claude", "github desktop", "whatsapp", "gmail", "not defteri", "hesap makinesi")
_EK = ("sesi kıs", "sesi aç", "sesi artır", "spotifyın sesini kıs", "spotifyın sesini aç", "spotifyın sesini yüzde {n} kıs", "spotifyın sesini yüzde {n} aç",
       "ışığı söndür", "ışıkları kapat", "ışıkları aç", "ışığı yüzde {n} getir", "ışığı yüzde {n} al", "kapanan sekmeyi geri aç", "müziği aç", "müziği kapat", "şarkıyı değiştir", "şarkıyı geç",
       "videoyu durdur", "videoyu devam ettir", "videoyu {n} saniye ileri al", "videoyu {n} saniye geri al", "{n} saniye ileri al", "{n} saniye geri al",
       "bir tane video aç", "açıklamayı aç", "yeni sekme aç", "bir sekme aç", "sekmeyi geri aç", "ilk sekmeye geç", "son sekmeye geç",
       "iki kat hızlan", "iki kat daha hızlan", "hızlandır", "yavaşlat", "aşağı doğru sürekli kaydır", "sürekli aşağı kaydırmaya başla",
       "ödevlerim ne durumda", "bugün hava nasıl", "masaüstüne dön", "bilgisayarı kilitle", "ekranı kapat")
_FIIL = ("aç kapat kıs artır azalt durdur başlat getir götür taşı kaydır hızlan hızlandır yavaşla yavaşlat kilitle göster geç söndür yükselt düşür yap al dön değiştir "
         "tıkla küçült büyüt yenile").split()
_AD = ("sesi sesini ışığı ışıkları müziği şarkıyı şarkı videoyu video sekmeyi sekme pencereyi pencere ekranı monitöre monitör sayfayı saniye dakika yüzde ileri geri aşağı yukarı "
       "yan ana önüme spotify spotifyın youtube chrome discord hava ödevim takvim").split()

# ── Sesçe uzaklık ──
_YABANCI = (("youtube", "yutub"), ("spotify", "spotifay"), ("chrome", "krom"), ("discord", "diskord"), ("claude", "klod"), ("cloud", "klod"), ("github", "githab"), ("desktop", "desktap"),
            ("whatsapp", "vatsap"), ("steam", "stim"), ("gmail", "cimeyl"), ("tch", "ç"), ("sh", "ş"), ("ch", "ç"), ("ph", "f"), ("w", "v"), ("x", "ks"), ("q", "k"), ("â", "a"), ("î", "i"), ("û", "u"))
_YAKIN: dict[tuple[str, str], float] = {}
for _grup, _c in (("ıiuü", .3), ("oö", .3), ("ou", .45), ("öü", .45), ("ae", .45), ("ei", .5), ("aı", .5), ("sz", .2), ("sş", .4), ("zş", .5), ("td", .2), ("pb", .2), ("kg", .25),
                  ("kğ", .4), ("gğ", .2), ("cç", .25), ("cj", .3), ("çş", .5), ("çt", .6), ("fv", .4), ("vb", .6), ("mn", .4), ("yğ", .4), ("lr", .7), ("yi", .5), ("vu", .5)):
    for _a in _grup:
        for _b in _grup:
            if _a != _b:
                _YAKIN[_a, _b] = _c
_DUSER = {" ": .1, "ğ": .25, "h": .45, "y": .5, "v": .6, "r": .7, "n": .7, "l": .8, **dict.fromkeys("aeıioöuü", .6)}
_UNLU = set("aeıioöuü")


@lru_cache(4096)
def ses(t: str) -> str:
    for a, b in _YABANCI:
        t = t.replace(a, b)
    return re.sub(r"([^\d])\1+", r"\1", t)


def uzaklik(a: str, b: str, sinir: float = 9e9) -> float:
    """Ağırlıklı düzenleme uzaklığı; sınırı aşınca erken bırakır."""
    onceki = [0.0]
    for y in b:
        onceki.append(onceki[-1] + _DUSER.get(y, 1.0))
    for x in a:
        dx = _DUSER.get(x, 1.0)
        satir = [onceki[0] + dx]
        for j, y in enumerate(b, 1):
            satir.append(min(onceki[j - 1] + (0.0 if x == y else _YAKIN.get((x, y), 1.0)), onceki[j] + dx, satir[-1] + _DUSER.get(y, 1.0)))
        if min(satir) > sinir:
            return 9e9
        onceki = satir
    return onceki[-1]


def _oran(a: str, b: str, sinir: float) -> float:
    n = max(1, len(b.replace(" ", "")))
    return uzaklik(a, b, sinir * n) / n


# ── Adaylar ──
@lru_cache(1)
def _hazir() -> tuple[str, ...]:
    """Bilinen komut cümleleri; niyeti izinli olmayan hiç girmez."""
    from jarvis.router import intents as I, liste

    ham = [c for _, c, _ in liste.K.values() if c and "{a}" not in c] + list(_EK) + [f"{u} aç" for u in _UYG]
    return tuple(dict.fromkeys(c for c in (I.normalize(c.replace("{n}", "77")).replace("77", "{n}") if "{n}" in c else I.normalize(c) for c in ham)
                               if I._plan(c.replace("{n}", "20"), HEMEN | SOR) and not _ASLA.search(c)))


@lru_cache(1)
def _sozcukler() -> frozenset[str]:
    return frozenset([*_FIIL, *_AD, *(w for c in _hazir() for w in c.split() if not w.startswith("{"))])


# Anlatı, olumsuz, soru: "ışığı kapatma", "sesi kıstım", "müziği kapattılar mı" komut yapılmaz
_DEGIL = re.compile(r"\b(?:değil|diye|dedi|dedim|dün|sakın|neden|niye|niçin|çünkü|keşke|hakkında|eğer|gibi|sence|acaba)\b|(?:m[ae]|m[ae]sın|m[ae]y[ıi]n|[td][ıiuü](?:m|n|k|lar|ler)|m[ıiuü]ş\w*|[ıiuü]yor\w*|[ae]cak\w*|[ae]ceğ\w*)$"
                    r"|\b(?:ama|bence|galiba|herhalde)\b")
_AD_YAPISIK = re.compile(r"^(?:hey )?(?:[uüoa]ltr[oa]n|jarvis)(?=\S)")


def _temiz(metin: str) -> str:
    from jarvis.router import intents as I

    t = _AD_YAPISIK.sub("", re.sub(r"^(?:hey )?[uüoa]ltr[oa]n\s+", "", I._clean(metin)))
    t = re.sub(r"^(?:hayır|yok|ama) (?=\S+ )", "", t)
    t = re.sub(r"\b(on|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan|yüz)(?=ya[pb]$)", r"\1 ", t)  # "elliyap"
    v = I._simplify(t)
    return (v[0] if v else t).strip()


def bul(metin: str) -> tuple[str, bool] | None:
    """(komut cümlesi, kesin mi) | None. Hiçbir şey çalıştırmaz."""
    from jarvis.router import intents as I

    t = _temiz(metin)
    if not 5 <= len(t) <= 60 or not 1 <= len(t.split()) <= 8:
        return None
    if (c := _ogrenilen().get(t)) and I._plan(c, HEMEN | SOR):
        return c, I._plan(c, HEMEN) is not None
    if _DEGIL.search(t):
        return None
    a, sayi = ses(t), re.findall(r"\d+", t)
    v: dict[str, float] = {}
    for c in _hazir():
        if "{n}" in c:
            if len(sayi) != 1:
                continue
            c = c.replace("{n}", sayi[0])
        elif sayi:
            continue
        b = ses(c)
        if abs(len(a) - len(b)) <= 0.4 * len(b) + 1 and (o := _oran(a, b, BELKI + ARA)) < BELKI + ARA:
            v[c] = o
    # Tek sözcüğü düzeltince bilinen bir komut oluyor mu ("spotifyın sesini 10 kız")
    w, bilinen = t.split(), _sozcukler()
    for i, s in enumerate(w) if 2 <= len(w) <= 7 else ():
        if s in bilinen or s.isdigit() or not all(z in bilinen or z.isdigit() or I._known_target(z) for z in w[:i] + w[i + 1:]):
            continue
        x = ses(s)
        for y in bilinen:
            z = ses(y)
            if abs(len(x) - len(z)) <= 2 and (u := uzaklik(x, z, 1.01)) <= min(1.0, 0.34 * len(z)):
                c = " ".join([*w[:i], y, *w[i + 1:]])
                if c not in v and not _ASLA.search(c) and I._plan(c, TEK):
                    v[c] = u / len(ses(" ".join(w)).replace(" ", ""))
    if not v:
        return None
    sira = sorted(v.items(), key=lambda x: x[1])
    c, o = sira[0]
    is_ = _is(c)
    rakip = next((y for z, y in sira[1:] if _is(z) != is_), 1.0)
    if o > BELKI or rakip - o < 0.01:
        return None
    return c, o <= KESIN and rakip - o >= ARA and I._plan(c, HEMEN) is not None


def _is(c: str) -> tuple:
    """Aynı işin iki söylenişi rakip sayılmaz: niyet + yön + sayı."""
    from jarvis.router import intents as I

    f = {"söndür": "kapat", "azalt": "kıs", "düşür": "kıs", "yükselt": "aç", "artır": "aç", "arttır": "aç", "hızlandır": "hızlan", "yavaşlat": "yavaşla"}
    s = [f.get(x, x) for x in c.split()]
    yon = tuple(sorted({x for x in s if x in _FIIL or x in ("ileri", "geri", "yukarı", "aşağı", "önceki", "sonraki", "ana", "yan", "yeni", "ilk", "son", "yarın", "sürekli")
                        or x in ("bilgisayarın", "yeniden")}))
    return I._plan(c, HEMEN | SOR), yon, tuple(re.findall(r"\d+", c))


# ── Onaylananlar: "evet" denen karşılık bir daha sorulmaz ──
def _ogrenilen() -> dict:
    from jarvis.storage.db import kv_get

    try:
        v = json.loads(kv_get(KV) or "{}")
        return v if isinstance(v, dict) else {}
    except ValueError:
        return {}


_soruldu: dict[str, float] = {}


def dene(metin: str, phone: bool = False, adsiz: bool = False):
    """Kalıba uymayan söz için → RouterReply | None. Adsız sözde yalnız kesin olan yapılır, soru sorulmaz."""
    from jarvis.agent import core
    from jarvis.modules import ultron
    from jarvis.router import intents as I, pending

    r = bul(metin)
    if r is None:
        return None
    c, kesin = r
    if kesin:
        x = I.tek_komut(c, phone)
        if x is not None:
            x.display = f"{x.display}\n\n_\"{c}\" anladım._"
        return x
    t = _temiz(metin)
    if adsiz or ultron.aktif() or core.running() or time.monotonic() - _soruldu.get(t, -1e9) < 600:
        return None  # Claude karar verir (ipucu ile); aynı soru iki kez sorulmaz
    _soruldu[t] = time.monotonic()
    if I._plan(c, {"pc_guc"}):  # kendi sorusunu sorar: "Bilgisayarı kilitleyeyim mi?"
        return I.tek_komut(c, phone)
    pending.ask("benzer", cumle=c, soz=t)
    return I._say("benzer", f"{c[:1].replace('i', 'İ').replace('ı', 'I').upper()}{c[1:]} mi dedin?")


def ipucu(metin: str) -> str:
    """Claude'a: ses olarak en yakın komut."""
    r = bul(metin)
    return f"\n\n[Ses benzerliği: söz bozuk duyulmuşsa \"{r[0]}\" denmiş olabilir; anlam uymuyorsa yok say.]" if r else ""


def evet(d: dict):
    from jarvis.router import intents as I
    from jarvis.storage.db import kv_set

    v = _ogrenilen()
    v.pop(d["soz"], None)
    v[d["soz"]] = d["cumle"]
    kv_set(KV, json.dumps(dict(list(v.items())[-EN_COK:]), ensure_ascii=False))
    return I.tek_komut(d["cumle"]) or I._say("olmadi", "Yapamadım.")
