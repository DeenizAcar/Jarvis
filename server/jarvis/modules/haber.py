"""Komutla okunan RSS/Atom. Kaynak metni hiçbir zaman modele veya yönlendiriciye gitmez."""
from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from email.utils import parsedate_to_datetime
import html
import json
import re
import secrets
import ssl
import threading
import time
import urllib.error
from urllib.parse import urlsplit
import urllib.request
import xml.etree.ElementTree as ET

from jarvis.storage.db import Device, kv_get, kv_set, select, session
from jarvis.testguard import real_effect

# Yayın ve fotoğraf sunucuları sabit. Akıştan gelen keyfî bir adrese istek yapılmaz.
YAYIN = {
    "TRT Haber": ("www.trthaber.com", "https://www.trthaber.com/{}.rss", "sondakika"),
    "Habertürk": ("www.haberturk.com", "https://www.haberturk.com/rss/{}.xml", "manset"),
    "NTV": ("www.ntv.com.tr", "https://www.ntv.com.tr/{}.rss", "son-dakika"),
}
FOTO = {"trthaberstatic.cdn.wp.trt.com.tr", "im.haberturk.com", "cdn1.ntv.com.tr",
        "cdn2.ntv.com.tr", "cdn3.ntv.com.tr", "cdn4.ntv.com.tr", "ncdn.ntv.com.tr", "images.ntv.com.tr",
        *(v[0] for v in YAYIN.values())}
BOLUM = {"spor", "ekonomi", "dunya", "teknoloji", "saglik", "gundem"}
TAKIM = {"galatasaray", "fenerbahce", "besiktas", "trabzonspor"}
KOMUT = {"sonraki": "next", "geri": "back", "önceki": "back", "bunu aç": "open",
         "bunu telefona gönder": "send", "dur": "stop"}
GENEL_YAS, KONU_YAS = 48 * 3600, 7 * 86400  # konu aramasında iki gün az geliyor; kartta tarih yazıyor
EKRAN = "ekran görüntüsünü telefona gönder"


class YonlendirmeYok(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def _baglam(certifi_ile: bool) -> ssl.SSLContext:
    """Python, Windows deposunda henüz olmayan kök sertifikayı indirmiyor (Habertürk, 31 Ara): önce certifi listesi."""
    if certifi_ile:
        try:
            import certifi

            return ssl.create_default_context(cafile=certifi.where())
        except (ImportError, OSError):
            pass
    return ssl.create_default_context()


@real_effect(b"")
def indir(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for ilk in (True, False):  # ikinci deneme Windows deposuyla: bağlantıyı tarayan antivirüsün kökü yalnız oradadır
        try:
            acici = urllib.request.build_opener(YonlendirmeYok, urllib.request.HTTPSHandler(context=_baglam(ilk)))
            with acici.open(req, timeout=4) as r:
                data = r.read(3_000_001)
                return data if len(data) <= 3_000_000 else b""
        except OSError as e:  # sunucu cevap verdiyse ya da yavaşsa tekrarı yalnız bekletir
            if not ilk or isinstance(e, urllib.error.HTTPError) or isinstance(getattr(e, "reason", e), TimeoutError):
                raise
    return b""


def adres(url, hosts):
    if url.startswith("http://"):
        url = "https://" + url[7:]
    try:
        u = urlsplit(url)
        if u.scheme == "https" and u.netloc in hosts and "\\" not in url and len(url) <= 1500:
            return url
    except ValueError:
        pass
    return ""


def sade(s):
    return s.translate(str.maketrans("IİıŞşÇçĞğÜüÖö", "Iiissccgguuoo")).lower()


def metin(s):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", s)).split())


def oku(data, ad, konu, now, yas=GENEL_YAS):
    if not data or b"\0" in data or re.search(br"<!DOCTYPE|<!ENTITY", data, re.I):
        return []
    try:
        root = ET.fromstring(data)
    except (ET.ParseError, LookupError, ValueError):
        return []
    out = []
    host = YAYIN[ad][0]
    for item in (root.findall(".//{*}item") or root.findall(".//{*}entry"))[:100]:
        def alan(*keys):
            return next((v.strip() for key in keys if (v := item.findtext("{*}" + key))), "")

        title = metin(alan("title"))
        raw = alan("description", "summary", "content")
        summary = metin(raw)
        if konu and not all(w in sade(title + " " + summary) for w in konu.split()):
            continue
        link = alan("link") or next((x.get("href") for x in item.findall("{*}link") if x.get("href")), "")
        link = adres(link, {host, host.removeprefix("www.")})
        if not link or not title or len(title) > 240:
            continue
        date = alan("pubDate", "published", "updated", "date")
        try:
            dt = datetime.fromisoformat(date) if date[:4].isdigit() else parsedate_to_datetime(date)
            stamp = dt.timestamp()
        except (ValueError, TypeError, OverflowError, OSError):
            continue
        if not -300 <= now - stamp <= yas:
            continue
        urls = [x.get("url", "") for x in item.iter() if x.tag.split("}")[-1] in ("enclosure", "content", "thumbnail", "image")]
        urls += [alan("image", "imageUrl", "resim", "url")]
        urls += re.findall(r"""<img\b[^>]*?\bsrc=["']([^"']+)""", raw, re.I)
        img = next((safe for u in urls if (safe := adres(u, FOTO))), "")
        # Yalnız seçilen yayının kendi cümlesi. Kırpılmış cümleyi kesin bir iddia gibi sunma.
        first = re.split(r"(?<=[.!?])\s+(?=[A-ZÇĞİÖŞÜ])", summary, 1)[0]
        if len(first) > 300 or first == title:
            first = ""
        out.append(dict(title=title, summary=first, link=link, photo=img, stamp=stamp, sources=[ad]))
    return out


def birlestir(items):
    groups = []
    for item in sorted(items, key=lambda i: -i["stamp"]):
        words = re.findall(r"[a-z0-9]+", sade(item["title"]))
        keys = {w[:6] for w in words if len(w) >= 3 and w not in {"bir", "icin", "son", "dakika", "ile", "yeni"}}
        nums = re.findall(r"\d+(?:[.,]\d+)?", item["title"])
        for old, k, n in groups:
            ortak, en_cok = len(keys & k), max(len(k), len(keys))
            ayni = item["sources"][0] in old["sources"]  # aynı yayının tazelenmiş haberi: sayısı (ölü, puan, saat) değişmiş olabilir
            if (old["link"] == item["link"] or old["title"].casefold() == item["title"].casefold()
                    or (ortak >= 3 and (nums == n and ortak >= .67 * en_cok or ayni and ortak >= .8 * en_cok))):
                if item["sources"][0] not in old["sources"]:
                    old["sources"].extend(item["sources"])
                if not old["photo"] and item["photo"]:
                    old.update({x: item[x] for x in ("photo", "link", "summary", "title", "stamp")})
                    old["sources"].sort(key=lambda s: s != item["sources"][0])
                break
        else:
            if len(groups) < 5:
                groups.append((item, keys, nums))
    return [g[0] for g in groups[:5]]


def resim(url):
    url = adres(url, FOTO)
    if not url:
        return b""
    try:
        import av
        from jarvis.modules.kamera import jpeg

        data = indir(url)
        codec = ("mjpeg" if data.startswith(b"\xff\xd8") else "png" if data.startswith(b"\x89PNG")
                 else "webp" if data[8:12] == b"WEBP" else None)
        if not codec:
            return b""
        decoder = av.CodecContext.create(codec, "r")
        decoder.options = {"max_pixels": "10000000"}
        frame = decoder.decode(av.Packet(data))[0]
        scale = min(1, 1440/frame.width, 900/frame.height)
        return jpeg(frame.reformat(width=int(frame.width*scale)//2*2, height=int(frame.height*scale)//2*2))
    except Exception:
        return b""


def topla(konu):
    key = sade(konu)
    section = key if key in BOLUM else "spor" if key in TAKIM else ""

    def getir(ad):
        _, template, default = YAYIN[ad]
        if section and ad == "NTV":  # bölüm akışları bayat ya da taşınmış (31 Ara)
            return []
        try:
            path = section or default
            if section and ad == "TRT Haber":
                path += "_articles"
            data = indir(template.format(path))
            return oku(data, ad, "" if key in BOLUM else key, time.time(), KONU_YAS if key else GENEL_YAS)
        except (OSError, ValueError):
            return []

    with ThreadPoolExecutor(max_workers=3) as pool:
        cards = birlestir([i for result in pool.map(getir, YAYIN) for i in result])
        for c, image in zip(cards, pool.map(resim, [c["photo"] for c in cards])):
            c["image"] = image
    return cards


_lock = threading.RLock()
_cards = []
_index = 0
_id = 0
_until = 0.
_loading = False
_morning = None
_phone = {}


def dur():
    global _until, _id, _loading
    with _lock:
        _loading = False
        _until = 0
        _id += 1


def suruyor():
    return _loading or aktif()


def aktif():
    return time.monotonic() < _until


def sahne():
    with _lock:
        if not aktif():
            return None
        if _morning:
            return dict(id=_id, **_morning)
        c = _cards[_index]
        sources = c["sources"]
        number = re.search(r"%\s*\d+(?:[.,]\d+)?|\b\d+(?:[.,]\d+)?(?:\s+(?:bin|milyon|milyar|kişi|lira|dolar|puan|TL))?\b", c["title"])
        count = "Tek kaynak" if len(sources) == 1 else f"{len(sources)} kaynak"
        return dict(id=_id, index=_index, more=_index+1 < len(_cards), title=c["title"], summary=c["summary"],
                    label=f"{_index+1:02}   /   {len(_cards):02}    ·    " + datetime.fromtimestamp(c["stamp"]).strftime("%d.%m   %H.%M"),
                    source=count + "   ·   " + ", ".join(sources), number=number[0] if number else "", image=bool(c["image"]))


def kare(id):
    with _lock:
        return _cards[_index]["image"] if aktif() and id == _id and not _morning else None


def anlat(c):
    return f'{c["sources"][0]}. {c["title"]}'


def basla(konu, phone=False):
    global _cards, _index, _until, _morning, _loading
    with _lock:
        if not phone:
            dur()
            _loading = True
        start = _id
    try:
        cards = topla(konu)
    finally:
        with _lock:
            if not phone and start == _id:
                _loading = False
    if not cards:
        s = "Bu konuda son bir haftada haber bulamadım veya kaynaklara ulaşamadım." if konu else "Güncel haberlere ulaşamadım."
        return s, s
    display = "\n".join(f'- {c["title"]} ({", ".join(c["sources"])})\n{c["link"]}' for c in cards)
    if not phone:
        with _lock:
            if start != _id:
                return "Bülteni iptal ettim.", ""
            _cards, _index, _morning = cards, 0, None
            _until = time.monotonic() + 180
    if not konu:
        kv_set("haber_son", json.dumps([[c["stamp"], c["title"], c["sources"][0]] for c in cards[:3]]))
    return anlat(cards[0]), display


@real_effect(None)
def hava_guncelle():
    from jarvis.modules import commands
    commands.hava_ozet()


def sabah(taze=False):
    global _morning, _until
    from jarvis.modules import calendar, kisisel
    if kisisel.misafir():
        return
    if taze:
        with ThreadPoolExecutor(max_workers=2) as pool:
            news = pool.submit(basla, "", True)
            pool.submit(hava_guncelle)
            news.result()
    now = datetime.now()
    snap = calendar.snapshot()
    events = calendar.events_on(now.date(), snap) if snap and calendar.covers(now.date(), snap) else []
    event = next((calendar.line(e, now.date()).lstrip("- ") for e in events if e.all_day or e.end >= now),
                 "Bugün başka etkinlik yok" if snap and calendar.covers(now.date(), snap) else "Takvim alınmadı")
    if snap and calendar.stale_note(snap, now):
        event += " (eski takvim)"
    weather = json.loads(kv_get("haber_hava") or "null")
    hava = "Hava için “hava durumu” de."
    if weather and 0 <= time.time() - weather[0] < 3600:
        hava = weather[1]
    lines = [f'{title}  ·  {source}  {datetime.fromtimestamp(t):%d.%m %H.%M}'
             for t, title, source in json.loads(kv_get("haber_son") or "[]") if 0 <= time.time()-t < 86400]
    with _lock:
        dur()
        _morning = dict(title="Günaydın, Deniz", label=now.strftime("%d.%m    /    %H.%M"),
                        summary=hava + "\n" + event, source="SON BÜLTEN",
                        morning="\n".join(lines) or "Güncel başlıklar için “Aydınlat beni” de.")
        _until = time.monotonic() + 16


@real_effect((None, "Ekran alınmadı."))
def yakala():
    from jarvis.modules import ekran
    return ekran.goruntu()


@real_effect(False)
def bildir(mid):
    from jarvis.notify import outbox
    return outbox.push("Jarvis", "PC’den gelen kartı görüntüle.", data={"action": "pc_card", "message_id": str(mid)},
                       ttl_hours=.25)


def temizle():
    for mid, (_, end, _) in list(_phone.items()):
        if end <= time.monotonic():
            del _phone[mid]


def telefon(mid, device_id):
    with _lock:
        temizle()
        if mid in _phone and _phone[mid][0] == device_id:
            return _phone[mid][2]


def gonder(c=None):
    with session() as s:
        phones = [d.id for d in s.exec(select(Device)) if d.fcm_token]
    if len(phones) != 1:
        return "Tek bir bildirim alabilen eşleşmiş telefon bulamadım."
    if c is None:
        try:
            image, reason = yakala()
        except Exception:
            return "Ekranı güvenle alamadım."
        if not image:
            return reason
        payload = dict(title="Ekran görüntüsü", summary="", link="")
    else:
        image = c["image"]
        payload = dict(title=c["title"], summary=c["sources"][0] + " · " + (c["summary"] or c["title"]), link=c["link"])
    payload["image"] = base64.b64encode(image).decode("ascii")
    mid = secrets.randbits(62) + 1
    with _lock:
        temizle()
        if len(_phone) >= 5:
            return "Beş kart bekliyor. Biraz sonra tekrar dene."
        _phone[mid] = phones[0], time.monotonic()+900, payload
    timer = threading.Timer(901, expire)
    timer.daemon = True
    timer.start()
    return "Bildirimi gönderdim." if bildir(mid) else "Bildirim sırada. Kart 15 dakika geçerli."


def expire():
    with _lock:
        temizle()


def ilerle(action, expected):
    """Birden çok HUD aynı anda ilerlerse yalnız kartı değiştiren seslendirir."""
    with _lock:
        before = _id
        info = islem(action, expected)
        return info, sahne(), _id != before


def islem(action, expected=None):
    global _id, _index, _until
    with _lock:
        if not aktif() or (expected is not None and expected != _id):
            return "Bu kart artık açık değil."
        if action == "stop":
            dur()
            return "Bülteni durdurdum."
        if _morning:
            return "Önce haberleri aç."
        if action in ("next", "auto", "back"):
            i = _index + (-1 if action == "back" else 1)
            if not 0 <= i < len(_cards):
                return "Başka kart yok."
            _index = i
            _id += 1
            _until = time.monotonic()+180
            return anlat(_cards[i])
        c = _cards[_index]
    if action == "send":
        return gonder(c)
    if action == "open":
        from jarvis.modules import pc
        return "Kaynağı açtım." if pc.open_url(c["link"]) else "Kaynağı açamadım."
    return "Komut tanınmadı."
