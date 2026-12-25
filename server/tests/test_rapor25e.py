"""25 Ara 21:21 denemesinde (arkadaşına gösterirken) söylenenler: yanlış anlaşılanlar ve yavaşlar (yan etki yok).   uv run --no-sync python tests/test_rapor25e.py"""
import os, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace as NS

os.environ["JARVIS_DATA_DIR"], os.environ["JARVIS_NO_SCHEDULER"] = tempfile.mkdtemp(), "1"
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "olcum"))
import harness as H  # noqa: E402
from jarvis.agent import core, gemini as g  # noqa: E402
from jarvis.modules import commands, kisayol as K, pc, ultron  # noqa: E402
from jarvis.router import intents as I  # noqa: E402
from jarvis.voice import gorusme, kulak, wake  # noqa: E402

bad = 0


def ok(ad, k, *ek):
    global bad
    bad += not k
    print("OK  " if k else "FAIL", ad, *(() if k else ek))


gorusme.var = lambda: False
bas, on = [], [1, "Bir Video - YouTube - Google Chrome", "chrome.exe"]
K._on, K._bas, K._arkadaki = lambda: tuple(on), bas.append, lambda tar: None
one = []
commands.bring_existing = lambda x: (one.append(x), "Google Chrome" if x.startswith("chrome") else None)[1]

# ── Ad cümlenin ortasında ──
for c in ("Vay be. Ultron videoyu durdur.", "Çok güzel oldu! Jarvis, videoyu durdur."):
    for yeni in (True, False):
        r = wake.takip(c, yeni)
        ok(f"ortadaki ad ({'yeni' if yeni else 'geç'}): {c}", r == (True, "videoyu durdur."), r)
    ok("süre geçse de hitap", wake.addressed(c)[0])
ok("mod adı korunur", kulak._hitapli("Vay be. Ultron videoyu durdur.", "videoyu durdur.") == "Ultron, videoyu durdur.")
bas.clear(); r = I.route("Ultron, videoyu durdur."); ok("tek tuşla durur, ajan yok", bas == ["k"] and r.intent == "video", bas, r)
for c in ("Dün bunu yaptım. Jarvis çok güzel oldu.", "Bak bu benim projem. Jarvis diye bir şey.", "Bunu ben yazdım. Ultron filmini izledin mi?"):
    ok(f"bahsetme hitap değil: {c}", not wake.addressed(c)[0], wake.addressed(c))
gorusme.var = lambda: True; ok("görüşmede ortadaki ad geçmez", not wake.addressed("Vay be. Ultron videoyu durdur.")[0]); gorusme.var = lambda: False

# ── Yanındakine gösterme ──
for c in ("Bak bak şu efektlere bak bak bak.", "Vay be çok iyi.", "Gördün mü nasıl yaptı?", "Bak şuna, küre dönüyor."):
    ok(f"susar: {c}", not wake.takip(c, True)[0])
for c in ("Ekrana bak ne yazıyor", "Yarın hava nasıl olacak?", "Bana bir fıkra anlat.", "Işığı kapat."):
    ok(f"cevaplar: {c}", wake.takip(c, True)[0])

# ── Claude'suz yapılanlar ──
def yerel(c, niyet, *cagri):
    H.reset(); r = I.route(c); ok(f"yerel: {c}", r and r.intent.startswith(niyet), r, H.calls); return r


K._kay["acik"] = False
yerel("Sürekli ve yavaş yavaş aşağı kaydır.", "kaydir"); ok("yavaş kaydırır", K._kay["acik"] and K._kay["hiz"] == 0, K._kay)
yerel("Tam dur.", "kaydir"); ok("tam dur kaydırmayı durdurur", not K._kay["acik"])
yerel("Arkadaki müziği de kapatsana o sırada.", "muzik")
yerel("Bu arada ışığı da kapat.", "isik")
yerel("Tamam, Chrome'a geri gel.", "uygulama"); ok("yalnız öne gelir, taşınmaz", one and one[-1].startswith("chrome"), one)
for c in ("eve geri dön", "konuya geri dön", "ilk sekmeye geç", "jarvis'e dön", "ultron moduna geç", "sonraki şarkıya geç", "önceki sayfaya dön", "yarın bize gel"):
    r = I.route(c); ok(f"pencere sanılmaz: {c}", r is None or "önde" not in r.speak, r)
for c in ("O da kapat dedi", "Müziği de seviyorum", "Bu arada nasılsın bakalım"):
    H.reset(); I.route(c); ok(f"iş yapmaz: {c}", not H.calls, H.calls)
url = []
pc.open_url = lambda u, monitor=None: url.append(u) or True
for c in ("TenFestFingers aç", "10fastfingers'ı aç", "ten fast fingers aç"):
    url.clear(); I.route(c); ok(f"site: {c}", url and "10fastfingers.com" in url[0], url)

# ── Ajan ──
ov, yap = NS(status=lambda s: None), []
ultron.gec(False)  # yukarıda "ultron moduna geç" denendi; Ultron adres sormaz
core._log = lambda *a, **k: None
core._do = lambda act, *a: yap.append((act["text"], K.AYNI.get())) or "ok"
def gorev(t): yap.clear(); r = core.Run(id="x", task=t); core._ilk_uygulama(r, ov); return r
r = gorev("Chrome'da yeni sekme açmadan şu anki sekmede 10fastfingers.com sitesini aç ve yazma testini başlatıp oyna.")
ok("site modelsiz ve aynı sekmede açılır", yap == [("https://10fastfingers.com", True)] and r.step == 1 and r.trace, yap)
gorev("https://bilinmeyen-site.com sitesini aç"); ok("bilinmeyen adres modele/onaya kalır", not yap, yap)
gorev("bilinmeyen-site.com sitesini aç ve indir"); ok("bilinmeyen adres 2", not yap, yap)
gorev("Gmail'de ali@github.com kişisinden gelen maili aç"); ok("mail adresi site değil", not yap, yap)

# ── Model sırası ──
g._sure.clear(); ok("ölçüm yoksa ayardaki sıra", g._sirala(["a", "b"]) == ["a", "b"])
g._olc("a", 2.0); g._olc("b", 1.0); ok("belirgin hızlı öne geçer", g._sirala(["a", "b"]) == ["b", "a"])
g._sure["b"] = (1.8, time.monotonic()); ok("az fark sırayı bozmaz", g._sirala(["a", "b"]) == ["a", "b"])
g._sure["b"] = (0.5, time.monotonic() - 1000); ok("eski ölçüm sayılmaz", g._sirala(["a", "b"]) == ["a", "b"])

print("\nHATALI:", bad)
sys.exit(bool(bad))
