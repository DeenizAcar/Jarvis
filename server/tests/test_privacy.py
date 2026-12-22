"""Hassas pencere testi (23 Ara, Deniz: banka ve şifre pencerelerinde ekran görüntüsü Gemini'ye gitmesin). Ekran ve ağ SAHTE.

    uv run python tests/test_privacy.py
"""
import os
import sys
import tempfile

os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

import numpy as np  # noqa: E402

from jarvis.agent import core, gemini, privacy, uia, winio  # noqa: E402
from jarvis.agent.privacy import BANK, GOV, LOGIN, OWN, VAULT  # noqa: E402
from jarvis.notify import fcm  # noqa: E402

bad = 0


def check(name, ok, info=""):
    global bad
    bad += not ok
    print("OK  " if ok else "FAIL", name, info if not ok else "")


# 1) Öndeki tarayıcı: karar adresle
for url, title, want in [
    ("https://sube.garantibbva.com.tr/isube/login", "Garanti BBVA", BANK), ("https://www.isbank.com.tr", "İş Bankası", BANK),
    ("https://internetsubesi.akbank.com/x", "Hoş geldiniz", BANK), ("https://goguvenliodeme.bkm.com.tr/3ds", "Doğrulama", BANK),
    ("https://acs.ornek.com/pay", "3D Secure Doğrulama", BANK), ("https://www.paypal.com/tr", "Cüzdan", BANK),
    ("akbank.com/kartlar", "Akbank", BANK), ("https://www.ziraatbank.com.tr", "ZİRAAT", BANK),
    ("https://passwords.google.com/", "Google", VAULT), ("chrome://password-manager/passwords", "Ayarlar", VAULT),
    ("edge://wallet/passwords", "Cüzdan", VAULT), ("about:logins", "Firefox", VAULT), ("https://vault.bitwarden.com", "Kasa", VAULT),
    ("https://www.turkiye.gov.tr/", "Ana sayfa", GOV),
    # Banka ADI geçen sıradan sayfalar engellenmez, yoksa ajan işe yaramaz
    ("https://www.google.com/search", "Akbank - Google'da Ara", None), ("https://www.youtube.com/watch", "Garanti BBVA reklamı", None),
    ("https://github.com/x/y", "git-checkout · password reset", None), ("https://www.bbc.com/turkce", "Merkez Bankası faiz kararı", None),
    ("chrome://newtab/", "Yeni Sekme", None), ("http://127.0.0.1:8765/hud", "Jarvis", None), ("localhost:3000", "app", None),
    ("https://learn.ieu.edu.tr", "Learn", None)]:
    got = privacy.front_kind({"window": {"title": title, "process": "chrome", "url": url}})
    check(f"adres {url} [{title}] → {want}", got == want, got)
W = lambda **k: {"window": {"title": "Sayfa", "process": "chrome", "url": "https://ornek.com", **k}}  # noqa: E731
check("sayfada görünen şifre alanı", privacy.front_kind(W(password=True)) == LOGIN)
check("odak şifre alanında", privacy.front_kind({**W(), "focus": {"password": True}}) == LOGIN)
check("kart numarası alanı", privacy.front_kind({**W(), "elements": [{"type": "Edit", "name": "Kart Numarası"}]}) == BANK)
check("CVV alanı", privacy.front_kind({**W(), "elements": [{"type": "Edit", "name": "CVV"}]}) == BANK)
check("adı CVV geçen bağlantı sayılmaz", privacy.front_kind({**W(), "elements": [{"type": "Hyperlink", "name": "CVV nedir"}]}) is None)
check("Deniz'in kelimesi (adres)", privacy.front_kind(W(url="https://muhasebe.ornek.com"), ["Muhasebe"]) == OWN)

# 2) Adresi olmayan pencereler: başlık + program
for title, proc, want in [
    ("KeePassXC", "KeePassXC.exe", VAULT), ("Kasa", "1Password.exe", VAULT), ("Windows Güvenliği", "CredentialUIBroker.exe", VAULT),
    ("İŞ BANKASI", "ApplicationFrameHost.exe", BANK), ("Yapı Kredi Mobil", "x.exe", BANK), ("DenizBank ekstre.pdf", "x.exe", BANK),
    ("Oturum aç - Google", "chrome.exe", LOGIN), ("şifreler.txt - Not Defteri", "notepad.exe", LOGIN), ("e-Devlet Kapısı", "chrome.exe", GOV),
    ("Not Defteri", "notepad.exe", None), ("garanti belgesi - Word", "winword.exe", None), ("Discord", "Discord.exe", None),
    ("Deniz ödev - Word", "winword.exe", None), ("Login To The Moon.mp3", "x.exe", LOGIN), ("Teblig - Word", "winword.exe", None)]:
    got = privacy.title_kind(title, proc)
    check(f"pencere {title} → {want}", got == want, got)

# 3) Karartma: arkadaki/yandaki hassas pencere
MON = (0, 0, 1000, 500)
win = lambda h, t, r, p="x.exe", lay=False: {"hwnd": h, "title": t, "process": p, "rect": r, "layered": lay}  # noqa: E731


def masked(wins, fg=1):
    img = np.full((50, 100, 3), 9, np.uint8)
    privacy.mask(img, MON, wins, fg)
    return img[:, :, 0] == 0


FRONT = win(1, "Not Defteri", (0, 0, 500, 500))
m = masked([FRONT, win(2, "Akbank", (400, 0, 900, 500))])
check("öndekinin örtmediği kısım kararır", m[25, 60] and m[25, 88] and not m[25, 20] and not m[25, 95])
check("sınırda açık şerit kalmaz", m[25, 50] and m[25, 49], m[25, 45:55])
check("sıradan pencere kararmaz", not masked([FRONT, win(2, "Discord", (400, 0, 900, 500))]).any())
m = masked([win(3, "Bitwarden", (100, 100, 300, 300)), FRONT])
check("öndekinin üstünde duran şifre penceresi kararır", m[20, 20] and not m[45, 45])
m = masked([FRONT, win(4, "NVIDIA Overlay", (0, 0, 1000, 500), lay=True), win(2, "Akbank", (500, 0, 1000, 500))])
check("aradaki saydam pencere bankayı açığa çıkarmaz", m[25, 75])
m = masked([win(1, "Saydam", (0, 0, 1000, 500), lay=True), win(2, "Akbank", (500, 0, 1000, 500))])
check("öndeki saydamsa altındaki banka yine kararır", m[25, 75])
check("öndeki listede yoksa hepsi kararır", masked([win(2, "Akbank", (0, 0, 1000, 500))], fg=77).all())
check("başka monitördeki pencere taşmaz", not masked([FRONT, win(2, "Akbank", (-900, 0, -100, 500))]).any())

# 4) Uçtan uca: hassas pencerede Gemini HİÇ çağrılmaz
sent: list = []
fg, wins, snaps = [(1, "Sayfa - Google Chrome")], [[]], [{}]
winio.dpi_aware = lambda: None
winio.active_monitor = lambda: MON
winio.foreground = lambda: fg[0]
winio.windows = lambda: wins[0]
winio.capture = lambda r, w=1280: np.full((50, 100, 3), 9, np.uint8)
winio.user_moved = lambda: False
fcm.send_data = fcm.send = lambda *a, **k: None
gemini.generate = lambda models, system, prompt, img, schema, timeout=45: sent.append((prompt, img)) or (
    {"action": "done", "risk": "none", "thought": "", "summary": "bitti"}, "sahte")


class FakeUia:
    def snapshot(self, *a, **k):
        return snaps[0]() if callable(snaps[0]) else snaps[0]

    focus = snapshot

    def close(self):
        pass


class Quiet:
    def __getattr__(self, _):
        return lambda *a, **k: None


uia.Uia = FakeUia
logs: list = []
core._log = lambda run, **kw: logs.append(kw)
_cfg = core.load_config


def cfg(*a, **k):
    c = _cfg(*a, **k)
    c.agent.step_delay = 0
    return c


core.load_config = cfg


def go(title, proc="chrome", url="", page=True, others=(), **w):
    sent.clear()
    logs.clear()
    fg[0] = (1, title)
    wins[0] = [win(1, title, (0, 0, 500, 500), proc + ".exe"), *others]
    snaps[0] = {"window": {"title": title, "process": proc, "url": url, "page": page, **w}, "focus": {}, "elements": []}
    return core._loop(core.Run(id="t", task="şuna bak"), Quiet())


ok, msg = go("Hesabım", url="https://internetsubesi.akbank.com/hesap")
check("bankada görüntü gitmez, görev durur", not ok and not sent and "banka" in msg and "göndermedim" in msg, msg)
check("günlüğe pencere başlığı yazılmaz", logs == [{"event": "private", "kind": BANK}], logs)
ok, msg = go("Giriş", url="https://ornek.com/giris", password=True)
check("şifre alanı olan sayfada gitmez", not ok and not sent, msg)
ok, msg = go("KeePass", "KeePass")
check("şifre yöneticisinde gitmez", not ok and not sent, msg)
ok, msg = go("Sayfa", url="https://ornek.com", page=False)
check("sayfa okunamadıysa gitmez", not ok and not sent and "okuyamadım" in msg, msg)
ok, msg = go("Hava durumu", url="https://www.google.com/search", others=(win(2, "Akbank", (500, 0, 1000, 500)),))
check("sıradan sayfa gider", ok and len(sent) == 1, msg)
snaps_ok = snaps[0]
snaps[0] = {}
sent.clear()
ok, msg = core._loop(core.Run(id="t", task="x"), Quiet())
check("pencere özeti boşsa tarayıcıdan gitmez", not ok and not sent, msg)
# Görüntü alınırken bankaya geçilirse
seq = [(1, "Hava durumu"), (1, "Akbank İnternet")]
fg_calls = [0]


def moving():
    fg_calls[0] += 1
    return seq[0] if fg_calls[0] == 1 else seq[1]


winio.foreground = moving
wins[0] = [win(1, "Akbank İnternet", (0, 0, 500, 500), "chrome.exe")]
snaps[0] = {"window": {"title": "Akbank İnternet", "process": "chrome", "url": "https://www.akbank.com", "page": True}, "elements": []}
sent.clear()
ok, msg = core._loop(core.Run(id="t", task="x"), Quiet())
check("tam o anda bankaya geçilirse gitmez", not ok and not sent, msg)

print("HATALI:", bad)
sys.exit(1 if bad else 0)
