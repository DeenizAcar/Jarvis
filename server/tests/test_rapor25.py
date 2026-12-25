"""25 Aralık raporundaki düzeltmeler: dinleme, dosya taşıma, yazı dosyası.  uv run python tests/test_rapor25.py"""
import os, sys, tempfile, time
from pathlib import Path

os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

from jarvis.agent import core  # noqa: E402
from jarvis.api import app as api  # noqa: E402
from jarvis.modules import dosya, duzen, ultron, yazi  # noqa: E402
from jarvis.router import ek_ders, pending  # noqa: E402
from jarvis.router.intents import route  # noqa: E402
from jarvis.voice import wake  # noqa: E402

hata = 0


def bak(ad, ok, ek=""):
    global hata
    hata += not ok
    print(("✓" if ok else "✗"), ad, "" if ok else ek)


# İş sürerken odadaki konuşma göreve girmez
bak("takip: normal", wake.addressed("elimi çektim şu an", True)[0])
core._current = core.Run(id="x", task="deneme")
bak("iş sürerken adsız cümle yok", not wake.addressed("elimi çektim şu an", True)[0])
bak("iş sürerken adla olur", wake.addressed("Jarvis yeni sekmede aç", True)[0])
bak("iş sürerken dur/evet olur", wake.addressed("dur", True)[0] and wake.addressed("evet", True)[0])
r = route("Jarvis dur dinleme sus dur hiçbir şey yapma")
bak("sus işi durdurur", r and core._current.stop.is_set(), r)
core._current = None
r = route("Şuan'da mı görmüyorsun? Yok o değil Jarvis dur dinleme sus dur hiçbir şey yapma")
bak("sus yerelde", r and r.intent == "sus", r)
bak("sustan sonra adsız cümle yok", not wake.addressed("bir şey diyordum", True)[0])
wake._sus = 0.0
for s in ("bana bir hikaye anlat", "durum ne", "ders kaydını durdur"):
    x = route(s)
    bak(f"sus değil: {s}", x is None or x.intent != "sus")

# Tek HUD dinler
api._hud.update(kim="", on=False, son=-1e9)
bak("ilk HUD", api._hud_sec("a", True))
bak("ikinci HUD susar", not api._hud_sec("b", True))
bak("ilk sürer", api._hud_sec("a", False))
bak("ilk gizlenince görünen öne geçer", api._hud_sec("b", True) and not api._hud_sec("a", False))
api._hud["son"] = time.monotonic() - 10
bak("kapanan HUD'un yeri boşalır", api._hud_sec("a", False))

# Dosyalar
kok = Path(tempfile.mkdtemp())
inen, belge = kok / "Downloads", kok / "Documents"
inen.mkdir(); belge.mkdir(); (belge / "Ödevler").mkdir()
dosya.kokler = lambda: [("İndirilenler", inen), ("Belgeler", belge)]
duzen.tasi, duzen.geri = duzen.tasi.__wrapped__, duzen.geri.__wrapped__
for n in ("a.pdf", "b.mp4", "c.xyz"):
    (inen / n).write_text(n)
bak("taze dosya beklenir", duzen.plan(inen) == [])
bak("hepsi: taze + tanınmayan", {h for _, h in duzen.plan(inen, hepsi=True)} == {"Belgeler", "Videolar", "Diğer"})
bak("bağlamsız hepsini klasörle yok", (route("hepsini klasörle") or ek_ders._say("x", "")).intent != "duzen")
r = route("Hayır hepsini klasörle oradakilerin. Sadece indirilenler içinde çalış orayı klasörle.")
bak("Jarvis önce sorar", r and r.intent == "duzen" and (inen / "a.pdf").exists() and pending.peek(), r)
r = route("evet")
bak("evet taşır", (inen / "Belgeler/a.pdf").exists() and (inen / "Diğer/c.xyz").exists(), r)
route("indirilenleri geri al")
bak("geri alınır", (inen / "a.pdf").exists() and (inen / "c.xyz").exists())
ultron.gec(True)
r = route("Ultron indirilenler klasörümü bir düzenler misin?")
bak("söyleyiş yerelde", r and r.intent == "duzen", r)
r = route("hepsini klasörle")
bak("Ultron sormadan, bağlamla", (inen / "Videolar/b.mp4").exists(), r)
route("indirilenleri geri al")
ultron.gec(False)
duzen.secili = lambda: (inen, [inen / "a.pdf"])
r = route("Ultron, sana dedim bunu kapat bunu ödevler klasörüne at")
bak("seçili dosya var olan klasöre", (belge / "Ödevler/a.pdf").exists(), r)
route("taşımayı geri al")
bak("taşıma geri alınır, klasör durur", (inen / "a.pdf").exists())
duzen.secili = lambda: None
bak("seçim yoksa sorar", "seç" in route("bunu ödevler klasörüne at").speak)
duzen.secili = lambda: (Path("C:/Windows"), [Path("C:/Windows/win.ini")])
bak("sistem dosyası taşınmaz", "Yalnız" in route("bunu ödevler klasörüne at").speak)

# Yazı
p = yazi.kaydet("Maymunlar: kısa/yazı\nGövde", belge / "Y")
q = yazi.kaydet("Maymunlar: kısa/yazı\nBaşka", belge / "Y")
bak("yazı üstüne yazmaz", p != q and p.read_text("utf-8-sig").startswith("Maymunlar"), (p, q))

print("HATA" if hata else "TAMAM", hata)
sys.exit(bool(hata))
