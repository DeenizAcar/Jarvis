"""Uygulama açma, kapatma, öne getirme (27 Ara): Jarvis sonucu görmeden "açtım" / "kapattım" demez. Masaüstü sahte.

    uv run --no-sync python tests/test_ackapa.py
"""
import os, sys, tempfile

os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

from jarvis.agent import apps, winio  # noqa: E402
from jarvis.modules import commands, geri  # noqa: E402
from jarvis.router import intents  # noqa: E402

bad = 0


def ok(ad, k, *ek):
    global bad
    bad += not k
    print("OK  " if k else "FAIL", ad, *(() if k else ek))


# ── Sahte masaüstü: zaman yalnız sleep ile ilerler ──
class Saat:
    t = 0.0

    def monotonic(self):
        return self.t

    def sleep(self, s):
        self.t += s

    def time(self):
        return self.t


saat = Saat()
apps.time = winio.time = saat
W: dict = {}  # hwnd → {ad, exe, gelir, kapanir, one}
kapan, ters = {}, []
geri.kaydet = lambda ad, cumle: ters.append(cumle)


def pencereler():
    return [(h, w["ad"], w["exe"]) for h, w in W.items() if w.get("gelir", 0) <= saat.t
            and not (h in kapan and w.get("kapanir") is not None and saat.t >= kapan[h] + w["kapanir"]) and saat.t < w.get("biter", 1e9)]


gercek_one = winio.bring_to_front
one = []
winio.bring_to_front = lambda h: (one.append(h), W[h].get("one", True))[1]
apps._windows = pencereler
apps.resolve = lambda s: ("google chrome", "id") if "chrome" in s else None
apps.display = lambda n: "Google Chrome"
apps._post_close = lambda h: kapan.setdefault(h, saat.t)
apps._close_targets = lambda s: ("Google Chrome", [h for h, _t, e in pencereler() if e == "chrome.exe"])
apps.os.startfile = lambda p: None
ac, kapat = apps.open_app.__wrapped__, apps.close_app.__wrapped__


def kur(**pen):
    W.clear(), kapan.clear(), ters.clear(), one.clear()
    saat.t = 0.0
    W.update({int(k[1:]): {"ad": "Yeni Sekme - Google Chrome", "exe": "chrome.exe", **v} for k, v in pen.items()})


# ── Açma ──
kur(p1={"gelir": 1.0})
r = ac("chrome"); ok("pencere gelir, öne çıkar", r.durum == "onde" and r.soz() == "Açtım: Google Chrome.", r)
kur(p1={"gelir": 1.0, "one": False})
r = ac("chrome"); ok("öne gelmezse söyler", r.durum == "arkada" and "arkada" in r.soz() and len(one) == 3, r, one)
kur()
r = ac("chrome"); ok("pencere hiç gelmezse açtım demez", r.durum == "yok" and not r.soz().startswith("Açtım"), r)
kur(p1={"gelir": 0.2, "biter": 0.5, "one": False}, p2={"gelir": 2.0})
r = ac("chrome"); ok("açılış resmi kapanınca asıl pencere beklenir", r.durum == "onde" and one[-1] == 2, r, one)
ok("bilinmeyen uygulama", ac("falanca") is None)

# ── Kapatma ──
kur(p1={"kapanir": 0.5})
r = kapat("chrome"); ok("kapandı", r == ("Google Chrome", 1, 0) and r.soz() == "Kapattım: Google Chrome." and ters == ["chrome aç"], r, ters)
ok("beklemeden döner", saat.t < 1, saat.t)
kur(p1={"kapanir": None})
r = kapat("chrome"); ok("kapanmayana kapattım demez, öne getirir", r.kalan == 1 and "kapatamadım" in r.soz() and one == [1] and not ters, r, one, ters)
kur(p1={"kapanir": 0.2}, p2={"kapanir": 0.2}, p3={"kapanir": None})
r = kapat("chrome"); ok("bir kısmı kaldı", r[1:] == (2, 1) and "2 Google Chrome" in r.soz() and "1 tanesini kapatamadım" in r.soz(), r, r.soz())
ok("ikinci kez kapan denmez", len(kapan) == 3)
kur()
ok("açık pencere yoksa None", kapat("chrome") is None)

# ── Yönlendiricinin cevabı ──
commands.find_game = lambda x: None
apps.count_windows = lambda s: ("Google Chrome", 1)
for durum, bekle in (("onde", "Google Chrome zaten açıktı, öne getirdim."), ("arkada", "Google Chrome zaten açıktı ama öne getiremedim.")):
    commands.bring_existing = lambda x, d=durum: apps.Acilis("Google Chrome", d)
    s = intents.route("chrome'u aç").speak; ok(f"açık uygulama, {durum}", s == bekle, s)
commands.bring_existing = lambda x: None
apps.open_app = lambda x, focus=True: apps.Acilis("Google Chrome", "yok")
s = intents.route("chrome'u aç").speak; ok("penceresi gelmeyen", s.startswith("Başlattım: Google Chrome ama"), s)
apps.close_app = lambda x: apps.Kapanis("Google Chrome", 0, 1)
s = intents.route("chrome'u kapat").speak; ok("kapanmayan", "kapatamadım" in s, s)
from jarvis.router import ek_gunluk  # noqa: E402
bulunan = []
gercek_match, intents._match = intents._match, lambda t: bulunan.append(t)
for d in ("onde", "arkada", "yok"):
    ek_gunluk._son_is = lambda d=d: ("uygulama", apps.Acilis("Google Chrome", d).soz())
    ek_gunluk._kapat("")
intents._match = gercek_match
ok('çıplak "kapat" her cümleden uygulamayı bulur', bulunan == ["google chrome kapat"] * 3, bulunan)


# ── Öne getirme (Windows çağrıları sahte) ──
class U:
    """on: öndeki pencere. yol: hangi yöntem işe yarıyor ("bag" | "alt" | "hic")."""
    def __init__(s, on=9, yol="bag", donmus=(), sahip=None, soru=None):
        s.on, s.yol, s.donmus, s.sahip, s.soru, s.bagli, s.alt, s.baglandi = on, yol, donmus, sahip or {}, soru, set(), False, 0

    IsWindow = lambda s, h: h != 404
    IsIconic = lambda s, h: False
    GetForegroundWindow = lambda s: s.on
    GetAncestor = lambda s, h, n: s.sahip.get(h, h)
    GetLastActivePopup = lambda s, h: s.soru or h
    IsHungAppWindow = lambda s, h: h in s.donmus
    GetWindowThreadProcessId = lambda s, h, _: h * 1000003
    BringWindowToTop = lambda s, h: True

    def AttachThreadInput(s, a, b, ac):
        s.baglandi += ac
        (s.bagli.add if ac else s.bagli.discard)(b)
        return True

    def SetForegroundWindow(s, h):
        if s.yol == "bag" and s.bagli or s.yol == "alt" and s.alt:
            s.on = h
        return True


def dene(**k):
    u = winio.user32 = U(**k)
    winio._send = lambda *a: setattr(u, "alt", True)
    return gercek_one(5), u


r, u = dene(on=5); ok("zaten önde: hiçbir şeye basmaz", r and not u.alt and not u.baglandi)
r, u = dene(); ok("bağlanarak öne gelir, Alt'a basmaz, bağı çözer", r and not u.alt and not u.bagli, u.__dict__)
r, u = dene(yol="alt"); ok("olmazsa Alt yolu", r and u.alt and not u.bagli)
r, u = dene(yol="hic"); ok("gelmediyse False", r is False and not u.bagli)
r, u = dene(yol="alt", donmus=(9,)); ok("donmuş pencereye bağlanmaz", r and not u.baglandi)
r, u = dene(soru=6, sahip={6: 5}); ok("soru penceresi öne gelir, önde sayılır", r and u.on == 6)
ok("kapanmış pencere", gercek_one(404) is False)

print("\nHATALI:", bad)
os._exit(1 if bad else 0)
