"""Whisper'ın gürültüden uydurduğu metinleri eler (24 Ara: ajan görevi sürerken "www.feyyaz.tv" ve 200 kez "YouTube" göreve eklendi).

Whisper bunlardan EMİN görünür (güven eşiği yakalamaz). Saf metin işi; bütün dinleme yolları buradan geçer: `stt.transcribe`
(HUD, kulak, Tab, telefon), `stt.parca` (ders) ve kulaktaki Wispr yazısı.
"""

from __future__ import annotations

import re

# Üst üste bu kadar tekrar tek söyleyişe iner; COP kadarı uydurmadır, hepsi atılır
TEKRAR, COP, EN_UZUN = 4, 8, 8
# İnsan bunları gerçekten arka arkaya söyler ("dur dur dur dur"): kaç kez olursa olsun tek söyleyişe iner, emin sayılır
_ISRAR = {"dur", "sus", "yeter", "hayır", "evet", "iptal", "yok", "tamam", "stop", "jarvis", "ultron", "bırak", "kapat", "aç"}
# Tek başına cümle olarak gelirse uydurma (YouTube altyazılarından ezber). Cümlenin içinde geçmesi yetmez.
_CUMLE = re.compile(
    r"(beni |bizi )?(izlediğiniz|dinlediğiniz) için( çok)? teşekkür(ler| ederim| ederiz)?"
    r"|altyazı m ?k|(çeviri ve altyazı|seslendiren)( .{1,30})?"
    r"|(bir sonraki|bir dahaki|diğer) videoda (görüşmek üzere|görüşürüz)( hoşça ?kalın)?"
    r"|(lütfen )?((videoyu|videoları|videomu) )?((beğenmeyi|beğenip|beğenin) (ve )?)?((kanalıma|kanalımıza|kanala) )?abone (olmayı unutmayın|olun)")
_ADRES = re.compile(r"(https?://)?www\.\S+", re.I)  # kimse "www" diye komut vermez; "github.com" kalır


def _sade(w: str) -> str:
    from jarvis.router.intents import normalize

    return normalize(w).replace(" ", "")


def _bozuk(w: str) -> bool:
    """"IŞIĞIMĞĞĞĞĞĞĞ", "hahahahahahahahaha": sözcük içinde takılma (sayılar hariç)."""
    from jarvis.router.intents import tr_lower

    return bool(re.search(r"([^\W\d_])\1{5,}|([^\W\d_]{2,8}?)\2{7,}", tr_lower(w)))


def temizle(text: str) -> tuple[str, bool]:
    """(temiz metin, şüpheli mi). Tamamı uydurmaysa metin boş döner; gerçek komutun peşine takılan uydurma atılır, komut kalır."""
    cumle = [c for c in re.split(r"(?<=[.!?…])\s+", text.strip()) if c]
    kalan = [c for c in cumle if not (_ADRES.fullmatch(c.strip(" .,!?…")) or _CUMLE.fullmatch(_cumle_sade(c)))]
    kel = [w for w in " ".join(kalan).split() if not _bozuk(w)]
    s = [_sade(w) for w in kel]
    out: list[str] = []
    supheli, i = False, 0
    while i < len(kel):
        for n in range(1, EN_UZUN + 1):
            k = s[i:i + n]
            if len(k) < n or not any(k) or all(x.isdigit() for x in k):
                continue
            kez = 1
            while s[i + kez * n:i + (kez + 1) * n] == k:
                kez += 1
            if kez < TEKRAR:
                continue
            israr = all(x in _ISRAR for x in k)
            if kez < COP or israr:
                out += kel[i:i + n]
            supheli |= not israr
            i += kez * n
            kuyruk = s[i:]  # yarıda kesilen son tekrar
            if n > 1 and len(kuyruk) < n and kuyruk == k[:len(kuyruk)]:
                i = len(kel)
            break
        else:
            out.append(kel[i])
            i += 1
    temiz = " ".join(out)
    if not any(_sade(w) for w in out):
        return "", False
    return temiz, supheli


def _cumle_sade(c: str) -> str:
    from jarvis.router.intents import normalize

    return normalize(c)
