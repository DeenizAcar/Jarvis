"""25 Ara gece: Spotify'ın kendi sesi, taze takvim, dosyayı adıyla silme, cümle cümle seslendirme, müziğe laf atma. Hepsi sahte.

    uv run python tests/test_rapor25c.py
"""
import json, os, re, sys, tempfile, types
from datetime import datetime, timedelta
from pathlib import Path

os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

from jarvis.agent import core  # noqa: E402
from jarvis.modules import calendar as cal, commands, dosya, dosya_sil as ds, muzik_yorum as my, spotify, takvim_sil as ts, ultron  # noqa: E402
from jarvis.router import intents, pending  # noqa: E402
from jarvis.voice import dongu, gorusme, tts  # noqa: E402

bad = 0


def ok(ad, k, *ek):
    global bad
    if not k:
        bad += 1
    print("ok  " if k else "FAIL", ad, *(() if k else ek))


R = intents.route
# ── Ses: Windows'a asla dokunma ──
sp, win = [], []
spotify._run = lambda *a, **k: sp.append(a[1]) or ["SES 50"]
commands.system_volume = lambda *a, **k: win.append((a, k))
for c, bek in [("spotify sesini kıs", "e20"), ("Spotify sesinin %20 arttır.", "a20"), ("sesi kıs", "e20"), ("sesi biraz aç", "a10"), ("sesi yüzde 40 yap", "40"),
               ("müziğin sesini yüzde 30 yap", "30"), ("sesi sonuna kadar aç", "100"), ("müziğin sesini kıs", "e20"), ("spotify sesini yüzde 30 azalt", "e30")]:
    sp.clear()
    R(c)
    ok(f"ses: {c}", sp == [bek] and not win, sp, win)
R("bilgisayarın sesini kıs")
ok("Windows sesi yalnız açıkça istenirse", len(win) == 1, win)


def kapali(*a, **k):
    raise spotify.SpotifyError(spotify._human("kapali"))


spotify._run, eski = kapali, spotify._run
win.clear()
r = R("sesi kıs")
ok("Spotify kapalıysa Windows'a düşmez", not win and "Spotify açık değil" in r.speak, r)
spotify._run = eski
ok("şarkı başlıktan", spotify.basliktan(["Spotify Premium"]) is None and spotify.basliktan(["Motive - Ye Kürküm Ye"]) == ("Motive", "Ye Kürküm Ye"))

# ── Takvim: önce taze liste ──
an = datetime(2026, 12, 25, 18, 10)
E = [(133, "ING 101 Unit 12 Speaking son teslim (ieüLearn)", datetime(2026, 12, 27, 22, 30)), (134, "ING 101 Unit 12 testleri son teslim (ieüLearn)", datetime(2026, 12, 27, 23, 29)),
     (135, "ING 101 Unit 13 ve 14 testleri son teslim (ieüLearn)", datetime(2027, 1, 3, 23, 29)), (137, "Final: ING 101 İngilizce I", datetime(2027, 1, 4, 18, 15)),
     (139, "Deneme", datetime(2026, 12, 25, 18, 0))]


def yukle(v, idli=True):
    cal.store([{"title": t, "begin": int(d.timestamp() * 1000), "end": int((d + timedelta(hours=1)).timestamp() * 1000), "id": i if idli else 0} for i, t, d in v], None, None)


yukle(E)
for s, bek in [("27 aralık pazar günü olan her şeyi", [133, 134]), ("27 aralık ve 3 ocak pazar günlerindeki ingilizce test hatırlatmalarını", [133, 134, 135]),
               ("denemeyi", [139]), ("deneme", [139]), ("ingilizce testlerini", [134, 135]), ("4 ocak günü her şeyi", [])]:
    v = sorted(e.id for e in ts.bul(s, an))
    ok(f"takvim: {s}", v == bek, v)
istek = []
ts._yolla = lambda d: istek.append(d) or yukle(E)
yukle(E[:4], idli=False)
s = json.loads(intents_kv := __import__("jarvis.storage.db", fromlist=["kv_get"]).kv_get("calendar_snapshot"))
s["synced_at"] = (datetime.now() - timedelta(minutes=5)).isoformat(timespec="milliseconds")
__import__("jarvis.storage.db", fromlist=["kv_set"]).kv_set("calendar_snapshot", json.dumps(s))
v, taze = ts.bul_taze("denemeyi")
ok("listede yoksa telefona sorar", istek == [{"action": "calendar_sync"}] and taze and [e.id for e in v] == [139], istek, v)

# ── Dosyayı adıyla silme ──
kok = Path(tempfile.mkdtemp())
os.environ["PUBLIC"] = str(kok / "yok")
masa, indir = kok / "Masaüstü", kok / "İndirilenler"
for k, adlar in ((masa, ["Maskot Güncelle.lnk", "Ağ Maskotu.lnk", "S2_G12_Konusma_Metni.pdf", "desktop.ini", "rapor 1.docx", "rapor 2.docx"]), (indir, ["film.mp4"])):
    k.mkdir()
    for a in adlar:
        (k / a).write_text("x")
(masa / "Ders").mkdir()
dosya.kokler = lambda: [("Masaüstü", masa), ("İndirilenler", indir)]
silinen = []
ds._kutuya = lambda p: silinen.append(p.name) or p.rename(kok / p.name) and True
ds._geri = lambda y: (kok / Path(y).name).rename(y)
r = R("masaüstündeki maskot güncelle kısayolunu sil")
ok("Jarvis önce sorar", not silinen and "Maskot Güncelle" in r.speak, r)
R("hayır")
ultron.gec(True)
for c, bek in [("Ultron, masa üstündeki maskot güncellek kısa yolunu sil", ["Maskot Güncelle.lnk"]), ("masaüstündeki rapor dosyasını sil", []),
               ("masaüstündeki maskot kısayolunu sil", []), ("masaüstündeki der klasörünü sil", []), ("indirilenlerdeki film dosyasını sil", ["film.mp4"]),
               ("masaüstündeki desktop ini dosyasını sil", []), ("masaüstündeki her şeyi sil", [])]:
    silinen.clear()
    r = R(c)
    ok(f"dosya: {c}", silinen == bek, silinen, r)
ok("son silinen geri gelir", "Geri getirdim" in R("sildiğini geri getir").speak and (indir / "film.mp4").exists())
R("indirilenlerdeki film dosyasını sil")
ok("yanlış dosyayı sildin → geri gelir", "Geri getirdim" in R("Ultron, yanlış dosyayı sildim.").speak and (indir / "film.mp4").exists())

# ── Ajan: dosya silmez, tahminî yere basarak silmez ──
run = core.Run(id="t", task="maskotu sil")
ok("masaüstünde ajan silmez", core._silme_denetimi(run, {"action": "click", "thought": "Sil"}, {"name": "Sil"}, b"", ["m"], "explorer"))
ok("yeri tahminse silmez", core._silme_denetimi(run, {"action": "click", "thought": "Sil seçeneğine tıkla", "x": 1, "y": 1}, None, b"", ["m"], "chrome"))

# ── Cümle cümle ──
p = tts.parcala("Hava yarın yağmurlu olacak. Yanına şemsiye al. Akşam sıcaklık 5 dereceye düşer. İyi günler dilerim Deniz, görüşmek üzere.")
ok("uzun cevap bölünür", len(p) >= 2 and " ".join(p).count(".") == 4, p)
ok("kısa cevap bölünmez", tts.parcala("Saat 17:21. Tamam.") == ["Saat 17:21. Tamam."])
p = tts.parcala("Yapacağın işlerden en önemli olanı listedeki 3. Madde olarak duruyor. Bunu bugün bitirmen gerekiyor.")
ok("sıra sayısında bölünmez", not any(x.endswith(" 3.") for x in p), p)

# ── Müzik ──
import numpy as np  # noqa: E402

sr = 48000
for bpm in (90, 128):
    x = np.zeros(sr * 8)
    for i in range(0, len(x) - 3000, int(sr * 60 / bpm)):
        x[i:i + 3000] += np.sin(2 * np.pi * 60 * np.arange(3000) / sr) * np.linspace(1, 0, 3000)
    ok(f"tempo {bpm}", abs(dongu.olc(x, sr)["bpm"] - bpm) <= 2, dongu.olc(x, sr))
ok("sessizlikte ölçmez", dongu.olc(np.zeros(sr * 8), sr) is None)
sorulan, soylenen = [], []
my._sor = lambda si, i: sorulan.append((si, i() if callable(i) else i)) or types.SimpleNamespace(ok=True, speak="Bas iyi, sözler zayıf.")
my.sozler = lambda s: "la la"
my._ritim = lambda sn: {"bpm": 128, "bas": 70, "sertlik": 60, "vurus": 80}
my._soyle = soylenen.append
my._uygun = lambda: my.acik()
my.OLASILIK = 1
calan = ("Motive", "Şarkı")
spotify.calan = lambda: calan
my.bak(1000)
ok("şarkı yeni başladı: susar", my.bak(1010) is None and not sorulan)
ok("25 sn sonra laf atar", my.bak(1030) == "Bas iyi, sözler zayıf." and "Ultron" in sorulan[0][0] and "bas çok baskın" in sorulan[0][1], sorulan)
ok("aynı şarkıya ikinci kez karışmaz", my.bak(1040) is None and len(soylenen) == 1)
calan = ("B", "2")
my._d["son"] = 1030
my.bak(1050)
ok("arka arkaya konuşmaz", my.bak(1090) is None and len(soylenen) == 1)
r = R("şarkılara laf atma")
my._d["son"] = -1e9
calan = ("C", "3")
my.bak(9000)
ok("kapatılınca susar", my.bak(9100) is None and not my.acik(), r)
R("şarkılarıma laf at")
ok("yeniden açılır", my.acik())
ultron.gec(False)
sorulan.clear()
r = R("bu şarkı nasıl")
ok("sorunca yorumlar, Jarvis nazik", r.intent == "muzik_yorum" and "Jarvis" in sorulan[0][0], r)
ok("yorum sohbete bağlanır", "Bas iyi" in my.baglam())
ok("zevk puanı", R("müzik zevkimi puanla").intent == "muzik_yorum")
ok("kapışma satırları", my.satirlar("U: Bu ne?\nJ: Güzel şarkı.\nU: Hayır.") == [(True, "Bu ne?"), (False, "Güzel şarkı."), (True, "Hayır.")])
for c in ("bu şarkıyı aç", "müziği durdur", "şarkıyı geç"):
    ok(f"laf kalıbı değil: {c}", not any(ad == "muzik_yorum" and p.match(c) for ad, p, _ in intents.INTENTS))
print("Hepsi geçti." if not bad else f"{bad} hata")
sys.exit(bool(bad))
