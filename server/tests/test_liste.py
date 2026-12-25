"""Komut listesi, ezber ve "geri al" (25 Ara gece). Her listedeki iş gerçekten bir şeye bağlı mı? Yan etki yok.

    uv run python tests/test_liste.py
"""
import os, sys, time
from pathlib import Path

os.environ["JARVIS_DATA_DIR"], os.environ["JARVIS_NO_SCHEDULER"] = __import__("tempfile").mkdtemp(), "1"
from jarvis.modules import smartthings, spotify  # noqa: E402

H_SET, H_VOL, H_LV = smartthings.set_level, spotify.volume, smartthings.level  # harness sahtelemeden önceki gerçekleri
smartthings._run, spotify._run = lambda a: f"OK {a} 70", lambda *a, **k: ["SES 10 30"]
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "olcum"))
import harness as H  # noqa: E402  (geçici veri klasörü, ağ ve yan etki kapalı)

from jarvis.brain import claude_bridge as cb  # noqa: E402
from jarvis.modules import geri, ultron  # noqa: E402
from jarvis.router import intents, liste, pending  # noqa: E402

bad = 0


def ok(ad, k, *ek):
    global bad
    bad += not k
    print("ok  " if k else "FAIL", ad, *(() if k else ek))


# ── Her satır çalışır ──
AG = {"haberler", "haber", "arastir", "ekrana_bak"}  # ağ/ekran ister: burada engelli, doğru yere gittiği hatadan anlaşılır
for ad, (_, _, d) in liste.K.items():
    H.reset()
    try:
        r = liste.yap(liste.temiz([{"ad": ad, "a": d, "n": 3}]))
        ok(f"iş: {ad}", r is not None and (r.intent != "ajan" or ad in ("goreve_ekle", "ekranda_tikla")), r)
    except RuntimeError as e:
        ok(f"iş: {ad} (ağ)", ad in AG and "BLOCKED" in str(e), e)
ok("talimatta hepsi var", all(f"- {a}" in cb.SYSTEM_PROMPT for a in liste.K) and "%%" not in cb.SYSTEM_PROMPT)

# ── Claude'un cevabı ──
T = liste.temiz
ok("uydurma ad atılır", T([{"ad": "format_at"}, {"ad": "saat"}]) == [{"ad": "saat"}])
ok("eksik metin: iş yok", T([{"ad": "muzik_cal"}]) == [] and T([{"ad": "isik_yuzde"}]) == [])
ok("bozuk tip", T("x") == [] and T([1, None]) == [] and T(None) == [])
ok("ses miktarı söylenmediyse 20", T([{"ad": "ses_kis"}]) == [{"ad": "ses_kis", "n": 20}])
s = cb._extract({"structured_output": {"speak": "Tamam", "display": "Tamam", "isler": [{"ad": "isik_yuzde", "n": 30}]}})
ok("köprü işleri okur", s[2] == [{"ad": "isik_yuzde", "n": 30}], s)
H.reset()
r = liste.yap([{"ad": "isik_kapat"}, {"ad": "muzik_dur"}])
ok("iki iş sırayla", H.calls == [("light", 0), ("pause",)], H.calls)
H.reset()
r = liste.yap([{"ad": "isik_kapat", "dk": 5}])
ok("ileri zamanlı iş hemen yapılmaz", H.calls == [("ileri", "ışığı kapat")], H.calls)
H.reset()
r = liste.yap([{"ad": "muzik_cal", "a": "Simge Üzülmedin mi ve sonra ışığı kapat"}])
ok("metin ikinci komuta bölünmez", not any(c[0] == "light" for c in H.calls), H.calls)
H.reset()
r = liste.yap([{"ad": "pc_kapat"}, {"ad": "isik_kapat"}])
ok("ağır iş en sona kalır ve sorulur", H.calls == [("light", 0)] and pending.peek()["kind"], H.calls)

# ── Işığın elektriği kesik ──
eski = smartthings.level, smartthings.set_level, smartthings._run
smartthings._run = lambda a: "ERR cevrimdisi"
smartthings.set_level, smartthings.level = H_SET, H_LV
for c in ("ışığı yüzde 100 yap", "ışığı aç", "ışığı biraz kıs", "ışık açık mı"):
    r = intents.route(c)
    ok(f"çevrimdışı söylenir: {c}", "çevrimdışı" in r.speak, r.speak)
geri.yeni(); geri.kaydet("ışık", "ışığı yüzde 100 yap"); geri.yeni()
r = intents.route("geri al")
ok("olmayan geri almaya 'geri aldım' demez", "Geri aldım" not in r.speak and "çevrimdışı" in r.speak, r.speak)
smartthings.time = type("T", (), {"sleep": staticmethod(lambda s: None)})
smartthings._run = lambda a: "ERR mesgul"
ok("fare kullanımdaysa söyler", "fareyi" in intents.route("ışığı yüzde 60 yap").speak)
smartthings._run = lambda a: "LEVEL 40"
ok("bağlanınca normale döner", "40" in intents.route("ışık açık mı").speak)
smartthings.level, smartthings.set_level, smartthings._run = eski

# ── Adres ve pano ──
from jarvis.modules import kisayol  # noqa: E402
ok("https adres geçer", "güvenli görünmedi" not in kisayol.adres("https://www.youtube.com/results?search_query=lofi"))
for a in ("http://x.com", "https://192.168.1.1/", "https://x.com:8080/", "https://a@b.com/", "file:///c:/x", "javascript:alert(1)", "https://localhost/", ""):
    ok(f"adres reddedilir: {a}", "güvenli görünmedi" in kisayol.adres(a), kisayol.adres(a))
for c in ("hud'u aç", "panoyu aç", "Ultron, panoyu göster"):
    H.reset(); r = intents.route(c)
    ok(f"pano: {c}", r and r.intent == "pano", r)
H.reset(); r = intents.route("kontrol panelini aç")
ok("Windows denetim paneli pano değil", not r or r.intent != "pano", r)
ultron.gec(False)

# ── Ezber ──
liste.ezberle("Jarvis, odam karanlık bir ışık yaksana", [{"ad": "isik_ac"}])
ok("aynı söz ikinci kez beklemeden", liste.hatirla("odam karanlık, bir ışık yaksana!") == [{"ad": "isik_ac"}])
for c, i in (("bunu kapatıver gitsin", "uygulama_kapat"), ("bilgisayarı komple kapat", "pc_kapat"), ("eski raporu çöpe at", "masaustu_sil"), ("karart", "isik_kapat")):
    ok(f"ezberlenmez: {c}", not liste.ezberle(c, [{"ad": i, "a": "x"}]))
liste.unut_son()
ok("geri alınan söz unutulur", liste.hatirla("odam karanlık bir ışık yaksana") is None)

# ── Geri al ──
R = lambda c: (geri.yeni(), intents.route(c))[1]  # noqa: E731
geri._yaz([])
ok("yapılmış iş yoksa söyler", "yapmadım" in R("geri al").speak)
geri.yeni(); geri.kaydet("ışık", "ışığı yüzde 40 yap"); geri.kaydet("müzik", "müziği durdur")
geri.yeni(); geri.kaydet("ses", "sesi yüzde 30 yap")
H.reset()
r = R("hayır geri al")
ok("yalnız son isteği geri alır", H.calls == [("vol", 30, 0)] and r.intent == "geri_al", H.calls, r)
H.reset()
R("yaptığını geri al")
ok("aynı isteğin işleri birlikte, sondan başa", H.calls == [("pause",), ("light", 40)], H.calls)
geri.yeni(); geri.kaydet("ışık", "ışığı kapat")
geri.yeni(); geri.bitti("ajan")
H.reset()
r = R("geri al")
ok("geri alınamayan iş: öncekini bozmaz, söyler", not H.calls and "geri alamıyorum" in r.speak, r)
geri.yeni(); geri.bitti("saat")
r = R("yanlış oldu")
ok("soru cevabı sayılmaz", H.calls == [("light", 0)], H.calls)
geri._yaz([{"g": "x", "ad": "ışık", "c": "ışığı kapat", "t": time.time() - 1000}])
ok("eski iş geri alınmaz", "yapmadım" in R("geri al").speak)

# Kaydı işi yapan yazar
geri.yeni(); H_SET(20)
ok("ışık eski seviyesini yazar", geri._oku()[-1]["c"] == "ışığı yüzde 70 yap", geri._oku())
geri.yeni(); H_VOL(delta=-20)
ok("ses eski seviyesini yazar", geri._oku()[-1]["c"] == "sesi yüzde 30 yap", geri._oku())

print("Hepsi geçti." if not bad else f"{bad} hata")
sys.exit(bool(bad))
