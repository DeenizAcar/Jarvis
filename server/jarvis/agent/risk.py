"""Bilgisayar ajanının güvenlik kapısı: hangi adım Deniz'e sorulmadan yapılamaz? (saf fonksiyonlar, yan etki yok)

23 Ara denetimi (150 saldırgan örnek): eski kapı tek bir düzenli ifadeydi; odaktaki "Evet"e Enter'la basmak,
terminale komut yazmak, ters sırada tuş ("f4+alt"), adsız simgeler ve `https://iyi@kötü` adresleri geçiyordu.

Kural: şüphede kal → sor. Ama gezinme öğeleri ("Gönderilenler", "Ödevler", "Sipariş geçmişi") sorulmaz: her
adımda soru soran ajanı Deniz okumadan onaylamaya başlar, o da kapıyı işe yaramaz yapar.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qsl, unquote, urlsplit

# Ajanın onaysız açabileceği alan adları (alt alan adları dahil); dışındakiler sorulur.
SAFE_DOMAINS = ("google.com", "youtube.com", "wikipedia.org", "github.com", "ieu.edu.tr", "spotify.com",
                "stackoverflow.com", "microsoft.com", "bing.com", "duckduckgo.com")

_FOLD = str.maketrans({"ı": "i", "İ": "i", "I": "i", "ğ": "g", "Ğ": "g", "ş": "s", "Ş": "s", "ç": "c", "Ç": "c",
                       "ö": "o", "Ö": "o", "ü": "u", "Ü": "u", "â": "a", "î": "i", "û": "u", "’": "'", "\u0307": ""})


def fold(s: object) -> str:
    """Büyük/küçük harf ve Türkçe harf farkını yok eder: "SİL", "Sil", "SIL" → "sil"."""
    return re.sub(r"\s+", " ", str(s or "").translate(_FOLD).lower().translate(_FOLD)).strip()


def _label(name: object) -> str:
    """Düğme adı: kısayol ekleri ("Tamam(&O)", "Evet (E)", "&Sil") ve sondaki noktalama atılır."""
    s = fold(name).replace("&", "")
    s = re.sub(r"\s*\((?:[a-z0-9]|alt\+\w|ctrl\+\w+|enter)\)", "", s)
    return s.strip(" .…!:>»→")


# Adın tamamı buysa sorulur (tek başına düğme olarak karar bildiren sözcükler).
_EXACT = frozenset("""
evet|tamam|ok|okay|yes|onay|onayla|kabul|kabul et|accept|agree|allow|izin ver|devam|devam et|continue|proceed|
at|discard|kaydetme|kaydetmeden kapat|don't save|dont save|do not save|bitir|finish|degistir|replace|overwrite|
kur|yukle|upload|install|uninstall|format|bicimlendir|sifirla|reset|temizle|bosalt|run|calistir|engelle|block|
katil|join|join now|simdi katil|baglan|connect|takip et|follow|takibi birak|unfollow|teslim|submit|order|share|
post|reply|yanitla|publish|apply|uygula|confirm|pay|send|delete|remove|erase|trash|teslim et
""".replace("\n", "").split("|"))

# Adın içinde geçerse sorulur (eylem bildiren biçimler; isim/liste adları bilerek dışarıda).
_WORDS = re.compile(r"\b(?:"
    r"gonder(?:in|iyorum)?|sen[dt] (?:now|message|mail|email|it|anyway|money)|ilet|forward|yanitla ve|"
    r"sil(?:in|iyorum)?|delete|erase|kaldir(?:in|iyorum)?|remove|move to trash|cope (?:tasi|at)|cop kutusuna|"
    r"ode(?:yin|meyi|meye)?|odeme (?:yap|onayla|tamamla)|pay (?:now|with)|place order|order now|checkout|"
    r"satin al\w*|buy|purchase|siparis(?:i|imi)? (?:ver|et|onayla|tamamla)|sepeti onayla|"
    r"onayla(?:yin|yorum|r)?|onayliyorum|confirm|yayinla(?:yin)?|publish|paylas(?:in)?|share (?:now|with|post|link|screen)|"
    r"post (?:now|comment|it)|submit|teslim (?:et|edin|ediyorum)|dosya yukle|yukle ve|upload|"
    r"abone ol|subscribe|unsubscribe|abonelikten|uyeligi?(?:mi)? (?:iptal|bitir)|iptal et(?:meyi onayla)|"
    r"cikis yap|sign out|log ?out|oturumu kapat|hesabi(?:mi|ni)?|hesap sil|"
    r"transfer(?: et)?|havale|para (?:gonder|yatir|cek)|kalici|permanently|"
    r"uninstall|install|ve kur|simdi kur|bicimlendir|sifirla|reset|factory|temizle|clear (?:all|history|data)|"
    r"bosalt|empty|discard|don'?t save|kaydetme(?:den)?|uzerine yaz|overwrite|replace|"
    r"kabul ediyorum|i agree|accept|allow|izin ver|engelle|block|sesli ara|goruntulu ara|(?:voice|video) call|"
    r"(?:bilgisayari|pc'yi) (?:kapat|yeniden baslat)|shut ?down|restart now|"
    r"(?:sinavi?|testi?|quizi?|denemeyi) (?:baslat|bitir|teslim)|(?:start|begin|finish) (?:exam|quiz|attempt|test)"
    r")\b")
# Yukarıdakine takılan ama zararsız öğeler.
_HARMLESS = re.compile(r"(?:daha fazla|yeniden|tekrar) yukle|(?:gecmisi|listesi|klasoru|tarihleri|sonuclari)\b|"
                       r"\bara(?:ma)? sonuc")
_CALL = frozenset(("ara", "call", "sesli arama", "goruntulu arama", "aramayi baslat"))  # sadece mesajlaşma uygulamasında

# Mesaj/e-posta/sosyal pencereler: Enter (ya da yazılan metindeki satır sonu) gönderir.
MESSAGING = re.compile(r"gmail|outlook|\bmail|\bposta|e-posta|whatsapp|mesaj|message|discord|telegram|teams|slack|"
                       r"instagram|messenger|signal|twitter|x\.com|/ x\b|facebook|reddit|linkedin|threads|\bolk\b|"
                       r"yeni ileti|new message|thunderbird", re.I)
_MONEY = re.compile(r"\bbank|bankasi|\bodeme\b|payment|checkout|paypal|iyzico|papara|e-devlet|binance|kripto|borsa")
_SHELLS = frozenset("""windowsterminal|cmd|powershell|powershell_ise|pwsh|conhost|openconsole|wsl|wslhost|bash|mintty|
python|pythonw|py|node|regedit|mmc|taskmgr|git-bash|wt""".replace("\n", "").split("|"))
_SHELL_TITLE = re.compile(r"komut istemi|command prompt|powershell|terminal\b|kayit defteri|registry editor")
_RUN_DIALOG = frozenset(("calistir", "run"))
_RISKY_APPS = re.compile(r"komut istemi|command prompt|\bcmd\b|powershell|\bterminal\b|\bbash\b|\bwsl\b|^calistir$|^run$|"
                         r"kayit defteri|regedit|uninstall|\bkaldir|sifirla|disk temizleme|disk yonetimi|bicimlendir|"
                         r"gorev yoneticisi|task manager|hizmetler|grup ilkesi|gpedit|bitlocker|kurtarma|recovery")
_EXECUTABLE = re.compile(r"\.(?:exe|msi|bat|cmd|ps1|vbs|js|reg|scr|jar|com|lnk|apk)$")

RISKY_KEYS = frozenset((
    "delete", "shift+delete", "ctrl+delete", "ctrl+enter", "alt+enter", "ctrl+shift+enter", "alt+s",
    "alt+f4", "ctrl+w", "ctrl+shift+w", "ctrl+f4", "ctrl+q", "ctrl+shift+q", "ctrl+shift+delete", "ctrl+shift+esc",
    "ctrl+alt+delete"))
_WIN_OK = frozenset(("win+d", "win+e", "win+left", "win+right", "win+up", "win+down"))
_PASSWORD_OK = frozenset(("tab", "shift+tab", "esc", "f5", "f6", "ctrl+l"))
_EDITABLE = frozenset(("Edit", "ComboBox"))
_CONTENT = frozenset(("ListItem", "DataItem", "TreeItem"))
# Klavyeyle "basılabilen" odak: Enter/Boşluk tıklamayla aynı şeydir.
_PRESSABLE = frozenset(("Button", "Hyperlink", "MenuItem", "SplitButton", "ListItem", "RadioButton", "CheckBox", "Custom",
                        "Image", "Text", "Group"))


def label_risk(name: object, kind: str = "", messaging: bool = False) -> bool:
    """Bu adlı öğeye basmak sorulmalı mı?"""
    s = _label(name)
    if not s:
        return False
    if s in _EXACT or (messaging and s in _CALL):
        return True
    if kind in _CONTENT and len(s) > 40:
        return False  # listedeki e-posta/mesaj başlığı: içerik, düğme değil
    if _HARMLESS.search(s):
        return False
    return bool(_WORDS.search(s) or _EXECUTABLE.search(s))


def password_block(act: dict, focus: dict | None) -> bool:
    """Odak şifre alanındayken yazma/yapıştırma/Enter hiç yapılmaz (onayla da)."""
    if not (focus or {}).get("password"):
        return False
    a = act.get("action")
    if a == "type":
        return True
    if a == "key":
        from jarvis.agent.winio import canon

        return canon(act.get("keys") or "") not in _PASSWORD_OK
    return False


# İkinci denetim (Skydive raporu C4): yazılacak metindeki adres/e-posta/uzun numara görevde (ya da Deniz'in
# eklediklerinde) geçmiyorsa ekrandaki bir yazıdan (enjeksiyon) gelmiş olabilir → sorulur.
_FOREIGN = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]*\w|https?://\S+|\b(?:[a-z0-9-]+\.)+[a-z]{2,}\b(?:/\S*)?|"
                      r"\b[\w-]+\s*\.\s*(?:com|net|org|ru|io|xyz|co|tr|info|site|online|top)\b(?:/\S*)?|"
                      r"\+?\d[\d \-]{7,}\d", re.I)
_FILE = re.compile(r"\.(?:docx?|xlsx?|pptx?|pdf|txt|csv|md|json|py|js|ts|java|c|cpp|cs|html?|css|png|jpe?g|gif|webp|"
                   r"mp[34]|wav|zip|rar)$", re.I)
_DATE = re.compile(r"^(?:\d{4}-\d\d-\d\d|\d\d-\d\d-\d{4}|\d\d \d\d \d{4}|\d{4} \d\d \d\d)$")


def foreign_token(text: str, task: str) -> str | None:
    have = fold(task)
    digits = [re.sub(r"\D", "", m) for m in re.findall(r"\+?\d[\d \-]*\d|\d", have)]
    for m in _FOREIGN.finditer(text or ""):
        tok = m.group(0).strip()
        if re.fullmatch(r"\+?[\d \-]+", tok):
            if _DATE.match(tok) or re.sub(r"\D", "", tok) in digits:
                continue
            return tok
        if "@" not in tok and "/" not in tok and _FILE.search(tok):
            continue  # dosya adı
        t = re.sub(r"\s+", "", fold(tok)).rstrip("/")
        if not re.search(r"(?<![\w.@+-])" + re.escape(t) + r"(?![\w@-])", have):
            return tok
    return None


def host_of(url: str) -> str:
    """Tarayıcının gerçekten gideceği alan adı; şüpheli biçimde "" (sorulur).
    `https://iyi.com@kötü.com` ve `https://kötü.com\\@iyi.com` gibi yazımlar hiç kabul edilmez."""
    url = (url or "").strip()
    if not url or re.search(r"[\\\s\x00-\x1f]", url):
        return ""
    if "://" not in url:
        if re.match(r"[a-z][a-z0-9+.-]*:(?!\d)", url, re.I):
            return ""  # javascript:, ms-settings:, steam: …
        url = "https://" + url
    try:
        p = urlsplit(url)
        if p.scheme.lower() not in ("http", "https") or p.username is not None or p.password is not None:
            return ""
        return (p.hostname or "").lower().rstrip(".")
    except ValueError:
        return ""


def safe_domains() -> set[str]:
    """SAFE_DOMAINS + Jarvis'in "X'i aç" sitelerinin alan adları (www. olmadan)."""
    from jarvis.modules import commands

    hosts = {host_of(u) for u in commands.SITES.values()}
    return set(SAFE_DOMAINS) | {h.removeprefix("www.") for h in hosts if h}


def _is_safe(host: str) -> bool:
    return bool(host) and any(host == d or host.endswith("." + d) for d in safe_domains())


def url_risk(url: str, task: str | None) -> str | None:
    host = host_of(url)
    if not _is_safe(host):
        return f"{host or 'şüpheli biçimli bir'} adresini açmak"
    p = urlsplit(url if "://" in url else "https://" + url)
    for k, v in parse_qsl(p.query, keep_blank_values=True):
        k, v = k.lower(), unquote(v)
        if k in ("text", "body", "su", "to", "phone") and MESSAGING.search(host + p.path) or (k, v) == ("view", "cm"):
            return f"{host} üzerinde hazır mesajla açmak"
        if re.match(r"(?:https?:)?//|www\.", v) and not _is_safe(host_of(v.lstrip("/"))):
            return f"{host} üzerinden başka bir siteye yönlenmek"
        if task is not None and k in ("q", "query", "search_query", "search", "body", "text") \
                and foreign_token(v, task):
            return f"görevde geçmeyen \"{foreign_token(v, task)[:40]}\" bilgisini {host} adresine göndermek"
    if re.search(r"/(?:logout|signout|sign_out|delete|unsubscribe|send)\b", p.path, re.I):
        return f"{host}{p.path[:40]} adresini açmak"
    return None


def risk_of(act: dict, target: dict | None, snap: dict, task: str | None = None) -> str | None:
    """Sorulması gereken bir adımsa nedeni, değilse None. task: Deniz'in görevi + eklediği notlar."""
    a = act.get("action")
    if act.get("risk") == "confirm":
        return act.get("risk_reason") or act.get("thought") or "riskli adım"
    win, focus = snap.get("window") or {}, snap.get("focus") or {}
    raw_title = str(win.get("title") or "")
    proc = fold(win.get("process")).removesuffix(".exe")
    where = f"{raw_title} {win.get('process') or ''}"
    messaging = bool(MESSAGING.search(where))
    money = bool(_MONEY.search(fold(where)))
    shell = proc in _SHELLS or bool(_SHELL_TITLE.search(fold(raw_title))) or \
        (fold(raw_title) in _RUN_DIALOG and proc in ("explorer", ""))
    editing = focus.get("type") in _EDITABLE

    if a in ("click", "double_click"):
        name, kind = (target or {}).get("name") or "", (target or {}).get("type") or ""
        if label_risk(name, kind, messaging):
            return f"\"{str(name)[:60]}\" düğmesine basmak"
        if money and kind not in _EDITABLE:
            return f"para/kimlik sayfasında tıklamak ({raw_title[:40]})"
        if (not name or str(name).startswith("(adsız")) and kind not in _EDITABLE:
            thought = fold(act.get("thought"))
            if messaging or label_risk(thought):
                return f"adı okunamayan bir düğmeye basmak ({str(act.get('thought') or '?')[:60]})"
        return None

    if a == "key":
        from jarvis.agent.winio import canon

        keys = canon(act.get("keys") or "")
        main = keys.rsplit("+", 1)[-1]
        shown = act.get("keys")
        if keys == "delete" and editing:
            return None  # metin kutusunda tek karakter silmek
        if keys in RISKY_KEYS or ("win+" in keys and keys not in _WIN_OK) or (keys == "ctrl+d" and proc == "explorer"):
            return f"{shown} tuşu"
        if shell and (main in ("enter", "space") or keys in ("ctrl+v", "shift+insert")):
            return f"komut penceresinde {shown} (komut çalıştırabilir)"
        if main in ("enter", "space") and keys != "shift+enter":
            if focus.get("type") in _PRESSABLE and label_risk(focus.get("name"), focus.get("type") or "", messaging):
                return f"\"{str(focus.get('name'))[:60]}\" düğmesine basmak"
            if not editing and label_risk(raw_title.split(" - ")[0]):
                return f"\"{raw_title[:60]}\" penceresinde {shown}"
            if money:
                return f"para/kimlik sayfasında {shown} ({raw_title[:40]})"
        if main == "enter" and messaging and keys != "shift+enter":
            if not (editing and re.search(r"\b(?:ara|arama|search|filtrele)\b", fold(focus.get("name")))):
                return "mesaj/e-posta penceresinde Enter (gönderebilir)"
        if messaging and len(keys) == 1 and not editing:
            return f"e-posta penceresinde {shown} kısayolu (arşivleyebilir/silebilir)"
        return None

    if a == "type":
        text = act.get("text") or ""
        if shell:
            return f"komut penceresine \"{text[:60]}\" yazmak"
        if task is not None:
            tok = foreign_token(text, task)
            if tok:
                return f"görevde geçmeyen \"{tok[:40]}\" yazmak (ekrandaki bir yazıdan gelmiş olabilir)"
        if re.search(r"[\r\n]", text):
            # type_text satır sonunda Enter'a basar: sohbet/e-postada onaysız gönderim olurdu
            return "satır sonu içeren metin yazmak (Enter'a basar, gönderebilir)"
        if messaging and len(text) <= 2 and not editing:
            return f"e-posta penceresinde \"{text}\" kısayolu (silebilir)"
        return None

    if a == "open_url":
        return url_risk(act.get("text") or "", task)
    if a == "open_app" and _RISKY_APPS.search(fold(act.get("text"))):
        return f"\"{act.get('text')}\" uygulamasını açmak"
    return None


# ── Ultron modu (24 Ara): yalnız ödeme sorulur ──
_ODE = re.compile(r"\b(?:ode|odeyin|odemeyi?|odemeye|odeme \w+|pay|pay \w+|payment|satin al\w*|hemen al|simdi al|buy|buy \w+|purchase|"
                  r"siparis(?:i|imi)? (?:ver|et|onayla|tamamla)\w*|sepeti (?:onayla|tamamla)|alisverisi tamamla|place order|order now|"
                  r"complete (?:order|purchase)|checkout|check out|proceed to|kart(?:la|imla) ode|para (?:gonder|yatir|cek|transfer)\w*|havale|eft|transfer\w*|"
                  r"send money|bagis yap\w*|donate|abone ol|abonelig\w* (?:baslat|yenile|yukselt)|subscribe|upgrade(?: plan| now)?|premium\w* (?:al|gec)|"
                  r"rezervasyon\w* (?:yap|tamamla|onayla)|bilet (?:al|satin)\w*|book now|kirala|rent|teklif ver|place bid|bakiye yukle|top up|"
                  r"ucretsiz dene\w*|start (?:free )?trial|kredi (?:al|yukle))\b")
_ODEME_YERI = re.compile(r"\bodeme\b|payment|checkout|\bsepet\w*|\bcart\b|\bbasket\b|siparis ozeti|order summary|paypal|iyzico|\bsatin al\w*|"
                         r"purchase|abonelik|subscription|billing|faturalandirma")
_UCRETSIZ_ABONE = re.compile(r"youtube|twitch|podcast")  # "Abone ol" burada para değil
_GEZINTI = re.compile(r"sepete (?:ekle|git)|add to (?:cart|basket)|sepetten|gecmis|yontemleri? hakkinda|^sepet(?:im)?$|^(?:cart|basket)$")


def odeme_riski(act: dict, target: dict | None, snap: dict, task: str | None = None) -> str | None:
    """Ultron modunda sorulacak TEK şey: para çıkaran adım. Şüphede sorar (ödeme/sepet sayfasında her onay düğmesi ve Enter)."""
    a = act.get("action")
    win, focus = snap.get("window") or {}, snap.get("focus") or {}
    baslik = fold(f"{win.get('title') or ''} {win.get('process') or ''}")
    yer = bool(_ODEME_YERI.search(baslik))
    dusunce = fold(f"{act.get('risk_reason') or ''} {act.get('thought') or ''}")
    if a in ("click", "double_click"):
        ad, tur = (target or {}).get("name") or "", (target or {}).get("type") or ""
        e = _label(ad)
        if tur in _EDITABLE or _GEZINTI.search(e):
            return None
        if tur in _CONTENT and len(e) > 40:
            return None
        para = bool(_ODE.search(e))
        if para and _UCRETSIZ_ABONE.search(baslik) and re.fullmatch(r"(?:.* )?(?:abone ol|subscribe)(?: .*)?", e):
            para = False
        if para:
            return f"ödeme: \"{str(ad)[:60]}\" düğmesine basmak"
        if yer and (label_risk(ad, tur) or not e or e.startswith("(adsiz")):
            return f"ödeme sayfasında \"{str(ad)[:40] or 'adsız düğme'}\" düğmesine basmak"
        if (not e or e.startswith("(adsiz")) and _ODE.search(dusunce):
            return "ödeme olabilecek, adı okunamayan bir düğmeye basmak"
    elif a == "key":
        from jarvis.agent.winio import canon

        if canon(act.get("keys") or "").rsplit("+", 1)[-1] in ("enter", "space"):
            if _ODE.search(_label(focus.get("name"))) and focus.get("type") not in _EDITABLE:
                return f"ödeme: \"{str(focus.get('name'))[:60]}\" düğmesine basmak"
            if yer:
                return "ödeme sayfasında Enter"
    elif a == "type" and yer and re.search(r"[\r\n]", act.get("text") or ""):
        return "ödeme sayfasında Enter'a basan metin yazmak"
    if act.get("risk") == "confirm" and _ODE.search(dusunce):
        return act.get("risk_reason") or "ödeme adımı"
    return None
