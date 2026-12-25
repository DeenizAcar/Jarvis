"""Ekranda görünen yazıya adıyla tıklama (25 Ara): "zamanı geldi videosunu aç", "açıklamayı aç", "abone ol'a tıkla".

Model yok, görüntü yok: öndeki pencerenin UIA öğeleri okunur, söz öğe adlarıyla karşılaştırılır (ajan aynı işi 5-6 sn'de yapıyordu).
Emin değilse (bulunamadı, birden çok aday, riskli düğme, hassas sayfa) None döner ve HİÇBİR ŞEYE basmaz: iş Claude'a/ajana kalır, onayı orada sorulur.
"""

from __future__ import annotations

import re
import time
from difflib import SequenceMatcher

from jarvis.testguard import real_effect

_SURE = re.compile(r"(?:,? *\d+ (?:saat|dakika|saniye),?)+$")
_DOLGU = {"şu", "bu", "o", "bir", "tane", "ekrandaki", "ekranda", "sayfadaki", "buradaki", "aşağıdaki", "yukarıdaki", "video", "videosu", "videosuna", "videosunu", "videoya",
          "videoyu", "başlıklı", "adlı", "isimli", "yazan", "diye", "düğmesi", "düğmesine", "butonu", "butonuna", "tuşuna", "linkine", "bağlantısına", "yazısına", "yazıya", "olan"}
_EK = re.compile(r"^(?:[yn]?[aeıiuü]|n?[dt][ae]n?|s[ıiuü](?:n[aeıiuü])?)$")
_TUR = {"Button", "Hyperlink", "MenuItem", "ListItem", "CheckBox", "RadioButton", "TreeItem", "SplitButton", "DataItem", "ComboBox", "Edit"}


def _kelime(s: str) -> list[str]:
    from jarvis.router.intents import tr_lower

    return re.findall(r"\w+", re.sub(r"['’]\w+", "", tr_lower(s or "")))


def _es(a: str, b: str) -> bool:
    """a: söylenen, b: ekrandaki. Ek ("geldiye" = "geldi") ve bir iki harflik yanlış duyuş hoş görülür."""
    if a == b or len(b) >= 2 and a.startswith(b) and _EK.match(a[len(b):]):
        return True
    if min(len(a), len(b)) >= 4 and (a.startswith(b) or b.startswith(a)) and abs(len(a) - len(b)) <= 4:
        return True
    return min(len(a), len(b)) >= 5 and SequenceMatcher(None, a, b, False).ratio() >= 0.8


def bul(ogeler: list[dict], soz: str, pencere: list[int], video: bool = False, ust: int = 0) -> dict | None:
    """Sözün anlattığı TEK öğe; bulunamadıysa ya da iki ayrı şey uyuyorsa None."""
    q = [w for w in _kelime(soz) if w not in _DOLGU]
    if sum(map(len, q)) < 3:
        return None
    aday = []
    for e in ogeler:
        r, tur = e.get("rect") or [0, 0, 0, 0], e.get("type")
        x, y = (r[0] + r[2]) // 2, (r[1] + r[3]) // 2
        if tur not in _TUR or video and tur != "Hyperlink" or e.get("password") or not (pencere[0] < x < pencere[2] and pencere[1] + ust < y < pencere[3]):
            continue
        if y < pencere[1] + 50 and x > pencere[2] - 200:  # pencerenin kendi kapat/küçült düğmeleri
            continue
        k = _kelime(_SURE.sub("", str(e.get("name") or "").strip()))
        n = sum(any(_es(a, b) for b in k) for a in q)
        if n < (len(q) if len(q) <= 3 else 0.75 * len(q)):
            continue
        aday.append((-n, max(0, len(k) - n), y, e, k))
    if not aday:
        return None
    aday.sort(key=lambda a: a[:3])
    n, fazla, y, e, k = aday[0]
    for n2, fazla2, y2, e2, k2 in aday[1:]:
        if n2 != n or fazla == 0 and fazla2:  # sözün tıpatıp aynısı olan öğe, içinde geçen uzun yazıdan önce gelir
            continue
        ayni = k2[:len(k)] == k or k[:len(k2)] == k2
        if not ayni or abs(y2 - y) > 420 or e["type"] != "Hyperlink" and abs(y2 - y) > 60:  # küçük resim ile başlık aynı videodur, iki ayrı düğme değildir
            return None
    return e


@real_effect(True)
def _gorunur(h: int, x: int, y: int) -> bool:
    """O noktada gerçekten bu pencere mi var (üstünü başka pencere örtmüyor)?"""
    import ctypes
    from ctypes import wintypes as w

    u = ctypes.windll.user32
    u.WindowFromPoint.argtypes, u.WindowFromPoint.restype = [w.POINT], w.HWND
    u.GetAncestor.argtypes, u.GetAncestor.restype = [w.HWND, w.UINT], w.HWND
    return u.GetAncestor(u.WindowFromPoint(w.POINT(x, y)), 2) == h


def tikla(soz: str, video: bool = False, aciklama: bool = False) -> str | None:
    from jarvis.agent import privacy, risk
    from jarvis.modules import geri, kisayol as k

    h, baslik, exe = k._on()
    if h and k._benim(baslik):
        h, baslik, exe = k._arkadaki(False) or (h, baslik, exe)
    if not h or k._benim(baslik):
        return None
    yt = k._youtube() is not None
    if aciklama and not (yt and re.search(r".+ - YouTube\b", baslik)):
        return None
    if k.kaydir_dur():
        time.sleep(0.15)  # sayfa dursun, okunan yer kaymasın
    d = k._ogeler()
    win, ogeler = d.get("window") or {}, d.get("elements") or []
    if not win.get("rect") or risk.fold(win.get("title")) != risk.fold(baslik) or win.get("page") is False or privacy.front_kind(d):
        return None
    if aciklama:
        e = next((e for e in ogeler if e.get("type") == "Button" and " ".join(_kelime(e.get("name", ""))) in ("daha fazla", "show more", "more")), None)
    else:
        e = bul(ogeler, soz, win["rect"], video, 230 if yt and video else 0)  # kaymış sayfada başlık YouTube çubuğunun altında kalır
    if not e or risk.risk_of({"action": "click"}, e, d, soz):
        return None
    r = e["rect"]
    x, y = (r[0] + r[2]) // 2, (r[1] + r[3]) // 2
    if k._on()[0] != h or not _gorunur(h, x, y):
        return None
    k._tikla(x, y)
    for _ in range(25 if video else 5):
        time.sleep(0.1)
        if k._on()[1] != baslik:
            if exe in k.TARAYICI:
                geri.kaydet("sayfa", "önceki sayfa")
            return "Açtım."
    return "Açtım." if aciklama else "Tıkladım ama sayfa değişmedi." if video else "Tıkladım."
