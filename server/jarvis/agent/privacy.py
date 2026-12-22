"""Hassas pencereler: ekran görüntüsü ve pencere içeriği Gemini'ye (Google) GİTMEZ (23 Ara, Deniz'in kararı).

- Öndeki pencere hassassa (banka/ödeme, şifre yöneticisi, şifre alanı olan sayfa, e-Devlet) ajan hiçbir şey göndermeden durur.
- Arkada/yanda görünen hassas pencere görüntüde siyaha boyanır (görüntü bütün monitörü alıyor).
- Tarayıcıda karar adresle verilir; adres okunamazsa sekme başlığıyla. Şüphede kal → gönderme.

Deniz kendi kelimelerini ekleyebilir: config.toml `[agent] private_words = ["muhasebe"]` (başlık, adres ya da program adı).
Hassas pencerenin başlığı günlüğe yazılmaz, sadece türü.
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit

import numpy as np

from jarvis.agent.risk import fold

BROWSERS = {"chrome", "msedge", "firefox", "opera", "brave", "vivaldi", "arc", "chromium", "iexplore"}
BANK, VAULT, LOGIN, GOV, OWN = "banka ya da ödeme sayfası", "şifre yöneticisi", "şifre girilen bir sayfa", "e-Devlet", \
    "gizli saydığın bir pencere"

_VAULT_PROC = re.compile(r"^(?:1password|bitwarden|keepass\w*|lastpass|dashlane|nordpass|proton ?pass|enpass|roboform|"
                         r"keeper\w*|credentialuibroker|logonui|consent)$")
_BANKS = (r"ziraat ?(?:bank\w*|katilim|mobil)|garanti ?(?:bbva|bank\w*)|bbva|is ?bankasi|isbank|iscep|akbank|yapi ?kredi|"
          r"vakif ?(?:bank\w*|katilim)|halk ?bank\w*|qnb|finansbank|deniz ?bank|enpara|teb|cepteteb|ing (?:bank|mobil|turkiye)|"
          r"hsbc|seker ?bank|kuveyt ?turk|albaraka|turkiye finans|emlak katilim|odea ?bank|fiba ?banka|alternatif ?bank|"
          r"anadolu ?bank|burgan|icbc|papara|ininal|tosla|paycell|iyzico|getmidas|binance|btc ?turk|paribu|coinbase|paypal|revolut")
_BANK_TITLE = re.compile(rf"\b(?:{_BANKS}|\w*bankasi|\w+ bank)\b")
# Bunlar adres bilinse de geçerli: banka adı taşımayan 3D Secure / ödeme sayfaları
_PAY_TITLE = re.compile(r"internet (?:bankaciligi|subesi|banking)|mobil (?:bankacilik|sube)|online banking|\b3-?d ?secure\b|"
                        r"\bkart bilgi|\bodeme sayfasi|\bsanal pos\b")
_VAULT_TITLE = re.compile(r"sifre yoneticisi|password manager|sifrelerim|kayitli sifreler|saved passwords|windows guvenligi|"
                          r"windows security|\b(?:1password|bitwarden|keepass\w*|lastpass|dashlane|nordpass|proton pass)\b")
_LOGIN_TITLE = re.compile(r"\b(?:oturum ac|giris yap|sign ?in|log ?in|sifre\w*|parola\w*|password\w*)\b")
_BANK_HOST = re.compile(r"(?:^|\.)(?:[\w-]*bank[\w-]*|ziraat[\w-]*|garanti[\w-]*|iscep|axess|yapikredi|worldcard|qnb[\w-]*|enpara|"
                        r"teb|cepteteb|ing|hsbc|kuveytturk|albaraka[\w-]*|turkiyefinans|vakifkatilim|emlakkatilim|odea|"
                        r"burgan|icbc|bkm[\w-]*|goguvenliodeme|papara|ininal|tosla|paycell|param|iyzico|iyzipay|paytr|"
                        r"getmidas|midas|binance|btcturk|paribu|coinbase|paypal|wise|revolut|stripe)\.")
_VAULT_HOST = re.compile(r"(?:^|\.)(?:passwords\.google\.com|bitwarden\.\w+|1password\.\w+|lastpass\.com|dashlane\.com|"
                         r"nordpass\.com|pass\.proton\.me|keepersecurity\.\w+)$")
_CARD_FIELD = re.compile(r"kart (?:numara|no\b|uzerindeki)|card ?number|\bcv[vc]2?\b|guvenlik kodu \(cv|son kullanma tarihi|"
                         r"\bexpir(?:y|ation)\b|\biban\b")


def _proc(name: object) -> str:
    return fold(name).removesuffix(".exe")


def _own(words: list | None, *where: str) -> bool:
    return any(fold(w) and fold(w) in s for w in words or [] for s in where)


def title_kind(title: object, process: object = "", words: list | None = None) -> str | None:
    """Adresi bilinmeyen pencere (arkadaki pencereler, programlar): başlık + program adıyla. Bol keseden sayar."""
    t, p = fold(title), _proc(process)
    if _own(words, t, p):
        return OWN
    if _VAULT_PROC.match(p) or _VAULT_TITLE.search(t):
        return VAULT
    if _BANK_TITLE.search(t) or _PAY_TITLE.search(t):
        return BANK
    if "turkiye.gov.tr" in t or re.search(r"\be-?devlet\b", t):
        return GOV
    return LOGIN if _LOGIN_TITLE.search(t) else None


def url_kind(url: str) -> str | None:
    raw = (url or "").strip()
    if re.match(r"(?!https?:)[a-z-]+:", raw, re.I) and not re.match(r"[\w.-]+:\d", raw):  # chrome://, edge://, about:
        return VAULT if re.search(r"password|wallet|logins", raw, re.I) else None
    try:
        host = (urlsplit(raw if "://" in raw else "https://" + raw).hostname or "").lower().rstrip(".")
    except ValueError:
        return LOGIN  # adres bozuksa güvenme
    if _VAULT_HOST.search(host):
        return VAULT
    if _BANK_HOST.search(host):
        return BANK
    return GOV if host == "turkiye.gov.tr" or host.endswith(".turkiye.gov.tr") else None


def front_kind(snap: dict, words: list | None = None) -> str | None:
    """Öndeki pencere (UIA özeti). Adres okunduysa başlıktaki banka adı sayılmaz: "Akbank - Google'da Ara" banka değil."""
    win, focus = snap.get("window") or {}, snap.get("focus") or {}
    els = snap.get("elements") or []
    url = str(win.get("url") or "")
    if win.get("password") or focus.get("password") or any(e.get("password") for e in els):
        return LOGIN
    if any(e.get("type") == "Edit" and _CARD_FIELD.search(fold(e.get("name"))) for e in els):
        return BANK
    if _proc(win.get("process")) in BROWSERS and url:
        t = fold(win.get("title"))
        if _own(words, t, fold(url)):
            return OWN
        return url_kind(url) or (BANK if _PAY_TITLE.search(t) else None)
    return title_kind(win.get("title"), win.get("process"), words)


def mask(img: np.ndarray, mon: tuple[int, int, int, int], wins: list[dict], fg: int, words: list | None = None) -> int:
    """Öndeki pencere dışındaki hassas pencereleri görüntüde siyaha boyar. wins: üstten alta. Dönen: boyanan pencere sayısı.
    Sadece öndeki pencerenin GERÇEKTEN örttüğü yer açık kalır; aradaki pencereler saydam olabilir, onlara güvenilmez."""
    mx, my, mw, mh = mon
    h, w = img.shape[:2]

    def box(r, grow: int) -> tuple[slice, slice]:
        x0, x1 = (r[0] - mx) / mw * w - grow, (r[2] - mx) / mw * w + grow
        y0, y1 = (r[1] - my) / mh * h - grow, (r[3] - my) / mh * h + grow
        return slice(max(0, int(y0)), max(0, min(h, int(np.ceil(y1))))), slice(max(0, int(x0)), max(0, min(w, int(np.ceil(x1)))))

    hide = np.zeros((h, w), bool)
    n = 0
    front = next((i for i, x in enumerate(wins) if x["hwnd"] == fg), len(wins))
    for below in (True, False):  # önce öndekinin altındakiler, sonra üstünde duranlar (her zaman üstte pencereler)
        for i, x in enumerate(wins):
            if x["hwnd"] == fg or (i > front) != below or not title_kind(x["title"], x["process"], words):
                continue
            hide[box(x["rect"], 1)] = True
            n += 1
        if below and front < len(wins) and not wins[front].get("layered"):
            hide[box(wins[front]["rect"], -1)] = False
    img[hide] = 0
    return n


def look(ui, mon, max_width: int, words: list | None = None) -> tuple[np.ndarray | None, dict, str | None]:
    """Ekranı ve öndeki pencereyi okur. Dönen: (görüntü, özet, tür). tür doluysa görüntü None'dır: hiçbir şey gönderme.
    tür "?" = öndeki tarayıcının sayfası okunamadı: şifre alanı var mı bilinmiyor (Chrome sayfa ağacını ilk sorudan
    sonra kurar)."""
    from jarvis.agent import winio

    for _ in range(3):  # görüntü alınırken sekme/pencere değiştiyse baştan
        fg, wins = winio.foreground(), winio.windows()
        img = winio.capture(mon, max_width)
        snap = ui.snapshot()
        fg2, wins2 = winio.foreground(), winio.windows()
        if fg == fg2:
            break
    win = snap.get("window") or {}
    kind = front_kind(snap, words) if win else None
    procs = {x["hwnd"]: x["process"] for x in wins + wins2}
    for hwnd, title in {fg, fg2}:
        if kind:
            break
        known = fold(title) == fold(win.get("title"))
        if not known:  # özet başka pencereye ait ya da boş: bu pencerenin adresini bilmiyoruz
            kind = title_kind(title, procs.get(hwnd, ""), words)
            if not kind and not win and _proc(procs.get(hwnd, "")) in BROWSERS:
                kind = "?"
    if not kind and _proc(win.get("process")) in BROWSERS and win.get("page") is False:
        kind = "?"
    if kind:
        return None, snap, kind
    mask(img, mon, wins, fg[0], words)
    mask(img, mon, wins2, fg2[0], words)
    return img, snap, None
