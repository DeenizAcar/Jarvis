"""Ders kaydı, belgelere soru, sınav, konu takibi, İndirilenler düzeni, yazıya tıklama, canlı kamera (24 Ara). Hepsi sahte: ses, kamera, ağ, Claude yok.

    uv run python tests/test_ders.py
"""
import json, os, sys, tempfile, time, types, zipfile
from datetime import datetime
from pathlib import Path

os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

import numpy as np  # noqa: E402

from jarvis.agent import ocr  # noqa: E402
from jarvis.brain import claude_bridge as cb  # noqa: E402
from jarvis.modules import belge, canli, ders, dosya, duzen, internet, posta, sinav, takip  # noqa: E402
from jarvis.notify import outbox  # noqa: E402
from jarvis.router import intents, pending  # noqa: E402
from jarvis.voice import stt, wake  # noqa: E402

bad = 0


def ok(ad, k, *ek):
    global bad
    if not k:
        bad += 1
    print("ok  " if k else "FAIL", ad, *(() if k else ek))


kok = Path(tempfile.mkdtemp())
for a in ("Belgeler", "İndirilenler"):
    (kok / a).mkdir()
dosya.kokler = lambda: [(a, kok / a) for a in ("Belgeler", "İndirilenler")]
sorulan, giden = [], []
cevap = {"ok": True, "speak": "S", "display": "D"}


def tek(sistem, istem, resim=None, **k):
    sorulan.append((sistem, istem, resim))
    return types.SimpleNamespace(**cevap)


cb.kopru = lambda: types.SimpleNamespace(tek=tek)
outbox.push = lambda *a, **k: giden.append(a) or True
posta.bagli = lambda: False  # "birinci maile …" cümlesi gerçek posta kutusuna bağlanıyordu
r = lambda s, **k: intents.route(s, **k)  # noqa: E731

# ── Ses dosyası: yaz, parça parça oku ──
y = ders.Yazici(ders.ses_yolu("20261224-100000"))
rng = np.random.default_rng(1)
for i in range(1300):  # 130 sn
    f = rng.normal(0, 0.1, 1600).astype(np.float32)
    y.ekle(f * (0 if 550 <= i < 555 else 1))
y.kapat()
p = list(ders.parcalar(ders.ses_yolu("20261224-100000")))
ok("130 sn üç parça", len(p) == 3 and 129 < sum(len(x) for _, x in p) / 16000 < 131, [(s, len(x)) for s, x in p])
ok("sessiz yerden keser", abs(p[1][0] - 55.2) < 0.6, p[1][0])
b = ders.ses_yolu("20261224-100000").read_bytes()
ders.ses_yolu("yarim-kayit").write_bytes(b[: len(b) // 2])
ok("yarım kalan kayıt okunur", sum(len(x) for _, x in ders.parcalar(ders.ses_yolu("yarim-kayit"))) > 50 * 16000)
for k in ("../x", "a/b", "", "C:x"):
    try:
        ders.ses_yolu(k)
        ok(f"kimlik {k!r} reddedilir", False)
    except ValueError:
        pass

# ── Yazıya dökme ve özet ──
stt.parca = lambda pcm: "Kalıtım, bir sınıfın başka sınıftan özellik almasıdır. Kartım 4111 1111 1111 1111 idi. Şifreleme algoritmaları haftaya."
ders._yaz("20261224-100000", ad="Java", t="2026-12-24T10:00", sn=130, durum="yazılıyor")
ders.isle()
x = ders.liste()[0]
n = Path(x["not"])
ok("not yazıldı", x["durum"] == "hazır" and n.parent == kok / "Belgeler" / "Jarvis Dersler" and "D\n" in n.read_text("utf-8") and "[1. dk]" not in n.read_text("utf-8")[:20], x)
ok("kart numarası Claude'a gitmez, şifreleme gider", "4111" not in sorulan[-1][1] and "Şifreleme" in sorulan[-1][1])
ok("bildirim", giden and "Java" in giden[-1][0])
cevap["ok"] = False
ders._yaz("t2-xx", ad="Fizik", t="2026-12-24T12:00", sn=0, durum="yazılıyor")
ders.ses_yolu("t2-xx").write_bytes(b)
ders.isle()
ok("limit doluysa özet bekler, yazı durur", ders.liste()[1]["durum"] == "özet bekliyor" and Path(ders.liste()[1]["not"]).is_file())
cevap["ok"] = True
ders.isle()
ok("sonra özetler", ders.liste()[1]["durum"] == "hazır" and "## Konuşma" in Path(ders.liste()[1]["not"]).read_text("utf-8"))
ok("ders notu bulunur", ders.bul("java")["ad"] == "Java" and ders.bul()["ad"] == "Fizik" and ders.bul("kimya") is None)

# ── Telefon yüklemesi ──
from fastapi.testclient import TestClient  # noqa: E402

from jarvis.api import app as A  # noqa: E402

A.app.dependency_overrides[A.require_device] = lambda: types.SimpleNamespace(id=1, name="t")
C = TestClient(A.app)
H = {"X-Ders-Id": "abc-123", "X-Ders-Ad": "T%C3%BCrk%C3%A7e", "X-Ders-Baslangic": str(int(datetime(2026, 12, 24, 9).timestamp() * 1000)), "X-Ders-Sn": "130"}
c = C.post("/api/ders", content=b, headers=H)
ok("yükleme", c.status_code == 200 and c.json()["ad"] == "Türkçe" and ders.ses_yolu("tabc-123").read_bytes() == b, c.text)
say = len(ders.liste())
ok("ikinci kez gelirse çoğalmaz", C.post("/api/ders", content=b, headers=H).status_code == 200 and len(ders.liste()) == say)
ok("kötü kimlik", C.post("/api/ders", content=b, headers={**H, "X-Ders-Id": "../../x"}).status_code == 422)
ok("boş ses", C.post("/api/ders", content=b"x", headers={**H, "X-Ders-Id": "bos-1"}).status_code == 422 and not list(ders.KLASOR.glob("*.part")))
ok("büyük ses öbür uçlara giremez", C.post("/api/chat", content=b"x" * (3 * 2**20)).status_code == 413)

# ── Belgeler ──
def pptx(yol, slaytlar):
    with zipfile.ZipFile(yol, "w") as z:
        for i, t in enumerate(slaytlar, 1):
            z.writestr(f"ppt/slides/slide{i}.xml", f"<p:sld><a:p><a:t>{t}</a:t></a:p></p:sld>")


pptx(kok / "Belgeler" / "Java Hafta 5.pptx", ["Giriş ve ders planı burada", "Kalıtım extends anahtar sözcüğüyle yapılır", "Arayüzler implements ile", *["Dolgu metni örnek"] * 8,
                                            "Kalıtımda super çağrısı ve kurucular"])
(kok / "Belgeler" / "README.md").write_text("kalıtım kalıtım kalıtım kalıtım bu bir kod klasörü", "utf-8")
belge.guncelle()
v = belge.ara("java'da kalıtımı anlat")
ok("doğru slayt", v and {x["no"] for x in v[:3] if "Java" in x["ad"]} >= {2, 12}, [(x["ad"], x["no"]) for x in v])
ok("README dizinlenmez", not any("README" in x["ad"] for x in v))
s = r("Kalıtım hangi slaytta anlatılıyor?")
ok("hangi slaytta: Claude'suz", s.intent == "belge" and "slayt" in s.speak + s.display and "Java Hafta 5" in s.display, s)
k = len(sorulan)
s = r("notlarımda arayüzler nasıl yapılıyor")
ok("belgeye soru", s.speak == "S" and "implements" in sorulan[-1][1] and len(sorulan) == k + 1)
ok("değişmeyen belge yeniden okunmaz", belge.guncelle() == (0, 0))
(kok / "Belgeler" / "Java Hafta 5.pptx").unlink()
belge.guncelle()
ok("silinen belge düşer", not any("Hafta" in x["ad"] for x in belge.ara("kalıtım")))
ok("notlarım ne durumda okula gider", r("notlarım ne durumda") is None or r("notlarım ne durumda").intent != "belge")
pptx(kok / "Belgeler" / "OOP özeti.pptx", ["Kalıtım nedir, neden kullanılır"])
belge.guncelle()

# ── Sınav ──
cevap["display"] = "Buyur: " + json.dumps([{"s": f"Soru {i}", "c": ["w", "x", "DOĞRU", "z"], "d": 2, "n": "çünkü", "k": "Java, sayfa 2"} for i in range(3)])
s = r("beni kalıtımdan sına")
ok("sınav başlar", s.intent == "sinav" and "1. soru" in s.speak, s)
harf = lambda: "abcd"[(d := sinav._al())["v"][d["i"]]["c"].index("DOĞRU")]  # noqa: E731
ok("takipte tek harf Jarvis'edir", wake.addressed("B.", follow=True)[0])
s = r(harf() + " şıkkı")
ok("doğru", s.speak.startswith("Doğru") and "2. soru" in s.speak, s)
s = r("bilmiyorum")
ok("bilmiyorum", "doğrusu" in s.speak and "3. soru" in s.speak)
s = r("cevap " + harf())
ok("sonuç", "3 sorudan 2 doğru" in s.speak and "Java, sayfa 2" in s.speak, s.speak)
ok("sınav yokken harf Claude'a", r("b şıkkı") is None and not wake.addressed("B.", follow=True)[0])
ok("bozuk soru elenir", sinav._ayikla('[{"s":"x","c":["a"],"d":0},{"s":"x","c":["a","b","c","d"],"d":true}]') == [])

# ── Takip ──
haber = {"Unity güncellemeleri": [("Eski haber", "K")], "Rocket League": [("Eski", "K")]}
internet.basliklar = lambda k, n=8: haber[k]
s = r("Şunu takip et: Unity güncellemeleri")
ok("takip özgün yazımla", "Unity güncellemeleri" in s.speak, s.speak)
r("Rocket League'i takip et")
ok("ek atılır", [x["k"] for x in takip.liste()] == ["Unity güncellemeleri", "Rocket League"], takip.liste())
an = datetime(2026, 12, 24, 11)
k = len(sorulan)
ok("ilk bakış sessiz", takip.bak(an) is None and len(sorulan) == k)
ok("günde bir", takip.bak(an) is None)
haber["Unity güncellemeleri"] = [("Unity 7 çıktı", "K"), ("Eski haber", "K")]
cevap["speak"] = "Unity 7 çıktı."
g = len(giden)
ok("yeni haber bildirilir", takip.bak(datetime(2026, 12, 25, 11)) == "Unity 7 çıktı." and len(giden) == g + 1 and "Eski haber" not in sorulan[-1][1])
haber["Rocket League"] = [("Reklam", "K")]
cevap["speak"] = "YOK"
ok("değmeyen bildirilmez", takip.bak(datetime(2026, 12, 26, 11)) is None and len(giden) == g + 1)
ok("sabah 10'dan önce bakmaz", takip.bak(datetime(2026, 12, 27, 8)) is None)
s = r("unity takibini bırak")
ok("bırakmadan sorar", s.speak.endswith("mı?") and len(takip.liste()) == 2)
r("evet")
ok("bırakır", [x["k"] for x in takip.liste()] == ["Rocket League"])
for t in ("beni takip et", "kargomu takip et", "instagramda ali'yi takip et", "süre takibini kapat"):
    x = r(t)
    ok(f"takip değil: {t}", x is None or x.intent != "takip", x)
ok("takip listesi değişmedi", len(takip.liste()) == 1)

# ── Düzen ──
I = kok / "İndirilenler"
eski = time.time() - 9000
for ad, ic in {"a.pdf": b"1" * 50, "a (1).pdf": b"1" * 50, "b.png": b"2", "kur.exe": b"3", "bilinmez.xyz": b"4", "yarim.crdownload": b"5", "c.pdf": b"6" * 50}.items():
    (I / ad).write_bytes(ic)
    os.utime(I / ad, (eski, eski))
(I / "klasör").mkdir()
gercek = duzen.TAZE
ok("yeni inen dosyaya dokunmaz", duzen.plan(I) == [])
duzen.TAZE = -10  # oluşturma zamanı testte geriye alınamıyor
v = {p.name: h for p, h in duzen.plan(I)}
ok("plan", v == {"a.pdf": "Belgeler", "a (1).pdf": duzen.AYNI, "b.png": "Resimler", "kur.exe": "Kurulumlar", "c.pdf": "Belgeler"}, v)
s = r("indirilenleri düzenle")
ok("önce sorar, dokunmaz", "Taşıyayım mı" in s.speak and (I / "a.pdf").is_file() and pending.peek()["kind"] == "duzen")
(I / "Belgeler").mkdir()
(I / "Belgeler" / "c.pdf").write_bytes(b"baska")
asil_tasi, asil_geri = duzen.tasi.__wrapped__, duzen.geri.__wrapped__
ok("taşır", asil_tasi(I, duzen.plan(I)) == 5 and (I / "Belgeler" / "c.pdf").read_bytes() == b"baska" and (I / "Belgeler" / "c (2).pdf").is_file() and (I / "bilinmez.xyz").is_file())
ok("geri alır", asil_geri() == (5, 0) and (I / "c.pdf").read_bytes() == b"6" * 50 and not (I / "Resimler").exists() and (I / "klasör").is_dir() and (I / "Belgeler" / "c.pdf").is_file())
ok("ikinci geri alma yok", asil_geri() is None)

# ── OCR ──
sat = [[["Kaydet", 100, 50, 60, 20], ["ve", 165, 50, 20, 20], ["çık", 190, 50, 30, 20], ["İptal", 600, 50, 50, 20]], [["Devam", 100, 200, 60, 20]]]
mon = (1920, 0, 2560, 1440)
o = ocr.ogeler(sat, mon, (720, 1280))
ok("yan yana düğmeler ayrılır", [e["name"] for e in o] == ["Kaydet ve çık", "İptal", "Devam"], o)
ok("koordinat ekrana çevrilir", o[2]["rect"] == [2120, 400, 2240, 440], o[2])
ok("yazı bulunur, ad bütün satır", [e["name"] for e in ocr.bul(sat, "iptal", mon, (720, 1280))] == ["Kaydet ve çık İptal"])
ok("şifre ekranı", ocr.gizli([[["Şifrenizi", 0, 0, 1, 1], ["girin", 0, 0, 1, 1]]]) and not ocr.gizli(sat))
from jarvis.agent import core, winio  # noqa: E402

tik, sil_ = [], ocr.tikla.__wrapped__
winio.click = lambda *a: tik.append(a)
ocr._hedefler = lambda ne: ([{"type": "Yazı", "name": ne, "rect": [10, 10, 30, 30]}], {"window": {"title": "X", "process": "x"}}, "")
ok("zararsız yazı tıklanır", sil_("Görünüm") == ('"Görünüm" yazısına tıkladım.', None) and tik == [(20, 20)], tik)
ok("riskli yazı sorulur", sil_("Hesabı sil")[1] and len(tik) == 1)
ok("onaylı tıklar", "tıkladım" in sil_("Hesabı sil", True)[0])
ok("bulunamazsa ajana kalır", r("Devam düğmesine bas") is None or r("Devam düğmesine bas").intent != "tikla")

# ── Kamera ──
a = canli.Avuc()
dolu = rng.integers(0, 255, (48, 64), dtype=np.uint8)
avuc = np.full((48, 64), 60, np.uint8)
v = [a.bak(dolu) for _ in range(20)] + [a.bak(avuc) for _ in range(20)] + [a.bak(dolu) for _ in range(5)] + [a.bak(avuc) for _ in range(5)]
ok("avuç bir kez, çekilince yeniden", sum(v) == 2 and v.index(True) == 23, [i for i, x in enumerate(v) if x])
ok("tek kare karartı susturmaz", not any([a.bak(dolu), a.bak(avuc), a.bak(dolu), a.bak(avuc)]))
o = canli._oturum = canli.Oturum("k")
canli.son_kare = lambda: b"JPEG"
cevap["speak"] = "Elma."
ok("kamera açıkken kareyle sorar", r("elimdeki ne").speak == "Elma." and sorulan[-1][2] == b"JPEG")
c = C.post("/api/chat", json={"text": "kaç kalori acaba bu"})
ok("telefondan soru PC kamerasını kullanmaz", sorulan[-1][1].endswith("elimdeki ne"))
A.app.dependency_overrides[A.require_device] = lambda: types.SimpleNamespace(id=None, name="pc")
c = C.post("/api/chat", json={"text": "kaç kalori acaba bu"}).json()
ok("serbest soru da kareyle, önceki konuşmayla", c["speak"] == "Elma." and "elimdeki ne" in sorulan[-1][1] and c["intent"] == "kamera", c)
o.is_ = types.SimpleNamespace(join=lambda t: None)
ok("kapatır", r("kamerayı kapat").speak == "Kamerayı kapattım." and not canli.acik() and r("kamerayı kapat") is None)
ok("model kamerayı sormadan açamaz", "mı?" in r("kamerayı aç", from_model=True).speak and "mı?" in r("dersi kaydet", from_model=True).speak)

# ── Yanlış eşleşme olmasın ──
for t in ("ders bitti mi", "ders kaydı ne zaman", "bu dersi seviyorum", "hangi sayfada kaldım acaba", "programı test et", "notlarım", "bu düğmeye basma", "yarınki dersi iptal et",
          "indirilenleri aç", "geç kaldım", "kamera fiyatları", "birinci maile cevap taslağı yaz geliyorum"):
    x = r(t)
    ok(f"ek kalıba takılmaz: {t}", x is None or x.intent not in ("ders", "belge", "sinav", "takip", "duzen", "tikla", "kamera"), x)

print("\nBAD:", bad, flush=True)
os._exit(bool(bad))
