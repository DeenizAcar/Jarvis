"""25 Ara akşamı, Deniz'in denemesinden: adsız devam cümlesi, görüşme algısı, okunuş, Ultron'da onay yok, doğru etkinliği silme.

    uv run python tests/test_rapor25b.py
"""
import json, os, sys, tempfile, time
from datetime import datetime, timedelta

os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

from jarvis.agent import core, gemini  # noqa: E402
from jarvis.modules import calendar as cal, pc, takvim_sil as ts, ultron  # noqa: E402
from jarvis.router import intents, pending  # noqa: E402
from jarvis.storage.db import Message, session  # noqa: E402
from jarvis.voice import gorusme, wake  # noqa: E402
from jarvis.voice.speech_text import for_speech  # noqa: E402

bad = 0


def ok(ad, k, *ek):
    global bad
    if not k:
        bad += 1
    print("ok  " if k else "FAIL", ad, *(() if k else ek))


# ── Bana mı söylendi? ──
konusan = ""
gorusme.kullanan = lambda simdi=None: konusan
for c, yeni, bek in [
    ("Kapatır mısın?", False, True), ("sesi kıs", False, True), ("müziği durdur", False, True), ("kapat", False, True),
    ("ışığı da açar mısın", False, True), ("GitHub Desktop'ı kapatır mısın", False, True),
    ("ben de öyle düşündüm kanka", False, False), ("yarın gelir misin", False, False), ("sen onu ister misin", False, False),
    ("tamam görüşürüz", False, False), ("evet", False, False), ("evet", True, True), ("bugün hava güzelmiş", True, True), ("hmm", True, False),
]:
    ok(f"takip {'yeni' if yeni else 'geç'}: {c}", wake.takip(c, yeni)[0] == bek)
wake.takip("kapatır mısın", False)
ok("adsız işareti", wake.adsiz("Kapatır mısın?") and not wake.adsiz("saat kaç"))
ok("konuşurken kapatır mısın", wake.kes("Kapatır mısın?", "GitHub Desktop'ı açtım.", True) == (True, "Kapatır mısın?"))
ok("konuşurken emin değilse hayır", not wake.kes("Kapatır mısın?", "GitHub Desktop'ı açtım.", False)[0])
ok("kendi yankısı komut değil", not wake.kes("müziği durdur", "İstersen müziği durdur diyebilirsin.", True)[0])
konusan = "Discord"
ok("görüşmede adsız yok", not wake.takip("kapatır mısın", True)[0] and not wake.takip("sesi kıs", False)[0])
ok("görüşmede başta ad var", wake.addressed("Jarvis sesi kıs") == (True, "sesi kıs"))
ok("görüşmede sonda ad yok", not wake.addressed("bunu yapan da Jarvis")[0])
ok("görüşmede kes yok", not wake.kes("kapatır mısın", "Açtım.", True)[0])
konusan = ""

# ── Okunuş ──
for g, bek in [("Durdurmak için Esc'e bas", "eskeyp"), ("Ödevin IEULearn'de", "İ E Ü lörn"), ("IEU Learn'e bak", "İ E Ü lörn"),
               ("Unit 12 speaking", "yunit"), ("ING 101", "İngilizce"), ("BTK sitesi", "be te ke"), ("MBPX açık", "me be pe iks")]:
    ok(f"okunuş: {g}", bek in for_speech(g), for_speech(g))
for g in ("GitHub Desktop'ı açtım", "PDF hazır", "ing alt tarafta"):
    ok(f"okunuş dokunmaz: {g}", for_speech(g) == g, for_speech(g))
r = intents.route("learn kelimesini börn diye oku")
ok("okunuş öğretilir", r and "börn" in for_speech("Learn açık"), r)
intents.route("learn okunuşunu unut")
ok("okunuş unutulur", "lörn" in for_speech("Learn açık"))

# ── Takvimden silme ──
gun = datetime.now().replace(hour=10, minute=0, second=0, microsecond=0) + timedelta(days=2)
ms = lambda d: int(d.timestamp() * 1000)  # noqa: E731


def takvim(*v):
    cal.store([{"title": t, "begin": ms(gun + timedelta(days=g)), "end": ms(gun + timedelta(days=g, hours=1)), "id": i, "repeats": tek}
               for i, t, g, tek in v], None, None)


hepsi = [(1, "ING 101 Unit 12 testleri", 0, False), (2, "Unit 13 ve 14 testleri ING 101", 1, False), (3, "Final: ING 101 İngilizce I", 5, False),
         (4, "Diş hekimi", 1, False), (5, "Spor", 2, True)]
takvim(*hepsi)
ids = lambda s: sorted(e.id for e in ts.bul(s))  # noqa: E731
ok("İngilizce testleri finali kapsamaz", ids("o ingilizce testlerini") == [1, 2], ids("o ingilizce testlerini"))
ok("yalnız İngilizce de finale dokunmaz", 3 not in ids("ingilizce etkinliklerini"))
ok("final adıyla", ids("ingilizce finalini") == [3], ids("ingilizce finalini"))
ok("diş hekimi", ids("diş hekimi randevusunu") == [4], ids("diş hekimi randevusunu"))
ok("unit 12", ids("unit 12 testlerini") == [1], ids("unit 12 testlerini"))
ok("belirsiz söz hiçbir şey seçmez", ids("etkinliği") == [] and ids("şunu") == [])
yollanan = []


def telefon(veri):
    yollanan.append(veri)
    if veri["action"] == "calendar_delete":
        s = {int(x) for x in veri["ids"].split(",")}
        time.sleep(0.01)
        takvim(*[e for e in hepsi if e[0] not in s])


ts._yolla = telefon
r = intents.route("takvimden diş hekimini siler misin")
ok("Jarvis önce sorar", not yollanan and "sileyim mi" in r.speak, r)
r = intents.route("evet")
ok("evet deyince siler", yollanan == [{"action": "calendar_delete", "ids": "4"}] and "sildim" in r.speak, r, yollanan)
takvim(*hepsi)
aktif0, ultron.aktif = ultron.aktif, lambda *a, **k: True
yollanan.clear()
r = intents.route("takvimden o ingilizce testlerini siler misin")
ok("Ultron sormadan siler, finale dokunmaz", yollanan and yollanan[0]["ids"] == "1,2", r, yollanan)
takvim(*hepsi)
yollanan.clear()
r = intents.route("takvimden ingilizce testlerini sil", from_model=True)
ok("Claude çevirse de Ultron sormaz", bool(yollanan) and not pending.peek(), r)
yollanan.clear()
r = intents.route("takvimden sporu sil")
ok("tekrarlayana dokunmaz", not yollanan and "tekrarlayan" in r.speak, r)
r = intents.route("takvimden pikniği sil")
ok("bulunamazsa silmez", not yollanan and "bulamadım" in r.speak, r)
ultron.aktif = aktif0

# ── Az önce açılanı kapat ──
eski, giden = intents._match, []
with session() as s:
    s.add(Message(role="jarvis", text="Açtım: GitHub Desktop.", source="router", intent="uygulama"))
    s.commit()
from jarvis.router import ek_gunluk  # noqa: E402

intents._match = lambda t: giden.append(t)
ek_gunluk._kapat("kapat")
ok("kapat = az önce açılan", giden == ["github desktop kapat"], giden)
intents._match = eski

# ── Spotify'ın kendi sesi ──
ses, sesler = pc.uygulama_sesi, []
pc.uygulama_sesi = lambda exe, yuzde=None, fark=0: sesler.append((yuzde, fark)) or 70
for c, bek in [("Spotify ses seviyesine yüzde yirmi arttırır mısın", (None, 20)), ("müziğin sesini yüzde 30 kıs", (None, -30)),
               ("spotify sesini yüzde 40 yap", (40, 0)), ("müziğin sesini kıs", (None, -15))]:
    sesler.clear()
    intents.route(c)
    ok(f"ses: {c}", sesler == [bek], sesler)
pc.uygulama_sesi = ses

# ── Silme denetimi (ajan) ──
run = core.Run(id="t", task="takvimden ingilizce testini sil") if hasattr(core, "Run") else None
cevap = {"ne": "Final: ING 101", "istenen": False}
g0, gemini.generate = gemini.generate, lambda *a, **k: (cevap, "m")
sil = {"action": "click", "element": 3, "thought": "siliyorum"}
ok("yanlış etkinlik silinmez", "Final" in (core._silme_denetimi(run, sil, {"name": "Etkinliği sil"}, b"", ["m"]) or ""))
ok("Delete tuşu da denetlenir", core._silme_denetimi(run, {"action": "key", "keys": "delete"}, None, b"", ["m"]) is not None)
cevap = {"ne": "ING 101 testleri", "istenen": True}
ok("doğruysa geçer", core._silme_denetimi(run, sil, {"name": "Etkinliği sil"}, b"", ["m"]) is None)
ok("silmeyen adım denetlenmez", not core._silme_mi({"action": "click", "thought": "aç"}, {"name": "Kapat"}))
gemini.generate = g0

# ── Sayfa yeni açılınca tahminî yere basmaz ──
class Ui:
    def __init__(self, n):
        self.n = n

    def snapshot(self):
        return {"elements": [{}] * self.n}


az, tik = {"window": {"process": "chrome"}, "elements": [{}] * 20}, {"action": "click", "x": 395, "y": 591}
ok("liste yeni doldu: yeniden bak", core._liste_gec_doldu(tik, None, az, Ui(200)))
ok("liste aynı: bas", not core._liste_gec_doldu(tik, None, az, Ui(22)))
ok("öğeyle tıklama etkilenmez", not core._liste_gec_doldu(tik, {"name": "Kapat"}, az, Ui(200)))

# ── Gemini takılması ──
denenen = []


def bir(m, body, key, timeout):
    denenen.append(m)
    if len(denenen) == 1:
        raise gemini._Yogun("503")
    if len(denenen) == 2:
        time.sleep(3)
        raise gemini._Yogun("sustu")
    return {"x": 1}


b0, gemini._bir, y0, gemini.YEDEK_SN = gemini._bir, bir, gemini.YEDEK_SN, 0.3
t = time.monotonic()
r = gemini._yaris(["a", "b"], {}, "k", 15, set(), [])
ok("biri 503, öbürü suskun: beklemeden yeniden dener", r and time.monotonic() - t < 1.5, r, time.monotonic() - t)
gemini._bir, gemini.YEDEK_SN = b0, y0

print("Hepsi geçti." if not bad else f"{bad} hata")
sys.exit(bool(bad))
