"""Kendiliğinden hafıza, dosya bulma ve özetleme (her şey sahte).   uv run python tests/test_hafiza.py"""
import os, sys, tempfile, time, zipfile
from datetime import datetime, timedelta
from pathlib import Path
os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")
from jarvis.storage import db  # noqa: E402
if hasattr(db, "init_db"):
    db.init_db()
from jarvis.brain import claude_bridge as cb  # noqa: E402
from jarvis.modules import dosya as d, hafiza as h, kisisel as k, ultron, youtube  # noqa: E402
youtube.connected = lambda: False  # gerçek hesaba gitmesin
from jarvis.router import ek_hafiza, intents, pending  # noqa: E402
bad = 0
def bak(ad, ok, ek=""):
    global bad
    bad += not ok
    print("OK  " if ok else "FAIL", ad, "" if ok else ek)
R = intents.route

class Cevap:
    def __init__(self, display="[]", ok=True):
        self.ok, self.display, self.speak = ok, display, "özet"
class Sahte:
    cagri: list = []
    cevap = Cevap()
    def tek(self, sistem, istem, veri=None, araclar="", sure=90, tur="image/png"):
        self.cagri.append((sistem, istem, veri, araclar, tur))
        return self.cevap
s = Sahte()
cb.kopru = lambda: s

# ── Elek ──
for c in ["ben sabahları kahve içmeyi seviyorum", "yarın arkadaşımla sinemaya gideceğim", "en sevdiğim renk koyu yeşil",
          "benim doğum günüm 3 martta"]:
    bak(f"aday: {c}", h.aday_mi(c))
for c in ["saat kaç", "bana bir fıkra anlat?", "dünyanın en yüksek dağı hangisi", "ışığı kapat lütfen hemen şimdi",
          "benim wifi şifrem kedi123 olacak", "doktorum bana ilaç verdi dün", "bu ay maaşım 20000 lira yattı",
          "ben depresyonda gibi hissediyorum kendimi", "kartım 4111 1111 1111 1111 benim"]:
    bak(f"aday değil: {c}", not h.aday_mi(c))

# ── Biriktirme ──
t0 = datetime(2026, 12, 24, 10, 0)
for i in range(5):
    h.gozle(f"ben {i} numaralı oyunu çok seviyorum", t0)
bak("5 adayda sorulmaz", not s.cagri and len(h.adaylar()) == 5)
s.cevap = Cevap('```json\n[{"metin":"Deniz satranç seviyor","eski":null},{"metin":"Deniz doktora gidiyor"},'
                '{"metin":"Deniz\'in şifresi 1234"}]\n```')
h.gozle("ben satranç oynamayı çok seviyorum", t0)
bak("6 adayda tek çağrı", len(s.cagri) == 1 and not h.adaylar(), len(s.cagri))
n = k.notlar()
bak("yalnız temiz bilgi eklenir, işaretli ve tarihli", len(n) == 1 and n[0]["k"] == 1 and n[0]["t"], n)
bak("araçsız, görselsiz tek()", s.cagri[0][2] is None and s.cagri[0][3] == "")
h.gozle("ben artık go oyununu seviyorum", t0)
bak("tek genç aday bekler", len(s.cagri) == 1)
k.ekle("Deniz mavi sever")
s.cevap = Cevap('[{"metin":"Deniz go seviyor","eski":"Deniz satranç seviyor"},{"metin":"Deniz yeşil sever","eski":"Deniz mavi sever"}]')
h.bosalt(t0 + timedelta(hours=4))
m = [x["m"] for x in k.notlar()]
bak("eskiyen aday sorulur", len(s.cagri) == 2)
bak("çelişen kendi notu güncellenir", "Deniz go seviyor" in m and "Deniz satranç seviyor" not in m, m)
bak("elle yazdırılan silinmez", "Deniz mavi sever" in m, m)
bak("elle yazılan notlar Claude'a toplu gitmez", "mavi sever" not in s.cagri[-1][1])
s.cevap = Cevap(ok=False)
h.gozle("ben pazar günleri koşuyorum artık", t0)
h.bosalt(t0 + timedelta(hours=4)); h.bosalt(t0 + timedelta(hours=4, minutes=10))
bak("hata: aday kalır, hemen tekrar denenmez", len(h.adaylar()) == 1 and len(s.cagri) == 3, len(s.cagri))
s.cevap = Cevap("bozuk")
h.bosalt(t0 + timedelta(hours=6))
bak("bozuk cevap döngü yapmaz", not h.adaylar())

# ── Komutlar ──
r = R("benim hakkımda ne biliyorsun")
bak("liste", r and r.intent == "hafiza" and "kendim not ettim" in r.display, r)
once = len(k.notlar())
r = R("son öğrendiğini unut"); bak("silmeden sorar", "sileyim mi" in r.speak and len(k.notlar()) == once, r)
R("hayır"); bak("hayır silmez", len(k.notlar()) == once)
R("son öğrendiğini unut"); r = R("evet"); bak("evet siler", r and len(k.notlar()) == once - 1, r)
bak("elle yazılan durur", any(x["m"] == "Deniz mavi sever" for x in k.notlar()))
R("kendiliğinden hatırlamayı kapat")
h.gozle("ben yüzmeyi gerçekten çok seviyorum", t0)
bak("kapalıyken biriktirmez", not h.acik() and not h.adaylar())
R("kendiliğinden hatırlamayı aç"); bak("açılır", h.acik())
k.misafir(True); h.gozle("ben yüzmeyi gerçekten çok seviyorum", t0); k.misafir(False)
bak("misafir varken öğrenmez", not h.adaylar())
ek_hafiza.sonra("ben yüzmeyi gerçekten çok seviyorum", "güzel")
bak("sonra() biriktirir", len(h.adaylar()) == 1)
for c in ["kendiliğinden hatırlamayı kapatma", "son öğrendiğini unutma", "benim hakkımda ne biliyorsun deme"]:
    r = R(c); bak(f"olumsuz: {c}", not r or r.intent != "hafiza", r)
bak("olumsuz sonrası açık", h.acik())

# ── Dosyalar ──
kok = Path(tempfile.mkdtemp())
ind, bel = kok / "Downloads", kok / "Documents"
def yap(p, veri="merhaba", gun=0):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(veri.encode("utf-8") if isinstance(veri, str) else veri)
    t = time.time() - gun * 86400
    os.utime(p, (t, t))
    return p
yap(bel / "okul" / "bitirme_raporu.txt", "Tez konusu robot kol.")
yap(ind / "fatura.pdf", "%PDF-1.4 sahte")
for ad in ["node_modules/bitirme.txt", ".git/bitirme.txt", ".gizli/bitirme.txt", "parola/bitirme.txt",
           "bitirme şifreleri.txt", "bitirme.env", "bitirme.kdbx", "api_token_rapor.txt"]:
    yap(bel / ad)
d.kokler = lambda: [("İndirilenler", ind), ("Belgeler", bel)]
acilan, gosterilen = [], []
d._baslat = acilan.append
d._goster = gosterilen.append
adlar = {p.name for p, _ in d.tara()}
bak("yasaklı ve gizli taranmaz", adlar == {"bitirme_raporu.txt", "fatura.pdf"}, adlar)
d.son_yaz([], 0)
bak("liste yokken 'onu aç' Claude'a gider", R("onu aç") is None and R("klasörünü aç") is None)
r = R("bitirme raporunu bul"); bak("adla bulur", r and r.intent == "dosya" and "bitirme_raporu" in r.speak, r)
s.cevap = Cevap("madde"); s.cagri.clear()
r = R("ilkini özetle")
bak("özet tek() ile, içerik veri olarak", r.speak == "özet" and "<dosya>\nTez konusu" in s.cagri[0][1] and s.cagri[0][3] == "", r)
R("onu aç"); bak("onu aç", [p.name for p in acilan] == ["bitirme_raporu.txt"], acilan)
R("klasörünü aç"); bak("klasörünü aç", len(gosterilen) == 1)
r = R("ikincisini aç"); bak("listede yoksa söyler", "1 dosya" in r.speak, r)
r = R("fatura pdf'i nerede"); bak("pdf bulur", r and "fatura" in r.speak, r)
r = R("son indirdiğim dosyayı aç"); bak("son indirilen", acilan[-1].name == "fatura.pdf", r)
yap(ind / "kur.exe", "MZ")
r = R("son indirdiğim dosyayı aç")
bak("çalıştırılabilir açılmaz", acilan[-1].name == "fatura.pdf" and gosterilen[-1].name == "kur.exe" and "açmadım" in r.speak, r)
r = R("son indirdiğim pdf'i özetle")
bak("pdf belge olarak gider", s.cagri[-1][4] == "application/pdf" and s.cagri[-1][2].startswith(b"%PDF"), r)
s.cevap = Cevap(ok=False); r = R("onu özetle"); bak("pdf okunamazsa söyler", "PDF'i okuyamıyorum" in r.speak, r)
s.cevap = Cevap(); s.cagri.clear()
yap(ind / "sirlar notu.txt", "wifi parolası 12345"); r = R("son indirdiğim dosyayı özetle")
bak("gizli içerik gönderilmez", not s.cagri and "göndermedim" in r.speak, r)
yap(ind / "gizli.pdf", "%PDF-1.4 stream\n(parola: abc123)\nendstream"); r = R("son indirdiğim pdf'i özetle")
bak("pdf içinde gizli gönderilmez", not s.cagri and "göndermedim" in r.speak, r)
# tarih
simdi = datetime(2026, 12, 24, 12)
def ay(p, gun):
    t = (simdi - timedelta(days=gun)).timestamp()
    return (p, t)
tara = d.tara
d.tara = lambda y=None: [ay(ind / "yeni.pdf", 1), ay(ind / "gecen.pdf", 7), ay(ind / "eski.pdf", 40), ay(ind / "a.docx", 7)]
bak("geçen haftaki pdf", [p.name for p in d.ara("geçen haftaki pdfi", simdi)] == ["gecen.pdf"], d.ara("geçen haftaki pdfi", simdi))
bak("dünkü", [p.name for p in d.ara("dünkü dosyayı", simdi)] == ["yeni.pdf"])
d.tara = tara
# office
def zyap(ad, uyeler):
    p = ind / ad
    with zipfile.ZipFile(p, "w") as z:
        for a, x in uyeler.items():
            z.writestr(a, x)
    return p
bak("docx", d.metin(zyap("a.docx", {"word/document.xml": "<w:p><w:t>Bir</w:t></w:p><w:p><w:t>İki</w:t></w:p>"})) == "Bir\nİki")
bak("pptx sırası", d.metin(zyap("a.pptx", {"ppt/slides/slide10.xml": "<a:p>on</a:p>", "ppt/slides/slide2.xml": "<a:p>iki</a:p>"})).split() == ["iki", "on"])
x = d.metin(zyap("a.xlsx", {"xl/sharedStrings.xml": "<si><t>Ad</t></si>",
                            "xl/worksheets/sheet1.xml": '<row><c r="A1" t="s"><v>0</v></c><c r="B1"><v>42</v></c></row>'}))
bak("xlsx", x.split() == ["Ad", "42"], x)
bak("bozuk docx", d.metin(yap(ind / "b.docx", "zip değil")) is None)
for c in ["onu açma", "ilkini özetleme", "bitirme raporunu bulma", "raporu nasıl bulurum", "youtube'da rapor videosu bul",
          "telefonumu bul", "panodaki metni özetle", "mailimdeki dosyayı bul", "klasörünü açma", "ekrandaki pdf'i özetle",
          "son indirdiğim dosyayı açma"]:
    r = R(c); bak(f"olumsuz: {c}", not r or r.intent != "dosya", r)
d.son_yaz([], 0); s.cagri.clear()
for c in ["bu belgeyi özetle", "pdf'i özetle"]:
    bak(f"liste yokken belirsiz özet gönderilmez: {c}", R(c) is None and not s.cagri)
r = R("indirilenleri aç"); bak("eski klasör komutu bozulmadı", r and r.intent == "klasor", r)
k.misafir(True); r = R("bitirme raporunu bul"); k.misafir(False)
bak("misafirde dosya adı okunmaz", r.speak == "Ekrana yazdım.", r)

# ── Köprü: PDF belge bloğu, görsel aynı ──
import json  # noqa: E402
import importlib  # noqa: E402
importlib.reload(cb)
gelen = []
class P:
    stdout = stderr = b""
    returncode = 1
cb.subprocess.run = lambda *a, **kw: gelen.append(json.loads(kw["input"])) or P()
kp = cb.ClaudeBridge.__new__(cb.ClaudeBridge)
kp._tek_args, kp.workdir = (lambda *a: []), "."
for tur, beklenen in (("application/pdf", "document"), ("image/png", "image")):
    kp._run_tek("s", "i", b"x", "", 1, "t", tur)
    bak(f"köprü bloğu {beklenen}", gelen[-1]["message"]["content"][0]["type"] == beklenen)
print("HATALI:", bad); sys.exit(1 if bad else 0)
