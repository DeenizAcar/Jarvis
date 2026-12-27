"""Kulak (sürekli dinleme, Tab), Tab tuşu mantığı, kart.   uv run python tests/test_kulak.py"""
import os, sys, tempfile, time
os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")
from jarvis.storage import db  # noqa: E402
if hasattr(db, "init_db"):
    db.init_db()
import numpy as np  # noqa: E402
from jarvis.modules import kure, tus, ultron  # noqa: E402
from jarvis.voice import kulak as K  # noqa: E402
bad = 0
def bak(ad, ok, ek=""):
    global bad
    bad += not ok
    print("OK  " if ok else "FAIL", ad, "" if ok else ek)
giden = []
kure._yolla = lambda **k: giden.append(k)
komut, metin = [], [""]
okunan = []
K.ses.soyle = lambda m, kart=None: okunan.append(m)
def yeni():
    komut.clear(); okunan.clear(); giden.clear()
    k = K.Kulak(lambda c: komut.append(c) or ("cevap", "**cevap**"), lambda b: (metin[0], True))
    return k
rg = np.random.default_rng(1)
def ver(k, sn, gen):
    for _ in range(int(sn * 16000 / 1024)):
        k.besle((rg.normal(0, gen, 1024)).astype(np.float32))
def bekle(k):
    t = time.time()
    while k.is_.unfinished_tasks and time.time() - t < 20: time.sleep(0.02)

k = yeni(); metin[0] = "Jarvis, saat kaç?"
ver(k, 3, 0.0008); ver(k, 1.2, 0.03); ver(k, 1, 0.0008); bekle(k)
bak("adla başlayan cümle çalışır", komut == ["Jarvis, saat kaç?"], komut)
bak("cevap okunur, kart gösterilir", okunan == ["cevap"] and any(g.get("kart", {}).get("ben") == "cevap" for g in giden))
metin[0] = "peki yarın nasıl"
ver(k, 1.2, 0.03); ver(k, 1, 0.0008); bekle(k)
bak("cevaptan sonra 8 sn adsız da dinler", komut[-1] == "peki yarın nasıl", komut)
k = yeni(); metin[0] = "Jarvis, saat kaç?"; cagri = []; eski_yaz = k.yaz
k.yaz = lambda w: cagri.append(len(w)) or eski_yaz(w)
ver(k, 3, 0.0008); ver(k, 1.2, 0.03); ver(k, 0.5, 0.0008); time.sleep(0.1)
bak("cümle biterken yazıya çevirme başlar, komut daha çalışmaz", len(cagri) == 1 and not komut, (cagri, komut))
ver(k, 0.6, 0.03); ver(k, 1, 0.0008); bekle(k)
bak("konuşma sürerse eksik çeviri atılır, tamamı kullanılır", len(cagri) == 2 and cagri[1] > cagri[0] and len(komut) == 1, (cagri, komut))
k = yeni(); metin[0] = "Ultron ışığı aç"
ver(k, 3, 0.0008); ver(k, 1.2, 0.03); ver(k, 1, 0.0008); bekle(k)
bak("Ultron adı komutta kalır", komut == ["Ultron, ışığı aç"], komut)
k = yeni(); metin[0] = "anne yemek hazır mı"
ver(k, 3, 0.0008); ver(k, 1.2, 0.03); ver(k, 1, 0.0008); bekle(k)
bak("adsız konuşma atılır, kart çıkmaz", komut == [] and not giden, giden[:2])
cagri = []
k = yeni(); k.yaz = lambda b: cagri.append(1) or ("", True)
ver(k, 4, 0.0008); ver(k, 60, 0.004); bekle(k)
bak("sürekli gürültü Whisper'ı doldurmaz", len(cagri) <= 2, len(cagri))
k = yeni(); metin[0] = "Jarvis saat kaç"; k.hud_son = time.monotonic()
ver(k, 3, 0.0008); ver(k, 1.2, 0.03); ver(k, 1, 0.0008); bekle(k)
bak("HUD dinlerken kulak susar", komut == [])
K.acik(False); k = yeni()
ver(k, 3, 0.0008); ver(k, 1.2, 0.03); ver(k, 1, 0.0008); bekle(k)
bak("dinleme kapalıyken duymaz", komut == [])
metin[0] = "ışığı kapat"; k.tab_bas(); ver(k, 1, 0.02); time.sleep(0.3); k.tab_birak(); bekle(k)
bak("Tab: adsız ve kapalıyken de çalışır", komut == ["ışığı kapat"], komut)
bak("Tab: HUD aynı cümleyi almaz", k.tabda())
k = yeni(); k.tab_bas(); ver(k, 1, 0.02); time.sleep(0.3); k.tab_birak(True); bekle(k)
bak("Tab + Esc vazgeçer", komut == [] and giden[-1]["kart"]["sure"] == 0)
K.acik(True)
k = yeni(); metin[0] = "Sus artık"; K.ses.metin = "Bugün hava çok güzel"; K.ses.dur.clear()
bak("konuşurken sus", k.isle(np.zeros(16000), "kes", "Bugün hava çok güzel") == "dur" and K.ses.dur.is_set() and komut == [])
metin[0] = "hava çok"; K.ses.dur.clear()
bak("kendi yankısı kesmez", k.isle(np.zeros(16000), "kes", "Bugün hava çok güzel") is None and not K.ses.dur.is_set())
K.ses.metin = ""

# ── "Dur" konuşmanın bitmesini beklemez (25 Ara) ──
import threading  # noqa: E402
from jarvis.modules import kisayol  # noqa: E402
from jarvis.voice import wake  # noqa: E402
UZUN = "Memeliler yavrularını sütle besler dört odacıklı kalpleri vardır"
def konusma(m, kart=None):  # gerçek Ses.soyle gibi: işçiyi kesilene kadar tutar
    okunan.append(m); K.ses.dur.clear(); K.ses.metin = m; K.ses.dur.wait(4); K.ses.metin = ""
_soyle, K.ses.soyle = K.ses.soyle, konusma
def akis(k, sn, gen):
    for _ in range(int(sn * 16000 / 1024)):
        k.besle(rg.normal(0, gen, 1024).astype(np.float32)); time.sleep(0.012)
        if K.ses.dur.is_set(): return True
    return False
k = yeni(); k.cevapla = lambda c: (UZUN, UZUN); metin[0] = "Jarvis, memelileri anlat"
ver(k, 3, 0.0008); ver(k, 1.2, 0.03); ver(k, 1, 0.0008); t = time.time()
while not K.ses.metin and time.time() - t < 3: time.sleep(0.01)
metin[0] = "Dur."; K.ses.dur.clear()
bak("konuşurken dur: işçi meşgulken ve ses sürerken de keser", akis(k, 0.4, 0.0008) or akis(k, 5, 0.05))
bekle(k); K.ses.metin = UZUN; K.ses.dur.clear()
k = yeni(); metin[0] = "yavrularını sütle besler"
bak("kendi yankısı kesmez (akış)", not akis(k, 4, 0.03))
k = yeni(); k.yaz_dur = lambda w: ("Tamam, dur.", False); metin[0] = "yavrularını sütle"
bak("ipucusuz dinleme doğrulamazsa kesmez", not akis(k, 0.5, 0.0008) and not akis(k, 3, 0.03))
K.ses.metin = ""; K.ses.soyle = _soyle
k = yeni(); k.cevapla = lambda c: (time.sleep(1.2), ("uzun cevap", "uzun cevap"))[1]; metin[0] = "Jarvis, bana memelileri anlat"
ver(k, 3, 0.0008); ver(k, 1.2, 0.03); ver(k, 1, 0.0008); t = time.time()
while not k.mesgul and time.time() - t < 3: time.sleep(0.01)
metin[0] = "dur"; K.ses.dur.clear(); akis(k, 5, 0.05); bekle(k)
bak("düşünürken dur: gelen cevap okunmaz", okunan == [], okunan)
kisayol._kay["acik"] = True
bak("kaydırırken çıplak dur, süre geçse de", wake.addressed("Dur.")[0] and wake.takip("dur artık", False)[0])
kisayol._kay["acik"] = False
bak("iş yokken odadaki dur alınmaz", not wake.addressed("Dur.")[0])
bak("'Durum' sözünün yarısı dur değildir", not wake.yankida_dur("açık dur", "Ultron tam ekran açık. Durum düşünüyorum"))
bak("yankı + dur", wake.yankida_dur("sütle besler dur", UZUN) and not wake.yankida_dur("sütle besler kedi", UZUN))

# ── Deneme kaydı: yalnız Deniz açınca ──
from jarvis.router import intents as I  # noqa: E402
from jarvis.voice import deneme, gorusme  # noqa: E402
k = yeni(); metin[0] = "anne yemek hazır mı"
def konus(): ver(k, 3, 0.0008); ver(k, 1.2, 0.03); ver(k, 1, 0.0008); bekle(k)
konus(); bak("kapalıyken hiçbir şey yazılmaz", deneme.var() == 0)
I._ctx.set({"phone": False, "model": True, "text": ""})
bak("Claude kaydı başlatamaz", (I.tek_komut("deneme kaydını başlat"), deneme.acik())[1] is False)
r = I.route("Jarvis, deneme kaydını başlat"); bak("Deniz başlatır", r and r.intent == "deneme" and deneme.acik(), r)
konus(); s = (deneme.klasor() / "kayit.jsonl").read_text("utf-8") if deneme.var() else ""
bak("işlenmeyen söz de sebebiyle yazılır", deneme.var() == 1 and "anne yemek" in s and '"kabul": false' in s, s)
_g, gorusme.var = gorusme.var, lambda: True; deneme.yaz(b"x"); gorusme.var = _g
bak("görüşmede yazılmaz", deneme.var() == 1)
from datetime import datetime, timedelta  # noqa: E402
deneme.eskiyi_sil(datetime.now() + timedelta(days=9)); bak("bir haftada silinir", deneme.var() == 0 and not (deneme.klasor() / "kayit.jsonl").read_text("utf-8"))
r = I.route("deneme kaydını bitir"); bak("biter", not deneme.acik() and "bitirdim" in r.speak, r)
deneme.baslat(); konus(); r = I.route("deneme kayıtlarını sil"); n = deneme.var(); I.route("evet")
bak("silmeden önce sorar", "sileyim mi" in r.speak and n >= 1 and deneme.var() == 0, (r, n))

# ── Mikrofon seçimi ──
def dene(rmsler, sure, s=None, t=100.0):
    s = s or K.Secici(lambda: len(rmsler) - 1); s.acildi(t); gecis = []
    son = t + sure
    while t < son:
        t += 0.064
        if s.kare(rmsler[s.no + 1], t): gecis.append(s.no); s.acildi(t)
    return s, gecis, t
s, g, t = dene([1e-5, 1e-5, 0.001], 60); bak("kapalı kulaklık → öbür mikrofon", s.no == 1 and g == [0, 1], g)
s, g, t = dene([0.001, 1e-5, 0.001], 60); bak("varsayılan çalışıyorsa değişmez", g == [], g)
s, g, t = dene([1e-5, 1e-5, 3e-5], 200); bak("hepsi sessizse dönüp durmaz", s.no == 1 and len(g) <= 3, g)
s, g, t = dene([0.001, 0.001, 0.001], 400, (lambda s: (setattr(s, "no", 1), s)[1])(K.Secici(lambda: 2))); bak("5 dk sonra varsayılana döner", g == [-1], g)

# ── Yedekteyken varsayılan uyanırsa (27 Ara: sessiz odada boğuk mikrofona geçip orada kaldı) ──
import numpy as np
_k = lambda g: np.full(K.KARE, g, np.float32)
n = K.Nobetci(); bak("varsayılan sessizken yedekte kalır", all(n.kare(_k(0.0)) is None for _ in range(100)) and len(n.on) == n.SAKLA)
bak("tek tıkırtı döndürmez", n.kare(_k(0.03)) is None and n.kare(_k(0.0)) is None)
r = [n.kare(_k(0.03)) for _ in range(2)]; bak("ses verince sözün başıyla döner", r[0] is None and len(r[1]) == n.SAKLA, [x and len(x) for x in r])


class _SahteMik:
    """0-1: tam sıfır, varsayılan "söz" verilince konuşur; 1 her zaman gürültülü."""
    acik, soz = [], []

    def ac(self, no=-1): self.no = no; _SahteMik.acik.append(no); return self
    def kareler(self):
        if self.no == -1: return [_SahteMik.soz.pop(0)] if _SahteMik.soz else [_k(0.0)]
        return [_k(0.0002 if self.no else 0.0)]
    def kapat(self): _SahteMik.acik.remove(self.no)


class _Bitti(BaseException): ...


eski = K.Mikrofon, K.ctypes, K.time.sleep
saat, adim = [1000.0], [0]
def _uyu(sn):
    adim[0] += 1
    if adim[0] == 400: _SahteMik.soz[:] = [_k(0.0)] * 2 + [_k(0.03)] * 20 + [_k(0.0)] * 20
    if adim[0] > 470: raise _Bitti
from types import SimpleNamespace as _NS
k = yeni(); metin[0] = "Jarvis, saat kaç?"; n0 = len(komut); K.acik(True)
gordu = []; asil_besle = k.besle; k.besle = lambda f: (gordu.append((k.aygit, float(f.max()))), asil_besle(f))
zaman = K.time
K.Mikrofon, K.ctypes = _SahteMik, _NS(WinDLL=lambda _: _NS(waveInGetNumDevs=lambda: 2))
K.time = _NS(monotonic=lambda: 1000 + zaman.monotonic() * 0 + adim[0] * 0.064, sleep=_uyu)
try: k.calis()
except _Bitti: pass
finally: K.Mikrofon, K.ctypes, K.time = eski[0], eski[1], zaman
bak("sessiz odada yedeğe geçmişti", any(a == 1 for a, _ in gordu), {a for a, _ in gordu})
sozlu = [a for a, g in gordu if g > 0.02]
bak("sözün tamamı varsayılandan alındı", len(sozlu) == 20 and set(sozlu) == {-1}, sozlu)
bak("yalnız varsayılan açık kaldı", _SahteMik.acik == [-1], _SahteMik.acik)

# ── Tab tuşu ──
def tab(**k):
    o, g = [], []
    return tus.TabBas(o.append, gonder=lambda x: g.append(x), basili=lambda v: v in k.get("bas", ()), engel=lambda: k.get("engel", False)), o, g
T, S = tus.TAB, 0.32
b, o, g = tab(); r = [b.tus(T, True, False), b.tus(T, False, False)]
bak("kısa Tab aynen gider", r == [True, True] and g == [[(T, True), (T, False)]] and o == [])
b, o, g = tab(); b.tus(T, True, False); b.tus(T, True, False); time.sleep(S); b.tus(T, True, False); b.tus(T, False, False)
bak("basılı Tab konuşma, yazıya gitmez", o == [1, 0] and g == [], (o, g))
b, o, g = tab(); b.tus(T, True, False); r = b.tus(0x41, True, False); b.tus(T, False, False); time.sleep(S)
bak("hızlı yazışta sıra korunur", r and g == [[(T, True), (T, False), (0x41, True)]] and o == [] and b.durum == "")
b, o, g = tab(); r = b.tus(T, True, True)
bak("Alt+Tab'a karışmaz", r is False and b.durum == "")
b, o, g = tab(bas=(0x10,)); bak("Shift+Tab'a karışmaz", b.tus(T, True, False) is False)
b, o, g = tab(engel=True); bak("tam ekranda karışmaz", b.tus(T, True, False) is False and b.tus(T, False, False) is False)
b, o, g = tab(); b.tus(T, True, False); time.sleep(S); r = b.tus(tus.ESC, True, False); b.tus(T, False, False)
bak("Esc vazgeçirir", r and o == [1, -1] and b.durum == "")
bak("boşta başka tuşa karışmaz", b.tus(0x41, True, False) is False)

# ── Ayar ──
bak("küre varsayılan açık", kure.ayar()["acik"] and kure.ayar()["yer"] == "alt")
db.kv_set("kure", '{"acik": false, "gorunum": "insansi"}')
bak("eski gizli ayarı bir kez açılır", kure.ayar()["acik"] and kure.ayar()["gorunum"] == "insansi")
kure._kaydet(acik=False); bak("yeni gizleme kalıcı", not kure.ayar()["acik"])
from jarvis.router.intents import route as R
kure.baslat = lambda: True
bak("küreyi üste al", R("küreyi üst ortaya al").speak == "Üst ortadayım." and kure.ayar()["yer"] == "ust")
bak("dinlemeyi kapat", R("sürekli dinlemeyi kapat").intent == "dinleme" and not K.acik())
R("hep dinle"); bak("hep dinle", K.acik())
K.acik(False); k = yeni(); metin[0] = "Jarvis, saat kaç?"
k.istek(True, "yeni"); k.hud(1, "yeni")
ver(k, 3, 0.0008); ver(k, 1.2, 0.03); ver(k, 1, 0.0008); bekle(k)
bak("ayar kapalıyken HUD isterse dinler", len(komut) == 1 and k.saglikli(), komut)
k.hud(1, "eski"); bak("eski HUD dinliyorsa ona yer verir", k.hud_dinliyor()); k.hud_son = -1e9
k.istek(True, "ikinci"); k.istek(False, "yeni"); bak("biri kapatsa da öbür HUD için dinler", k.dinlemeli())
k.istek(False, "ikinci")
ver(k, 1.2, 0.03); ver(k, 1, 0.0008); bekle(k)
bak("HUD kapanınca susar", len(komut) == 1 and not k.saglikli(), komut)
K.acik(True)
print("HATALI:", bad)
sys.stdout.flush(); os._exit(bool(bad))
