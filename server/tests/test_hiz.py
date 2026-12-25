"""Hız turu (25 Ara gece): ekrandakine adıyla tıklama, tam komutta erken başlama, Claude yazarken okuma (yan etki yok).   uv run --no-sync python tests/test_hiz.py"""
import os, sys, tempfile, time
from pathlib import Path

os.environ["JARVIS_DATA_DIR"], os.environ["JARVIS_NO_SCHEDULER"] = tempfile.mkdtemp(), "1"
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "olcum"))
import harness as H  # noqa: E402
import numpy as np  # noqa: E402
from jarvis.agent import core  # noqa: E402
from jarvis.brain import claude_bridge as cb  # noqa: E402
from jarvis.modules import kisayol as K, tikla as T, ultron  # noqa: E402
from jarvis.router import intents as I, liste  # noqa: E402
from jarvis.voice import gorusme, kulak, wake  # noqa: E402

bad = 0


def ok(ad, k, *ek):
    global bad
    bad += not k
    print("OK  " if k else "FAIL", ad, *(() if k else ek))


gorusme.var = lambda: False
W = [0, 0, 2560, 1400]
YT, VID = "YouTube - Google Chrome", "Bir Video - YouTube - Google Chrome"


def og(ad, y=600, tur="Hyperlink", x=500):
    return dict(type=tur, name=ad, rect=[x - 100, y - 10, x + 100, y + 10])


# ── Eşleştirme ──
Z = "Claude'u Bırakıp Gemini'ye Geçme Zamanı Geldi mi?"
ev = [og(Z + " 8 dakika 59 saniye", 500), og(Z, 640), og("GTA 6 fragmanı 3 dakika", 500, x=1200), og("GTA 6 haritası 9 dakika", 500, x=1700), og("Ara", 60, "Button"), og("Kapat", 20, "Button", 2500)]
for s, b in (("zamanı geldi", Z), ("zamanı geldi bu", Z), ("gemini'ye geçme", Z), ("zamani geldiye", Z), ("gta 6 fragmanı", "GTA 6 fragmanı"), ("gta 6 fragmana", "GTA 6 fragmanı"),
             ("gta 6", None), ("minecraft", None), ("zamanı", Z), ("kapat", None), ("bu video", None)):
    r = T.bul(ev, s, W)
    ok(f"bul: {s}", (r or {}).get("name", "").startswith(b) if b else r is None, r)
iki = [og("Abone ol", 300, "Button"), og("Abone ol", 900, "Button")]
ok("aynı düğmeden iki tane: basmaz", T.bul(iki, "abone ol", W) is None)
ok("tıpatıp ad, uzun yazıdan önce", T.bul([og("Paylaş ve kazan", 300, "Button"), og("Paylaş", 700, "Button")], "paylaş düğmesine", W)["name"] == "Paylaş")
ok("çubuğun altındaki başlık seçilmez", T.bul([og(Z, 150)], "zamanı geldi", W, True, 230) is None)
ok("şifre alanı", T.bul([dict(og("Parola gir", 300, "Edit"), password=True)], "parola gir", W) is None)

# ── Tıklama: ajansız, riskte basmaz ──
on, tik, ajan = [1, YT, "chrome.exe"], [], []
durum = {"d": {}}
K._on, K._arkadaki, K._ogeler = lambda: tuple(on), lambda tar: None, lambda: durum["d"]
K._tikla = lambda x, y: (tik.append((x, y)), on.__setitem__(1, "Yeni - " + on[1]))
core.start = lambda task, from_phone=False, **k: (ajan.append(task), "Başlıyorum.")[1]


def sahne(baslik, ogeler, exe="chrome", **w):
    tik.clear(), ajan.clear()
    on[1], on[2] = baslik, exe + ".exe"
    durum["d"] = {"window": {"title": baslik, "process": exe, "rect": W, "url": "https://www.youtube.com/", "page": True, **w}, "focus": {}, "elements": ogeler}


for c in ("Zamanı geldi başlıklı videoyu aç.", "Ultron, zamanı geldi videosunu aç.", "Zamanı geldi videosunu açar mısın?", "Zamanı geldiye tıkla."):
    sahne(YT, ev); r = I.route(c); ok(f"ajansız: {c}", tik == [(500, 500)] and r and r.speak == "Açtım.", tik, r)
for c in ("Açıklamalarını aç videomu.", "Açıklamayı aç.", "Videonun açıklamasını göster."):
    sahne(VID, [og("daha fazla ", 1300, "Button")]); r = I.route(c); ok(f"açıklama: {c}", tik == [(500, 1300)] and r.speak == "Açtım.", tik, r)
sahne("Ödev - Google Chrome", [og("daha fazla ", 1300, "Button")]); I.route("açıklamayı aç"); ok("YouTube değilse açıklama aranmaz", not tik)
for ad, o, w in (("Satın al", "satın al düğmesine bas", {}), ("Gönder", "gönder düğmesine bas", {}), ("Sil", "eski sil düğmesine tıkla", {}), ("Sonraki sayfa", "sonraki sayfa düğmesine bas", {"password": True}),
                 ("Sonraki sayfa", "sonraki sayfa düğmesine bas", {"page": False}), ("Sonraki sayfa", "sonraki sayfa düğmesine bas", {"title": "Başka"}), ("Sonraki sayfa", "sonraki sayfa düğmesine bas", {"url": "https://www.isbank.com.tr/"})):
    sahne("Sayfa - Google Chrome", [og(ad, 500, "Button")], **w); I.route(o); ok(f"basmaz: {ad} {w}", not tik, tik)
sahne("Sayfa - Google Chrome", [og("Sonraki sayfa", 500, "Button")]); r = I.route("sonraki sayfa düğmesine bas"); ok("zararsız düğmeye basar", tik and r.intent == "tikla", r)
gor, T._gorunur = T._gorunur, lambda h, x, y: False
sahne(YT, ev); I.route("zamanı geldi videosunu aç"); ok("üstünü başka pencere örtüyorsa basmaz", not tik); T._gorunur = gor
for c in ("bu videoyu açma", "dün zamanı geldi videosunu açtım", "sağ tıkla", "buna sağ tıkla"):
    sahne(YT, ev); I.route(c); ok(f"tıklamaz: {c}", not tik, tik)

# Claude listeden seçerse: bulunursa tıklar, bulunamazsa ajan yapar (Jarvis sorar, Ultron başlar)
ultron.gec(True)
sahne(YT, ev); r = liste.yap([{"ad": "ekranda_tikla", "a": "zamanı geldi"}]); ok("listeden: tıklar, ajan yok", tik and not ajan, tik, ajan, r)
sahne(VID, [og("daha fazla ", 1300, "Button")]); r = liste.yap([{"ad": "ekranda_tikla", "a": "açıklama"}]); ok("listeden açıklama", tik and not ajan, tik, ajan, r)
sahne(YT, ev); r = liste.yap([{"ad": "ekranda_tikla", "a": "minecraft"}]); ok("bulunamadı: ajan", not tik and ajan and "minecraft" in ajan[0], ajan, r)
ultron.gec(False)
sahne(YT, ev); r = liste.yap([{"ad": "ekranda_tikla", "a": "minecraft"}]); ok("Jarvis önce sorar", not tik and not ajan and "yapayım mı" in r.speak, r)
I.pending.clear() if hasattr(I, "pending") else None
ok("ezberlenmez", not liste.ezberle("zamanı geldi videosu lazım", [{"ad": "ekranda_tikla", "a": "zamanı geldi"}]))

# ── Tam komut: erken başla ──
for c in ("Ultron, videoyu durdur.", "Videoyu durdur.", "Yavaş yavaş aşağı kaydır sürekli.", "Bir sekme aç.", "Otuz saniye ileri al.", "Sonraki şarkı.", "Müziği durdur."):
    ok(f"tam: {c}", kulak._tam_komut(c))
for c in ("Işığı aç.", "Chrome'u aç.", "Videoyu", "Videoyu durdur", "Videoyu durdur...", "Tarkan çal.", "Bilgisayarı kapat.", "Dün videoyu durdurdum.", "YouTube'da kedi ara.", "Memelileri anlat."):
    ok(f"bekler: {c}", not kulak._tam_komut(c))


def soyle_dene(metin, sessiz_kare):
    """0,9 sn konuşma + sessizlik → sözün bittiğine kaç kare sonra karar verildi."""
    ku = kulak.Kulak(yaz=lambda w: (metin, True)); giden = []
    ku.dinlemeli, ku.hud_dinliyor, ku._gonder = lambda: True, lambda: False, lambda p, tur, o="", h=None: giden.append(h.result()[:2] if h else None)
    rng = np.random.default_rng(1)
    for i in range(34 + sessiz_kare):
        ku.besle((rng.standard_normal(1024) * (0.05 if 20 <= i < 34 else 0.0005)).astype(np.float32))
        time.sleep(0.012)
        if giden:
            return i - 33, giden
    return None, giden


a, ga = soyle_dene("Videoyu durdur.", 20)
b, gb = soyle_dene("Memelileri anlat.", 20)
ok("tam komut 0,45 sn'de, ötekiler 0,75 sn'de biter", a and b and a * 0.064 <= 0.46 and 0.7 <= b * 0.064 <= 0.85, a, b)
ok("önden çevrilen yazı kullanılır", ga == [("Videoyu durdur.", True)], ga)

# ── Claude yazarken okuma ──
ham = '{"speak": "Bir \\"iki\\" \\u011f üç. Dört.", "display": "x"}'
ok("yarım JSON hiç bozulmaz", all('Bir "iki" ğ üç. Dört.'.startswith(cb.kismi_speak(ham[:i])[0]) for i in range(len(ham))))
ok("bitti yalnız kapanınca", cb.kismi_speak(ham) == ('Bir "iki" ğ üç. Dört.', True) and not cb.kismi_speak(ham[:ham.index("Dört") + 4])[1])

okunan = []


def sahte_soyle(metin, kart=None, kalin=None, devam=None):
    kulak.ses.dur.clear(); okunan.append(metin)
    if devam is not None and (k := kulak.ses._kalan(devam)):
        okunan.append(k)


kulak.ses.soyle = sahte_soyle
U = "Kara delik, çok büyük bir yıldız çökünce oluşur. Işık bile ondan kaçamaz, bu yüzden göremeyiz."


def ak(final, parca, once=None):
    okunan.clear(); a = kulak.Akis()
    for m, b in parca:
        a(m, b)
        time.sleep(0.02)
    if once:
        once()
    if k := a.bitir(final):
        kulak.ses.soyle(k)
    return list(okunan)


ilk = U.split(". ")[0] + "."
ok("ilk cümle hemen, kalanı ardından, tekrar yok", ak(U, [(U[:40], False), (U[:75], False), (U, True)]) == [ilk, U[len(ilk) + 1:]], okunan)
ok("kısa cevap beklenir (iş olabilir)", ak("Işığı açtım.", [("Tamam.", True)]) == ["Işığı açtım."], okunan)
ok("iş çıktıysa sonucu da söylenir", ak("Müziği açtım.", [(U, True)])[-1] == "Müziği açtım.", okunan)
ok("akış yarıda kesilirse cevap eksik kalmaz", ak(U, [(U[:75], False)])[-1] == U, okunan)
r = ak(U, [(U[:75], False)], lambda: (kulak.ses.kes(), time.sleep(0.1))); ok("\"dur\" denince kalanı okunmaz", r == [ilk], r)

print("\nHATALI:", bad)
os._exit(1 if bad else 0)
