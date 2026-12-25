"""HUD'u gerçek Chrome'da, sahte kulakla dener: canlı yazı, okunurken parlama, görev adımları, gösteri sahnesi. Ses, mikrofon, servis yok.

    cd server; .venv/Scripts/python -X utf8 ../scripts/olcum/hud_gor.py <resim klasörü>
"""
import json, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

HTML = (Path(__file__).resolve().parents[2] / "hud" / "index.html").read_text(encoding="utf-8").replace("/*__JARVIS_BOOT__*/", 'window.JARVIS_TOKEN = "deneme";')
CIK = Path(sys.argv[1]); CIK.mkdir(parents=True, exist_ok=True)
BOS = {"yazi": "", "gorev": None, "sahne": None, "okunan": None, "durum": "idle", "sen": "", "ben": "", "seviye": 0}
UZUN = ("Bugün iki dersin var. İlki saat on buçukta Java laboratuvarı, ikincisi saat ikide proje toplantısı. Java ödevinin teslimine beş saat kaldı, "
        "istersen akşam için hatırlatma kurarım. Hava on dört derece, öğleden sonra yağmur bekleniyor, şemsiyeni unutma. Akşam için takviminde başka bir şey görünmüyor.")
KIRMIZI = {"mod": "ultron", "renkler": ["255,84,66", "205,40,40", "255,170,70"], "renk": "", "gorunum": "parcacik", "is": False}
simdi, bad = dict(BOS), 0


def ok(ad, k, *ek):
    global bad
    bad += not k
    print("OK  " if k else "FAIL", ad, *ek)


def cevap(route):
    y = route.request.url.split("8765", 1)[1]
    if y.startswith("/hud"):
        return route.fulfill(content_type="text/html", body=HTML)
    if y.startswith("/api/kulak?"):
        return route.fulfill(json={"canli": True, "acik": True, **simdi})
    if y.startswith("/api/mod"):
        return route.fulfill(json={"mod": "jarvis", "renk": "mavi", "renkler": ["111,208,255", "86,160,235", "255,214,74"], "gorunum": "parcacik", "is": False})
    if y.startswith("/api/pano"):
        return route.fulfill(json={"pc": {"cpu": 20, "ram": 50}, "gunler": [{"label": "Bugün", "events": [{"title": "Java", "time": "10:30"}]}]})
    if y.startswith("/api/messages"):
        return route.fulfill(json=[])
    return route.fulfill(status=404, json={"detail": "yok"})


with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=d3d11"])
    s = b.new_page(viewport={"width": 1536, "height": 864})
    hata = []
    s.on("pageerror", lambda e: hata.append(str(e)))
    s.route("**/*", cevap)
    s.goto("http://127.0.0.1:8765/hud")
    s.wait_for_timeout(6500)

    def cek(ad, ms=900, **k):
        simdi.clear(); simdi.update({**BOS, **k})
        s.wait_for_timeout(ms)
        s.screenshot(path=str(CIK / f"{ad}.png"))

    cek("1-canli", yazi="Jarvis, ışığı biraz kıs ve sakin", durum="listening", seviye=0.7)
    ok("canlı yazı büyük görünür", s.inner_text("#heard").strip() == "Jarvis, ışığı biraz kıs ve sakin" and s.evaluate("document.body.classList.contains('canli')"))
    cek("1b", 500, yazi="Jarvis, ışığı biraz kıs ve sakin bir şeyler", durum="listening", seviye=0.7)
    ok("yeni sözler eklenir", s.inner_text("#heard").strip().endswith("bir şeyler"), s.inner_text("#heard"))
    cek("1c", 500)
    ok("vazgeçince silinir", s.inner_text("#heard").strip() == "" and not s.evaluate("document.body.classList.contains('canli')"), repr(s.inner_text("#heard")))
    cek("2-oku", 1500, durum="speaking", sen="Jarvis, bugün ne var?", ben=UZUN, seviye=0.5, okunan={"a": 0, "b": 20, "sure": 1.4, "gecen": 0.7})
    y = s.evaluate("[document.querySelectorAll('#reply .gecti, #reply .simdi').length, document.querySelectorAll('#reply span').length]")
    ok("yalnız söylenenler parlak", 1 <= y[0] <= 6 < y[1], y)
    n = len(UZUN)
    cek("3-oku-son", 1500, durum="speaking", sen="Jarvis, bugün ne var?", ben=UZUN, seviye=0.5, okunan={"a": n - 60, "b": n, "sure": 4, "gecen": 2})
    ok("uzun cevap okundukça kayar", s.evaluate("document.getElementById('reply').scrollTop") > 20, s.evaluate("document.getElementById('reply').scrollTop"))
    cek("4-gorev", durum="working", sen="Jarvis, hafta sonu havaya bak", ben="Başlıyorum.", gorev={"ad": "x", "adimlar": ["Açtım: Chrome", "Yazdım: hafta sonu hava durumu", "Tıkladım: Cumartesi"], "simdi": "Pazar gününün sıcaklığını okuyorum", "sayi": 3, "ornek": False})
    ok("görev adımları", s.locator("#adimlar li").count() == 4)
    cek("5-sahne", 2600, durum="speaking", ben="Ben Ultron. Az konuşurum, işi bitiririm. Kibarlığı Jarvis'e bıraktım.", seviye=0.6, sahne=KIRMIZI, okunan={"a": 0, "b": 70, "sure": 5, "gecen": 2.5})
    ok("sahnede kişisel kartlar gizli, kılık Ultron", s.evaluate("[getComputedStyle(document.getElementById('sol')).visibility, document.body.className]")[0] == "hidden" and "ultron" in s.evaluate("document.body.className"))
    cek("6-son", 3500)
    c = s.evaluate("document.body.className")
    ok("gösteri bitince her şey eski haline", "ultron" not in c and "sahne" not in c and "gorevde" not in c, c)
    t = s.evaluate("""async () => { let n = 0, t0 = performance.now(), son = t0, en = 0; await new Promise(r => { function f(t) { en = Math.max(en, t - son); son = t; n++; t - t0 < 3000 ? requestAnimationFrame(f) : r(); } requestAnimationFrame(f); }); return [Math.round(n / 3), Math.round(en)]; }""")
    print("kare/sn, en uzun kare ms:", t)
    ok("sayfa hatası yok", not hata, hata[:3])
    b.close()
print("HATALI:", bad)
sys.exit(bool(bad))
