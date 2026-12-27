"""Bilgisayar ajanı testi (kuyruk 6b): ekran, fare/klavye, Gemini, telefon SAHTE; döngü + güvenlik kapısı.

    uv run python tests/test_agent.py
"""
import os, sys, tempfile, threading, zlib

os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

import numpy as np  # noqa: E402

from jarvis.agent import apps, core, gemini, uia, winio  # noqa: E402
from jarvis.notify import fcm  # noqa: E402

core.RUNS_DIR = core.RUNS_DIR.__class__(tempfile.mkdtemp())
did: list = []
MON = (0, 0, 2000, 1000)
winio.dpi_aware = lambda: None
_fg = [1]
winio.foreground = lambda: (_fg[0], "Not Defteri")
winio.active_monitor = lambda: MON
winio.windows = lambda: []
winio.capture = lambda rect, max_w=1280: np.zeros((10, 20, 3), np.uint8)
winio.click = lambda x, y, button="left", count=1: did.append(("click", x, y, button, count))
_cursor = [(0, 0)]
winio.cursor = lambda: _cursor[0]
winio.type_text = lambda text, stop=None: did.append(("type", text))
winio.press = lambda combo: did.append(("key", combo))
winio.scroll = lambda x, y, n: did.append(("scroll", x, y, n))
apps.open_app = lambda name: did.append(("app", name)) or apps.Acilis("Not Defteri")
fcm.send = lambda *a, **k: did.append(("fcm",))
fcm.send_data = lambda d: did.append(("fcm_data", d["action"]))

SNAP: dict = {}


class FakeUia:
    def snapshot(self, *a, **k):
        return SNAP

    def focus(self, *a, **k):
        return {k: v for k, v in SNAP.items() if k != "elements"}

    def close(self):
        pass


uia.Uia = FakeUia
PLAN: list = []
gemini.generate = lambda models, system, text, img, schema, timeout=45: (
    {"ne": "doğru öğe", "istenen": True} if "istenen" in schema["properties"] else PLAN.pop(0), "sahte")  # ilki silme denetimi


class FakeOverlay:
    def __init__(self, answer=None):
        self.answer = answer

    def status(self, t):
        pass

    def ask(self, text, cb):
        if self.answer is not None:
            threading.Thread(target=cb, args=(self.answer,)).start()

    def end_ask(self):
        pass

    def highlight(self, rect, text, seconds=8):
        did.append(("highlight", tuple(rect), text))


bad = 0


def check(name, cond, extra=""):
    global bad
    print(("OK  " if cond else "FAIL"), name, extra if not cond else "")
    bad += 0 if cond else 1


def run(plan, snap=None, answer=None, stop_after=None, teach=False, task="deneme"):
    did.clear()
    PLAN[:] = plan
    SNAP.clear()
    SNAP.update(snap or {"window": {"title": "Not Defteri"}, "focus": {"type": "Edit", "password": False},
                         "elements": [{"type": "Button", "name": "Gönder", "rect": [100, 100, 200, 140]},
                                      {"type": "Edit", "name": "Metin", "rect": [0, 200, 2000, 900]},
                                      {"type": "Button", "name": "Yan", "rect": [-900, 0, -800, 40]}]})
    r = core.Run(id="t", task=task, teach=teach)
    if stop_after is not None:
        r.stop.set()
    core._current = r  # pending_confirm/answer_confirm çalışsın
    try:
        return core._loop(r, FakeOverlay(answer))
    except core.Stopped:
        return "stopped"
    finally:
        core._current = None


A = lambda action, **kw: {"thought": "t", "action": action, "risk": "none", **kw}  # noqa: E731
_real_cfg = core.load_config


def _fast_cfg(*a, **k):
    c = _real_cfg(*a, **k)
    c.agent.step_delay, c.agent.confirm_timeout = 0, 2
    return c


core.load_config = _fast_cfg

# 1) Uygulama aç → ekranda görünce bitti
ok, msg = run([A("open_app", text="Not Defteri"), A("done", summary="Not Defteri açık, boş belge görünüyor")])
check("open_app + done", ok and ("app", "Not Defteri") in did, (ok, msg, did))

# 2) Öğe numarasıyla tıklama: merkezine tıklar; listedeki 3. öğe başka monitörde → listeye girmez
ok, msg = run([A("click", element=2), A("done", summary="ok")])
check("öğe numarasıyla tıklama (merkez)", ("click", 1000, 550, "left", 1) in did, did)
text, elems = core._elements_text(SNAP, MON)
check("başka monitördeki öğe elenir", len(elems) == 2 and "Yan" not in text, text)

# 3) Koordinat yedeği: 0-1000 → monitör pikseli
ok, msg = run([A("click", x=500, y=500), A("done", summary="ok")])
check("koordinat yedeği", ("click", 1000, 500, "left", 1) in did, did)

# 4) "Gönder" düğmesi: model risk=none dese de sorulur; HAYIR → tıklanmaz
ok, msg = run([A("click", element=1)], answer=False)
check("riskli tıklama reddedilince yapılmaz", not ok and not any(d[0] == "click" for d in did)
      and ("fcm_data", "agent_confirm") in did, (msg, did))

# 5) Aynısı EVET → tıklanır
ok, msg = run([A("click", element=1), A("done", summary="gönderildi")], answer=True)
check("riskli tıklama onaylanınca yapılır", ok and any(d[0] == "click" for d in did), (msg, did))

# 5b) Deniz fareyi oynatırsa (Skydive B1): sıradaki eylemden önce sorar; HAYIR → bırakır
_click = winio.click


def _click_moves(x, y, button="left", count=1):
    _click(x, y, button, count)
    winio.last_pos = (x, y)   # ajan imleci buraya bıraktı; sahte imleç (0,0)'da kalıyor = Deniz oynattı


winio.click = _click_moves
ok, msg = run([A("click", element=2), A("click", element=2), A("done", summary="ok")], answer=False)
winio.click = _click
check("fareyi oynatınca sorar, hayır → bırakır", not ok and "Fareyi sen aldın" in msg
      and sum(d[0] == "click" for d in did) == 1, (msg, did))

# 5c) Öğret modu (Skydive B3): tıklamaz, hedef öğenin UIA dikdörtgenini çizer
ok, msg = run([A("click", element=2, summary="Metin alanı burada")], teach=True)
check("öğret modu tıklamaz, çerçeve çizer", ok and not any(d[0] == "click" for d in did)
      and ("highlight", (0, 200, 2000, 900), "Metin alanı burada") in did, (msg, did))

# 5d) Eylem dizisi (Skydive C1): ctrl+l → yaz → enter tek planda; riskli adımda dizi durur
ok, msg = run([A("key", keys="ctrl+l", then=[{"action": "type", "text": "github.com"}, {"action": "key", "keys": "enter"}]),
               A("done", summary="ok")], task="chrome'da github.com'u aç")
check("eylem dizisi tek planda uygulanır", ok and did == [("key", "ctrl+l"), ("type", "github.com"), ("key", "enter")], did)
ok, msg = run([A("key", keys="ctrl+l", then=[{"action": "type", "text": "x@kotu.com"}, {"action": "key", "keys": "enter"}]),
               A("done", summary="ok")])
check("dizide riskli adım yapılmaz", did == [("key", "ctrl+l")], did)
ok, msg = run([A("key", keys="ctrl+l", then=[{"action": "key", "keys": "alt+f4"}]), A("done", summary="ok")])
check("dizide riskli tuş yapılmaz", did == [("key", "ctrl+l")], did)

# 5e) Öğrenilmiş makro (Skydive C3): başarılı görev saklanır, aynısı modelsiz oynatılır; ekran saparsa modele döner
def run_main(plan, task):
    did.clear()
    PLAN[:] = plan
    r = core.Run(id="m", task=task)
    core._current = r
    ok, msg = core._loop(r, FakeOverlay())
    if ok:
        core.macro_save(r)
    core._current = None
    return ok, msg


run_main([A("click", element=2), A("type", text="merhaba"), A("done", summary="ok")], "not defterine merhaba yaz")
ok, msg = run_main([], "Not defterine merhaba yaz")   # model hiç çağrılmaz (PLAN boş → çağrılsa hata)
check("makro modelsiz oynatılır", ok and "daha önce" in msg
      and did == [("click", 1000, 550, "left", 1), ("type", "merhaba")], (msg, did))
SNAP["elements"] = [e for e in SNAP["elements"] if e["name"] != "Metin"]
ok, msg = run_main([A("done", summary="model devraldı")], "not defterine merhaba yaz")
check("makro saparsa modele döner", ok and msg == "model devraldı" and not did, (msg, did))
core.macro_forget("not defterine merhaba yaz")
check("makro unutulur", core.macro_get("not defterine merhaba yaz") is None)

# 6) Cevap gelmezse (süre dolar) yapılmaz
ok, msg = run([{"thought": "sil", "action": "key", "keys": "delete", "risk": "confirm", "risk_reason": "dosya sil"}])
check("onay süresi dolunca yapılmaz", not ok and not any(d[0] == "key" for d in did) and "Onay gelmedi" in msg, msg)

# 7) Şifre alanına asla yazmaz
ok, msg = run([A("type", text="gizli123")], snap={"window": {"title": "Giriş"}, "focus": {"type": "Edit", "password": True},
                                                  "elements": []})
check("şifre alanına yazmaz, ekranı da göndermez", not ok and not any(d[0] == "type" for d in did) and "şifre" in msg
      and len(PLAN) == 1, msg)

# 8) Durdurma
check("dur → Stopped", run([A("wait")], stop_after=0) == "stopped")

# 9) Model "ask"/"fail" → durur, Deniz'e söyler
ok, msg = run([A("ask", summary="CAPTCHA çıktı, sen çöz")])
check("ask → durur", not ok and "CAPTCHA" in msg, msg)

# 10) Üst üste geçersiz hedef → bırakır
ok, msg = run([A("click"), A("click"), A("click")])
check("geçersiz hedef 3 kez → bırakır", not ok and "Hedef" in msg, msg)

# 11) Enter, e-posta penceresinde riskli sayılır
check("e-postada Enter riskli", core.risk_of({"action": "key", "keys": "enter"}, None,
                                             {"window": {"title": "Gelen kutusu - Gmail"}}) is not None)
check("Not Defteri'nde Enter riskli değil", core.risk_of({"action": "key", "keys": "enter"}, None,
                                                        {"window": {"title": "Not Defteri"}}) is None)

# 11b) 16 Ara test raporu (hata 3): risk kapısındaki delikler
R = core.risk_of
note = {"window": {"title": "Not Defteri", "process": "notepad.exe"}}
check("satır sonlu metin riskli", R({"action": "type", "text": "selam\nnasılsın"}, None, note) is not None)
check("düz metin riskli değil", R({"action": "type", "text": "selam nasılsın"}, None, note) is None)
for k in ("win+r", "Win + R", "windows+r", "alt+f4", "ctrl+w"):
    check(f"{k} riskli", R({"action": "key", "keys": k}, None, note) is not None)
check("ctrl+l riskli değil", R({"action": "key", "keys": "ctrl+l"}, None, note) is None)
for b in ("Evet", "Tamam", "OK", "Yes", "İzin ver"):
    check(f"\"{b}\" düğmesi riskli", R({"action": "click"}, {"name": b}, note) is not None)
check("\"Dosya\" düğmesi riskli değil", R({"action": "click"}, {"name": "Dosya"}, note) is None)
check("Discord'da Enter riskli", R({"action": "key", "keys": "enter"}, None,
                                   {"window": {"title": "#genel", "process": "Discord.exe"}}) is not None)
check("youtube.com onaysız", R({"action": "open_url", "text": "https://www.youtube.com/watch?v=1"}, None, note) is None)
check("learn onaysız", R({"action": "open_url", "text": "learn.ieu.edu.tr/student"}, None, note) is None)
check("bilinmeyen site sorulur", R({"action": "open_url", "text": "evil-example.ru/x"}, None, note) is not None)
check("benzer ad kandırmaz", R({"action": "open_url", "text": "https://google.com.evil.ru"}, None, note) is not None)

# 12) Kota dolunca: tüm modeller 429 → QuotaError mesajı
import urllib.error  # noqa: E402

import importlib  # noqa: E402

g = importlib.reload(gemini)  # sahte generate'i geri al, gerçek generate'i sahte HTTP ile dene


def _429(*a, **k):
    raise urllib.error.HTTPError("u", 429, "kota", {}, __import__("io").BytesIO(b"{}"))


g._post = _429
g.api_key = lambda: "sahte"
try:
    g.generate(["a", "b"], "s", "t", None, {})
    check("429 → QuotaError", False)
except g.QuotaError:
    check("429 → QuotaError", True)

# 12b) Yarış: ilk model susarsa öbürü cevaplar; 503'te hemen öbürüne geçer; ikisi de yoğunsa hata
import time as _t  # noqa: E402

_ok = {"candidates": [{"content": {"parts": [{"text": '{"action": "wait"}'}]}}]}
g.YEDEK_SN = 0.1
g._post = lambda m, *a: (_t.sleep(1.5) if m == "a" else None) or _ok
t0 = _t.perf_counter()
check("susan model beklenmez", g.generate(["a", "b"], "s", "t", None, {})[1] == "b" and _t.perf_counter() - t0 < 1)


def _503(m, *a):
    if m == "a":
        raise urllib.error.HTTPError("u", 503, "yoğun", {}, __import__("io").BytesIO(b"{}"))
    return _ok


g._post = _503
g.YEDEK_SN = 5
t0 = _t.perf_counter()
check("503'te hemen öbür model", g.generate(["a", "b"], "s", "t", None, {})[1] == "b" and _t.perf_counter() - t0 < 1)
check("JPEG üretilir", winio.jpg(np.full((9, 11, 3), 200, np.uint8))[:2] == b"\xff\xd8")
check("HUD'a Alt+F4 yok", core._kendi_penceresi({"action": "key", "keys": "alt+f4"}, {"title": "Ultron"})
      and not core._kendi_penceresi({"action": "key", "keys": "alt+f4"}, {"title": "Not Defteri"}))

# 12c) "X'i aç …" ilk adımı modele sorulmaz
_eski = apps.resolve
apps.resolve = lambda s: ("hesap makinesi", "id") if apps.norm(s).startswith("hesap makinesi") else None
for gorev, n in (("bilgisayarda hesap makinesini aç ve 12 çarpı 8 hesapla", 1), ("Ekrandaki oyunu oyna", 0), ("Pofi sohbetini aç", 0)):
    rr = core.Run(id="t", task=gorev)
    core._ilk_uygulama(rr, __import__("types").SimpleNamespace(status=lambda *_: None))
    check(f"ilk uygulama: {gorev[:25]}", len(rr.history) == n)
apps.resolve = _eski

# 13) start(): test ortamında ajan kapalı (gerçek ekran/Gemini asla)
check("test ortamında start kapalı", "kapalı" in core.start("bir şey yap"))

# 14) PNG ve tuş ayrıştırma
p = winio.png(np.full((3, 4, 3), 200, np.uint8))
i = p.index(b"IDAT")
n = int.from_bytes(p[i - 4:i], "big")
check("PNG geçerli", p[:8] == b"\x89PNG\r\n\x1a\n" and len(zlib.decompress(p[i + 4:i + 4 + n])) == 3 * (1 + 4 * 3))
check("tuş ayrıştırma", winio.parse_keys("ctrl+shift+t") == [0x11, 0x10, ord("T")])
try:
    winio.parse_keys("ctrl+çç")
    check("bilinmeyen tuş hata", False)
except ValueError:
    check("bilinmeyen tuş hata", True)

# 15) Uygulama adı ekleri
check("ek çıkarma", "not defteri" in apps._candidates("Not Defteri'ni") and "chrome" in apps._candidates("chromeu"))

# Bildirim kuralı (16 Ara): PC'den verilen görevin sonucu, Deniz PC başındayken telefona gitmez
from jarvis.modules import pc as _pc  # noqa: E402
for from_phone, away, want in [(False, False, False), (True, False, True), (False, True, True)]:
    did.clear()
    _pc.user_away = lambda idle_minutes=2, a=away: a
    core._notify(core.Run(id="x", task="t", from_phone=from_phone), True, "ok")
    got = ("fcm",) in did
    check(f"bildirim telefondan={from_phone} uzakta={away}", got == want, did)

# B2: görev sürerken kalıba uymayan cümle göreve eklenir, sıradaki istemde bir kez görünür
from jarvis.router import intents  # noqa: E402

core._current = core.Run(id="n", task="youtube'da kedi videosu aç")
r = intents.route("hayır yeni sekmede aç")
r2 = intents.route("saat kaç")              # yerel komut göreve girmez
r3 = intents.route("dur")                   # durdurma ayrı kalır
note = core._notes(core.Run(id="x", task="t", inbox=["hayır yeni sekmede aç"]))
check("görev sürerken düzeltme göreve eklenir", r and r.speak == "Tamam, göreve ekledim."
      and core._current.inbox == ["hayır yeni sekmede aç"], (r and r.speak, core._current.inbox))
check("yerel komut ve 'dur' göreve girmez", r2 and r2.intent == "saat" and r3 and r3.intent == "ajan"
      and len(core._current.inbox) == 1, (r2 and r2.intent, r3 and r3.speak))
check("düzeltme istemde görünür", "DENİZ GÖREV SIRASINDA" in note and "yeni sekmede" in note, note)
core._current = None
idle = intents.route("hayır yeni sekmede aç")
check("görev yokken göreve eklenmez", idle is None or idle.speak != "Tamam, göreve ekledim.", idle)

# C4: görevde geçmeyen e-posta/adres/numara yazmak sorulur (ekrandaki yazıdan enjeksiyon)
T = lambda text: {"action": "type", "text": text, "risk": "none"}  # noqa: E731
check("görevde olmayan e-posta sorulur", core.risk_of(T("saldirgan@kotu.com"), None, {}, "kedi videosu ara"))
check("görevde olan e-posta sorulmaz", core.risk_of(T("ali@okul.edu"), None, {}, "ali@okul.edu adresine yaz") is None)
check("görevde olmayan numara sorulur", core.risk_of(T("TR12 0006 4000 0011 2345 6789"), None, {}, "not al"))
check("sıradan arama metni sorulmaz", core.risk_of(T("kedi videoları"), None, {}, "youtube'da kedi videosu aç") is None)
check("görevdeki site adı sorulmaz", core.risk_of(T("github.com"), None, {}, "chrome'da github.com'u aç") is None)

# ── 23 Ara denetimi: risk kapısındaki delikler ─────────────────────────────────────────────────────────────
nd = {"window": {"title": "Not Defteri", "process": "notepad"}}
dlg = {"window": {"title": "Dosyayı Sil", "process": "explorer"}, "focus": {"type": "Button", "name": "Evet"}}
term = {"window": {"title": "Windows PowerShell", "process": "WindowsTerminal"}}
gm = {"window": {"title": "Gelen Kutusu - Gmail - Google Chrome", "process": "chrome"}}
key = lambda k, s: R({"action": "key", "keys": k}, None, s)  # noqa: E731
check("Enter odaktaki 'Evet'e basar: sorulur", key("enter", dlg) and key("space", dlg))
check("terminalde Enter ve yazı sorulur", key("enter", term) and key("ctrl+v", term)
      and R({"action": "type", "text": "dir"}, None, term, "dir yaz"))
for k in ("control+w", "f4+alt", "enter+ctrl", "Return + Control", "delete+shift", "win+x", "super+r"):
    check(f"tuş yazımı kandırmaz: {k}", key(k, nd))
check("Gmail'de tek tuş kısayolu sorulur", R({"action": "type", "text": "#"}, None, gm, "maillere bak"))
check("Gmail arama kutusunda Enter serbest", key("enter", {**gm, "focus": {"type": "Edit", "name": "Postada ara"}}) is None)
for n in ("SİL", "SIL", "Tamam(&O)", "Evet (E)", "İlet", "Kur", "Bu bilgisayarı sıfırla", "Boşalt", "Üzerine yaz", "Kabul Ediyorum",
          "Hesabımı Kapat", "Ödevi teslim et", "Sınavı başlat", "kurulum.exe"):
    check(f"düğme sorulur: {n}", R({"action": "click"}, {"name": n, "type": "Button"}, nd))
for n in ("Ödevler", "Gönderilenler", "Silinmiş Öğeler", "Siparişlerim", "Ödeme Geçmişi", "Yeniden yükle", "Kapat", "Dosya",
          "Ödev Teslim Tarihleri", "Abonelikler"):
    check(f"gezinme sorulmaz: {n}", R({"action": "click"}, {"name": n, "type": "Hyperlink"}, nd) is None)
check("e-postada adsız simge sorulur", R({"action": "click", "thought": "simge"}, None, gm))
check("adsız simge: model 'gönder' diyorsa sorulur", R({"action": "click", "thought": "Gönder simgesi"}, {"name": "(adsız: b7)"}, nd))
for u in ("https://google.com@kotu.example/x", "https://kotu.example\\@google.com/x", "javascript:alert(1)", "steam://uninstall/730",
          "https://www.google.com/url?q=https://kotu.example", "https://mail.google.com/mail/?view=cm&to=x@y.z"):
    check(f"adres sorulur: {u[:45]}", R({"action": "open_url", "text": u}, None, nd))
check("dosya adı ve tarih yazmak sorulmaz", R(T("rapor.docx"), None, nd, "kaydet") is None
      and R(T("2026-12-22"), None, nd, "kaydet") is None)
check("e-postanın bir parçası 'görevde var' sayılmaz", R(T("li@okul.edu"), None, nd, "ali@okul.edu adresine yaz"))

# Esc×2 onay beklerken: hem durur hem sonradan gelen "evet" yaptırmaz
g.generate = lambda models, system, text, img, schema, timeout=45: (PLAN.pop(0), "sahte")  # 12. adım gerçeğini geri yüklemişti


class EscOverlay(FakeOverlay):
    def ask(self, text, cb):
        def go():
            core._halt(core._current)
            cb(True)
        threading.Thread(target=go).start()


def scenario(plan, snap, overlay, task="deneme"):
    did.clear()
    PLAN[:] = plan
    SNAP.clear()
    SNAP.update(snap)
    r = core.Run(id="s", task=task)
    core._current = r
    try:
        return core._loop(r, overlay)
    except core.Stopped:
        return "stopped"
    finally:
        core._current, _fg[0] = None, 1


send = {"window": {"title": "Uygulama", "process": "app"}, "focus": {"type": "Edit"},
        "elements": [{"type": "Button", "name": "Gönder", "rect": [100, 100, 200, 140]}]}
check("Esc×2 onayı iptal eder, geç gelen evet yaptırmaz",
      scenario([A("click", element=1)], send, EscOverlay()) == "stopped" and not any(d[0] == "click" for d in did), did)


class SwitchOverlay(FakeOverlay):
    """Onay beklerken ekran değişir (başka pencere açılır), sonra evet gelir."""
    def ask(self, text, cb):
        SNAP["window"], SNAP["elements"] = {"title": "Banka", "process": "chrome"}, []
        cb(True)


scenario([A("click", element=1), A("done", summary="x")], send, SwitchOverlay())
check("onay beklerken ekran değişirse eski yere tıklanmaz", not any(d[0] == "click" for d in did), did)

# Şifre alanına klavyeyle de yazılmaz; model bozuk JSON verirse çökmez; aynı yerde takılırsa bırakır
pw = {"window": {"title": "Giriş", "process": "app"}, "focus": {"type": "Edit", "password": True}, "elements": []}
for k in ("ctrl+v", "a", "enter"):
    res = scenario([A("key", keys=k)], pw, FakeOverlay())
    check(f"şifre alanında {k} yok", not any(d[0] == "key" for d in did) and "şifre" in res[1], (res, did))
    # İkinci kilit (makro ve klavye dizisi ekranı göndermeden çalışır): odak şifre alanındaysa tuş yok
    check(f"şifre kilidi: {k}", core.password_block(A("key", keys=k), {"password": True}))
check("şifre kilidi: yazma", core.password_block(A("type", text="x"), {"password": True})
      and not core.password_block(A("type", text="x"), {"password": False}))
SAFE = {"window": {"title": "Uygulama", "process": "app"}, "focus": {"type": "Edit"},
        "elements": [{"type": "Button", "name": "Sonraki", "rect": [100, 100, 200, 140]}]}
res = scenario([["liste"], A("key", keys=["ctrl", "l"], then="x"), A("click", element="1"), A("done", summary="ok")], SAFE, FakeOverlay())
check("bozuk model cevabı çökertmez", res == (True, "ok") and ("key", "ctrl+l") in did and any(d[0] == "click" for d in did), (res, did))
res = scenario([A("click", element=1)] * 10, SAFE, FakeOverlay())
check("aynı yerde takılırsa bırakır", not res[0] and sum(d[0] == "click" for d in did) == 2, (res, did))

# Makro: başka pencere öndeyken oynamaz; öğrenirken sorulan adım yine sorulur; "1,5" ile "15" karışmaz
def learn(plan, snap, task, answer=None):
    did.clear()
    PLAN[:] = plan
    SNAP.clear()
    SNAP.update(snap)
    r = core.Run(id="l", task=task)
    core._current = r
    ok, _ = core._loop(r, FakeOverlay(answer))
    core.macro_save(r)
    core._current = None
    return ok


learn([A("key", keys="ctrl+a"), A("key", keys="backspace"), A("done", summary="ok")], {**SAFE, "elements": []}, "içeriği temizle")
res = scenario([A("fail", summary="model baktı")], {"window": {"title": "Tez.docx - Word", "process": "WINWORD"}, "focus": {},
                                                       "elements": []}, FakeOverlay(), task="İçeriği temizle!")
check("makro başka pencerede oynamaz", res == (False, "model baktı") and not did, (res, did))
learn([A("click", element=1, risk="confirm", risk_reason="her şeyi siler"), A("done", summary="ok")], SAFE, "arşivi hallet", True)
res = scenario([], SAFE, FakeOverlay(False), task="arşivi hallet")
check("makro, öğrenirken sorulan adımı yine sorar", not res[0] and not any(d[0] == "click" for d in did), (res, did))
check("makro anahtarı sayıları karıştırmaz", core._task_key("1,5 saat ayarla") != core._task_key("15 saat ayarla")
      and core._task_key("Işığı aç!") == core._task_key("ışığı aç"))

print(f"\nHATALI: {bad}")
sys.exit(1 if bad else 0)

