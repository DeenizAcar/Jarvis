"""25 Ara 19:14 denemesinde Deniz'in söyledikleri, sırasıyla (yan etki yok).   uv run python tests/test_rapor25d.py"""
import os, sys, tempfile, time
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace as NS

os.environ["JARVIS_DATA_DIR"], os.environ["JARVIS_NO_SCHEDULER"] = tempfile.mkdtemp(), "1"
sys.stdout.reconfigure(encoding="utf-8")
from jarvis.agent import apps  # noqa: E402

from jarvis.modules import pc as _pc  # noqa: E402

RESOLVE, AC = apps.resolve, getattr(_pc.open_url, "__wrapped__", _pc.open_url)
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "olcum"))
import harness as H  # noqa: E402
from jarvis.agent import core, winio  # noqa: E402
from jarvis.modules import geri, kisayol as K, takvim_sil as ts  # noqa: E402
from jarvis.router import intents as I  # noqa: E402

bad = 0


def ok(ad, k, *ek):
    global bad
    bad += not k
    print("OK  " if k else "FAIL", ad, *(() if k else ek))


# ── Geri Bildirim Merkezi faciası ──
eski = apps.start_apps
apps.start_apps = lambda: {"geri bildirim merkezi": "x", "google chrome": "c", "claude": "k", "ses kaydedici": "s"}
ok("'geri' uygulama adı değil", RESOLVE("geri") is None, RESOLVE("geri"))
ok("tam adıyla açılır", RESOLVE("geri bildirim merkezini") == ("geri bildirim merkezi", "x"), RESOLVE("geri bildirim merkezini"))
ok("kılavdu = Claude", RESOLVE("kılavdu") == ("claude", "k"), RESOLVE("kılavdu"))
apps.start_apps = eski
bas, on = [], [1, "YouTube - Google Chrome", "chrome.exe"]
K._on, K._bas = lambda: tuple(on), bas.append
arka = [None]
K._arkadaki = lambda tar: arka[0]
geri.yeni(); I.route("sekmeyi kapat"); geri.yeni()
r = I.route("geri aç")
ok("sekmeyi kapat → geri aç: sekme geri gelir", bas == ["ctrl+w", "ctrl+shift+t"] and r.intent == "geri_al", bas, r)
kapat = []
_m = I._match
I._match = lambda t: (kapat.append(t), _m(t))[1]
I.route("Ultron, geri bildirim merkezini kapattı")
ok("'kapattı' diye duyulan 'kapat'tır", "geri bildirim merkezini kapat" in kapat, kapat)
I._match = _m

# ── Sekme ve pano ──
bas.clear(); on[:] = [5, "Geri Bildirim Merkezi", "applicationframehost.exe"]; arka[0] = (1, "YouTube - Google Chrome", "chrome.exe")
ok("tarayıcı arkadaysa yeni sekme için öne alınır", "açtım" in K.yap("yeni sekme aç") and bas == ["ctrl+t"], bas)
bas.clear()
ok("ama arkadaki sekme kapatılmaz", "basmadım" in K.yap("sekmeyi kapat") and not bas, bas)
on[:] = [9, "Jarvis", "msedge.exe"]
ok("pano öndeyken arkasındaki pencere kaydırılır", K.yap("aşağı kaydır") == "Tamam." and bas == ["pagedown"], bas)
yazi = []
winio_eski = winio.press, winio.type_text, winio.foreground
winio.press, winio.type_text, winio.foreground = lambda c: yazi.append(c), lambda t, stop=None: yazi.append(t), lambda: (on[0], on[1])
A = K.ayni_sekme.__wrapped__
on[:] = [1, "Yeni Sekme - Google Chrome", "chrome.exe"]
ok("boş sekmede site aynı sekmede açılır", A("https://www.youtube.com") and yazi == ["ctrl+l", "https://www.youtube.com", "delete", "enter"], yazi)
yazi.clear(); on[1] = "Ödev - Google Dokümanlar - Google Chrome"
ok("dolu sekmenin üstüne yazılmaz", not A("https://x.com") and not yazi, yazi)
gor = []
K.ayni_sekme = lambda u: gor.append((u, K.AYNI.get())) or True
from jarvis.modules import pc  # noqa: E402

for c in ("youtube'u aynı sekmede aç", "aynı sekmede youtube aç"):
    H.reset(); gor.clear()
    r = I.route(c)
    ok(f"{c}", r is not None and r.intent in ("youtube", "site", "ayni_sekme"), r)
ok("izin sonrasında kalmaz", K.AYNI.get() is False)
winio.press, winio.type_text, winio.foreground = winio_eski

# ── Sürekli kaydırma ──
on[:] = [1, "YouTube - Google Chrome", "chrome.exe"]
teker = []
K._tekerlek = lambda h, d: teker.append(d) or True
r = I.route("sürekli aşağı kaydır yavaş yavaş")
ok("ajansız kaydırır", r and r.intent == "kaydir" and K._kay["acik"], r)
time.sleep(0.5)
yavas = -sum(teker); teker.clear()
ok("aşağı doğru", yavas > 0, yavas)
I.route("biraz hızlı"); I.route("hızlandır"); time.sleep(0.5)
ok("hızlanır", -sum(teker) > yavas * 2, yavas, sum(teker))
r = I.route("Kaydırmayı durdur"); time.sleep(0.15); teker.clear(); time.sleep(0.3)
ok("durdurunca durur", r.speak == "Durdum." and not teker, r, teker)
I.route("sürekli aşağı kaydır"); r = I.route("dur"); time.sleep(0.12)
ok("çıplak dur da yeter", r.speak == "Durdum." and not K._kay["acik"], r)
ok("kaydırma yokken 'hızlandır' alınmaz", (x := I.route("hızlandır")) is None or x.intent != "kaydir", x)
ok("tek seferlik kaydırma aynı", I.route("aşağı kaydır").intent == "kisayol")
ok("anlatı komut değil", (x := I.route("dün sürekli aşağı kaydırıp durdum")) is None or x.intent != "kaydir", x)

# ── Görev sürerken ayrı istek yutulmaz ──
notlar, durdu = [], []
yed = core.running, core.add_note, core.stop
core.running = lambda: NS(task="paint'te çizim")
core.add_note, core.stop = lambda s: notlar.append(s) or True, lambda: durdu.append(1) or True
ok("'memelileri anlat' Claude'a gider", I.route("Jarvis, bana memelileri anlat") is None and not notlar, notlar)
ok("düzeltme göreve eklenir", I.route("hayır, yeni sekmede aç").speak == "Tamam, göreve ekledim." and notlar, notlar)
ok("'çizmeyi bırak' görevi durdurur", I.route("çizmeyi bırak").speak == "Durdum." and durdu)
core.running, core.add_note, core.stop = yed

# ── Takvim: boş çıkan gün söylenir ──
e = NS(all_day=False, start=datetime(2027, 1, 3, 22, 30))
s = ts.bos_gunler("27 Ocak ve 3 Ocak'taki her şeyi", [e])
ok("27 Ocak boşsa söylenir", s.startswith("27 ") and "3 Ocak" not in s, s)
ok("tek günde ek söz yok", ts.bos_gunler("3 Ocak'taki her şeyi", [e]) == "")
# ── 19:33 denemesi: "Sekmeyi kapat" → "Geri aç" → "Tekrar kapat" ("kurama kapat" denenmişti) ──
from jarvis.storage.db import Message, session  # noqa: E402


def soyle(c):
    geri.yeni()
    r = I.route(c)
    if r:
        with session() as s:
            s.add(Message(role="jarvis", text=r.display or r.speak, speak=r.speak, source="router", intent=r.intent)); s.commit()
    return r


on[:] = [1, "YouTube - Google Chrome", "chrome.exe"]
bas.clear(); soyle("sekmeyi kapat"); soyle("geri aç"); r = soyle("tekrar kapat")
ok("tekrar kapat: sekme yine kapanır", bas == ["ctrl+w", "ctrl+shift+t", "ctrl+w"] and r.intent == "kisayol", bas, r)
soyle("geri aç"); bas.clear(); r = soyle("kapat")
ok("geri aç → çıplak kapat da sekmeyi kapatır", bas == ["ctrl+w"], bas, r)
with session() as s:
    s.add(Message(role="jarvis", text="Açtım: Google Chrome.", intent="uygulama")); s.commit()
    s.add(Message(role="jarvis", text="YouTube'u açtım.", intent="youtube")); s.commit()
bas.clear(); H.reset(); soyle("kapat")
ok("YouTube açıldıktan sonra kapat: Chrome değil sekme kapanır", bas == ["ctrl+w"], bas)
K._kay.update(acik=True, hiz=0); r = I.route("Şimdiki haline bir buçuk katı hızlandır")
ok("kaydırırken 'bir buçuk katı hızlandır' ajansız", r and r.intent == "kaydir" and K._kay["hiz"] == 1, r)
K._kay["acik"] = False
ok("kurama = Chrome", apps.ALIASES["kurama"] == "google chrome")
for c in ("bilgisayarı kapattı", "Ultron, bilgisayarımı kapattı", "Ultron, bizim pcyi kapattı"):
    H.reset(); r = I.route(c)
    ok(f"anlatı bilgisayarı kapatmaz: {c}", not H.calls and (r is None or r.intent not in ("pc_guc", "pc_guc_onay")), r, H.calls)
# ── 19:50 denemesi ──
for c in ("Sürekli aşağı kaydırma devam et.", "Ultron, iki kat hızlanarak aşağıya kaydır.", "Aşağı kaydır yavaş yavaş."):
    K._kay["acik"] = False; r = I.route(c); ok(f"ajansız: {c}", r and r.intent == "kaydir" and K._kay["acik"], r)
K._kay["acik"] = False; r = I.route("aşağı kaydırma"); ok("'aşağı kaydırma' kaydırmaz", not K._kay["acik"], r)
geri.yeni(); I.route("sekmeyi kapat"); geri.yeni(); geri.bitti("ajan", "Durdum."); geri.yeni(); geri.bitti("ajan", "Başlıyorum."); bas.clear(); r = I.route("geri aç")
ok("araya görev ve dur girse de geri aç sekmeyi açar", bas == ["ctrl+shift+t"], bas, r)
# ── 20:08 denemesi ──
from jarvis.voice import deneme  # noqa: E402
for c in ("Jarvis, deneme kaydını başlattı.", "Ultron, deneme kaydını başlatır mısın?", "deneme kaydına başla"):
    deneme.bitir(); r = I.route(c); ok(f"kayıt başlar: {c}", deneme.acik() and r.intent == "deneme", r)
deneme.bitir(); I.route("deneme kaydını başlatma"); ok("'başlatma' başlatmaz", not deneme.acik())
K._kay["acik"] = False; r = I.route("Yavaş yavaş sürekli aşağı kaydırmaya başla."); ok("kaydırmaya başla yerel", r and r.intent == "kaydir" and K._kay["acik"], r)
r = I.route("Ultron, kaydırmayı iki kat daha hızlandır diyorum sana."); ok("hızlandır diyorum sana", r and r.speak == "Hızlandırdım.", r)
K._kay["acik"] = False; bas.clear(); on[:] = [1, "Bir Video - YouTube - Google Chrome", "chrome.exe"]; r = I.route("Videoyu durdur.")
ok("videoyu durdur ajansız", bas == ["k"] and r.intent == "video", bas, r)
bas.clear(); on[1] = "Ödev - Google Dokümanlar - Google Chrome"; I.route("Videoyu durdur."); ok("YouTube değilse tuşa basılmaz", bas == [], bas)
on[1] = "YouTube - Google Chrome"; geri.yeni(); AC("https://www.youtube.com")
bas.clear(); geri.yeni(); r = I.route("geri al"); ok("aynı sekmede açılan sayfa geri alınır", bas == ["alt+left"], bas, r)
# ── 20:13 deneme kaydı: doğru duyulup atılan cümleler ──
from jarvis.voice import gorusme, wake  # noqa: E402
gorusme.var = lambda: False
SOHBET = ["Kanka dün akşam maçı izledin mi, çok kötü oynadılar.", "Anne yemek hazır mı, geliyorum birazdan.", "Bence o film hiç güzel değil.", "Tamam tamam, sonra konuşuruz.",
          "Bu video çok komikmiş ya.", "Yarın okula gitmeyeceğim galiba.", "Selam, nasılsın?", "Saat kaçta geliyorsun?", "Adam videoyu durdurmuş, gülüyor.", "Ben de öyle yaptım zaten."]
yed = core.running
for gorev in (None, NS(task="video aç")):
    core.running = lambda g=gorev: g
    red = [c for c in SOHBET if wake.takip(c, False)[0]]
    ok(f"sohbet alınmaz (görev {'var' if gorev else 'yok'})", not red, red)
red = [c for c in ("Videoyu durdur.", "Durdur videoyu.", "Bir tanesini aç.", "Ekrandaki videolardan bir tane video aç.", "Durdur, yeni video açma. Videoyu durdur.",
                   "16 tane video var ekranda. Bir tanesine tıklasan artık.") if not wake.takip(c, False)[0] or not wake.addressed(c, True)[0]]
ok("görev sürerken açık istek adsız da alınır", not red, red)
gorusme.var = lambda: True; ok("görüşmede yine alınmaz", not wake.takip("Videoyu durdur.", False)[0]); gorusme.var = lambda: False
durdu, bas[:], on[:] = [], [], [1, "Bir Video - YouTube - Google Chrome", "chrome.exe"]
_st, core.stop = core.stop, lambda: durdu.append(1) or True
for c in ("Durdur videoyu.", "Videoyu durdur."):
    bas.clear(); durdu.clear(); r = I.route(c); ok(f"{c} hem görev hem video durur", bas == ["k"] and durdu, bas, durdu, r)
core.running, core.stop = yed, _st
bas.clear(); r = I.route("Otuz saniyeleri al."); ok("30 sn ileri", bas == ["l"] * 3 and "ileri" in r.speak, bas, r)
bas.clear(); r = I.route("15 saniye geri sar"); ok("15 sn geri", bas == ["j", "left"], bas, r)
bas.clear(); r = I.route("Chrome'un ilk sekmesine geri dön."); ok("ilk sekme", bas == ["ctrl+1"], bas, r)
bas.clear(); r = I.route("3. sekmeye geç"); ok("3. sekme", bas == ["ctrl+3"], bas, r)
og = [dict(type="Hyperlink", name="Dumbledore asked calmly 12 saniye", rect=[300, 119, 588, 139]), dict(type="Hyperlink", name="Kısa 54 saniye", rect=[300, 500, 700, 540]),
      dict(type="Hyperlink", name="Uzun video 19 dakika", rect=[800, 500, 1200, 540]), dict(type="Button", name="Çal 3 dakika", rect=[300, 600, 400, 640])]
v = K.video_adaylari(og, [0, 0, 2560, 1400])
ok("çubuğun altındaki video seçilmez, uzun olan önce", [x[2] for x in v] == ["Uzun video 19 dakika", "Kısa 54 saniye"], v)
tik = []
def _t(x, y): tik.append((x, y)); on[1] = "Uzun video - YouTube - Google Chrome" if len(tik) == 2 else on[1]
K._ogeler, K._tikla = lambda: {"window": {"rect": [0, 0, 2560, 1400]}, "elements": og}, _t
for c in ("Bir tane video aç.", "Ekrandaki videolardan bir tane video aç.", "Hadi bir tane video aç artık."):
    tik.clear(); on[1] = "YouTube - Google Chrome"; r = I.route(c)
    ok(f"ajansız, açılmazsa sıradakine geçer: {c}", r and r.speak == "Açtım." and tik == [(1000, 520), (500, 520)], r, tik)
on[1] = "Ödev - Google Chrome"; tik.clear(); I.route("bir tane video aç"); ok("YouTube değilse tıklamaz", not tik, tik)
print("\nHATALI:", bad)
sys.exit(bool(bad))
