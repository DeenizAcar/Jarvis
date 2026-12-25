"""Güzellik turu (26 Ara): canlı yazı, okunan sözün yeri, görev adımları, küre kartı, gösteri. Ses, pencere, ağ yok.   uv run python tests/test_gosteri.py"""
import ctypes, os, sys, tempfile, threading, time
from pathlib import Path

os.environ["JARVIS_DATA_DIR"], os.environ["JARVIS_NO_SCHEDULER"] = tempfile.mkdtemp(), "1"
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "olcum"))
import harness as H  # noqa: E402,F401
import numpy as np  # noqa: E402
from jarvis.agent import core  # noqa: E402
from jarvis.modules import gosteri as G, kure, ultron  # noqa: E402
from jarvis.router import intents as I  # noqa: E402
from jarvis.storage import db  # noqa: E402
from jarvis.voice import kulak as K, wake  # noqa: E402

bad = 0


def ok(ad, k, *ek):
    global bad
    bad += not k
    print("OK  " if k else "FAIL", ad, *(() if k else ek))


giden = []
kure._yolla = lambda **k: giden.append(k)
rg = np.random.default_rng(1)


def ver(k, sn, gen, bekle=0.004):
    for _ in range(int(sn * 16000 / 1024)):
        k.besle(rg.normal(0, gen, 1024).astype(np.float32))
        time.sleep(bekle)


# ── Canlı yazı ──
K.CANLI = 0.02
gorulen = []
eski_canli = kure.canli
kure.canli = lambda m: gorulen.append(m) or eski_canli(m)


def dinle(kaba, son, takip=0.0):
    gorulen.clear(); giden.clear(); komut = []
    k = K.Kulak(lambda c: komut.append(c) or ("", ""), lambda b: (son, True))
    sayac = []
    k.yaz_canli = lambda b: sayac.append(1) or kaba
    ver(k, 3, 0.0008, 0)
    if takip:
        k.takip_son = time.monotonic() + takip
    ver(k, 2.5, 0.03); ver(k, 1, 0.0008); k.is_.join(); time.sleep(0.05)
    return k, komut, len(sayac)


k, komut, _ = dinle("Jarvis, ışığı", "Jarvis, ışığı aç.")
ok("adımla başlayan söz daha bitmeden ekranda", "Jarvis, ışığı" in gorulen and komut, gorulen, komut)
ok("küre dinlediğini gösterir", {"durum": "listening"} in giden)
k, komut, n = dinle("anne yemek hazır mı", "anne yemek hazır mı")
ok("bana söylenmeyen söz ekrana hiç çıkmaz", not gorulen and not giden and not komut and kure.son["yazi"] == "", gorulen, giden)
ok("ve boşuna çevrilmez", n <= 2, n)
k, komut, _ = dinle("Jarvis, ışığı", "yok bir şey")
ok("komuta dönmeyen canlı yazı silinir", gorulen[-1] == "" and kure.son["yazi"] == "" and kure.son["durum"] == "idle" and not komut, gorulen)
k, komut, _ = dinle("peki yarın nasıl", "peki yarın nasıl", takip=K.TAKIP)
ok("takip süresinde adsız söz de canlı", "peki yarın nasıl" in gorulen, gorulen)
gorulen.clear()
k = K.Kulak(lambda c: ("", ""), lambda b: ("ışığı kapat", True)); k.yaz_canli = lambda b: "ışığı ka"
k.tab_bas(); ver(k, 1.5, 0.03); k.tab_birak(); k.is_.join()
ok("Tab basılıyken adsız da canlı", "ışığı ka" in gorulen, gorulen)
kure.kart(sen="x", ben="y")
ok("cevap gelince canlı yazı biter", kure.son["yazi"] == "")
from jarvis.api import app as A  # noqa: E402
d = A.api_kulak(1, "t", db.Device(id=None, name="PC", token_hash=""))
ok("/api/kulak: canlı = kulak sağlığı, yazı ayrı alan", isinstance(d["canli"], bool) and d["yazi"] == "" and {"okunan", "gorev", "sahne"} <= set(d), d)

# ── Okunan sözün yeri ──
kure.kart(ben="Birinci cümle burada. İkinci cümle de burada.")
kure.okunan("Birinci cümle burada. İkinci cümle de burada.", 22, 23, 2.0)
o = kure.anlik()["okunan"]
ok("aynı metinde harfi harfine", (o["a"], o["b"]) == (22, 45) and o["gecen"] < 0.5, o)
kure.kart(ben="25 °C")
kure.okunan("yirmi beş derece", 0, 16, 2.0)
ok("ekran metni farklıysa oranla", kure.anlik()["okunan"]["b"] == 5, kure.anlik()["okunan"])
kure.okunan("", 0, 0, 0)
ok("bitince yok", kure.anlik()["okunan"] is None)

# ── Görev adımları ──
r = core.Run(id="t", task="deneme")
for act, t in [({"action": "open_url", "text": "https://www.example.com/"}, None), ({"action": "click"}, {"name": "Abone ol"}), ({"action": "wait"}, None),
               ({"action": "type", "text": "kedi\nköpek"}, None), ({"action": "scroll"}, None), ({"action": "key", "keys": "ctrl+t"}, None)]:
    core._adim(r, act, t)
ok("adımlar okunur dille", r.adimlar == ["Açtım: example.com", "Tıkladım: Abone ol", "Yazdım: kedi köpek", "Kaydırdım", "Bastım: ctrl+t"], r.adimlar)
serit = []
ov = __import__("types").SimpleNamespace(status=serit.append)
core._simdi(r, ov, "Bakıyorum")
g = kure.son["gorev"]
ok("son üç adım + şimdiki", g["adimlar"] == r.adimlar[-3:] and g["simdi"] == "Bakıyorum" and g["sayi"] == 5, g)
ok("küre görünmüyorsa şerit", serit == ["Bakıyorum"])
kure.gorunur = lambda: True
core._simdi(r, ov, "Yine")
ok("küre görünüyorsa şerit susar", len(serit) == 1)
kure.gorev("")
ok("görev bitince kapanır", kure.son["gorev"] is None and giden[-1] == {"gorev": None})

from jarvis.modules.kart import Kart  # noqa: E402
kc, en, boy = Kart(1.0), 372, 330
bits = ctypes.create_string_buffer(en * boy * 4)
gv = {"adimlar": r.adimlar[-3:], "simdi": "Doğru günü buluyorum", "ornek": False}
bos = kc.ciz(bits, en, boy, "Jarvis", "", "Başlıyorum.", (70, 160, 255))
dolu = kc.ciz(bits, en, boy, "Jarvis", "", "Başlıyorum.", (70, 160, 255), False, gv)
uzun = kc.ciz(bits, en, boy, "Jarvis", "soru " * 20, "çok uzun bir cevap " * 60, (70, 160, 255), False, gv)
ok("kart adımlarla büyür, sığmazsa taşmaz", bos < dolu < boy and uzun <= boy, (bos, dolu, uzun))

# ── Gösteri ──
for c in ("kendini göster", "bize kendini göster", "arkadaşıma kendini göster", "kendini tanıt", "gösteri yap", "arkadaşlarıma kendini tanıtır mısın", "hadi kendini göster"):
    x = I.route(c)
    ok(f"kalıp: {c}", x and x.intent == "gosteri" and x.speak == "Memnuniyetle.", x)
for c in ("kendini göster diyor", "ekranı göster", "bana kendini anlat", "gösteriyi iptal et", "o kendini göstermedi", "tanıtım videosu aç"):
    x = I.route(c)
    ok(f"kalıp değil: {c}", not x or x.intent != "gosteri", x)

soylenen, sahneler, gorevler = [], [], []
eski_sahne, eski_gorev = kure.sahne, kure.gorev
kure.sahne = lambda m, r=None: sahneler.append((m, r)) or eski_sahne(m, r)
kure.gorev = lambda ad, *a, **k: gorevler.append((ad, *a)) or eski_gorev(ad, *a, **k)
G._hazirla = lambda: None
G._bekle = lambda sn: (_ for _ in ()).throw(G._Bitti) if G._dur.wait(sn / 200) else None
K.ses.soyle = lambda m, kart=None, kalin=None: soylenen.append((m, kalin))
K.ses.dur.clear(); G._dur.clear()
once = (ultron.aktif(), ultron.renk())
G._calis()
ok("bütün sözler sırasıyla, yalnız Ultron'unki kalın", soylenen == G.SOZLER, soylenen)
ok("sonunda renk ve kılık geri gelir", sahneler[-1] == (None, None) and kure.son["sahne"] is None and any(m == "ultron" for m, _ in sahneler) and kure.son["gorev"] is None)
ok("gerçek mod ve renk ayarı hiç değişmez", (ultron.aktif(), ultron.renk()) == once)
soylenen.clear(); G._dur.clear()


def kes(m, kart=None, kalin=None):
    soylenen.append(m)
    if len(soylenen) == 3:
        K.ses.dur.set()


K.ses.soyle = kes
G._calis()
ok("araya girilince orada biter", len(soylenen) == 3 and kure.son["sahne"] is None and kure.son["gorev"] is None, soylenen)
K.ses.dur.clear(); G._dur.clear()
G._is = threading.Thread(target=lambda: G._dur.wait(5), daemon=True); G._is.start()
ok("sürerken adsız dur geçer", wake.durdurulacak() and G.basla().startswith("Zaten"))
x = I.route("dur")
G._is.join(2)
ok("dur gösteriyi bitirir", x.intent == "gosteri" and not G.suruyor(), x)
print("HATALI:", bad)
sys.exit(bool(bad))
