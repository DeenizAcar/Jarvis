"""Ultron modu: yalnız ödeme sorulur, 30 dk sonra döner, ses, renk, söz kesme.   uv run python tests/test_mod.py"""
import os, sys, tempfile, time
os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")
from jarvis.storage import db  # noqa: E402
if hasattr(db, "init_db"):
    db.init_db()
from jarvis.agent import apps, core  # noqa: E402
from jarvis.brain import claude_bridge as cb  # noqa: E402
from jarvis.modules import kisisel, kure, pc, posta, ultron  # noqa: E402
from jarvis.router import intents, pending  # noqa: E402
from jarvis.voice import wake  # noqa: E402
bad = 0
def bak(ad, ok, ek=""):
    global bad
    bad += not ok
    print("OK  " if ok else "FAIL", ad, "" if ok else ek)
R = intents.route
giden = []
kure._yolla = lambda **k: giden.append(k)

# ── Mod komutları ──
for c in ("ultron moduna geç", "Jarvis, Ultron moduna geç.", "Ultron'a geç", "ultron modunu aç", "ultron moduna geçer misin"):
    bak(f"aç: {c}", ultron.komut(c) is True, ultron.komut(c))
for c in ("Jarvis'e dön", "jarvis moduna dön", "Ultron modunu kapat", "Ultron, Jarvis'e geri dön", "ultrondan çık"):
    bak(f"kapat: {c}", ultron.komut(c) is False, ultron.komut(c))
for c in ("age of ultron izle", "ultron kim", "jarvis saat kaç", "jarvis", "youtube ultron modu nedir", "oyun modu", "jarvis nasıl yapılır"):
    bak(f"mod değil: {c}", ultron.komut(c) is None, ultron.komut(c))
bak("varsayılan Jarvis", not ultron.aktif() and ultron.renk() == "mavi")
bak("Claude modu açamaz", (R("ultron moduna geç", from_model=True) or True) and not ultron.aktif())

# ── Risk: Jarvis sorar, Ultron yalnız ödemede sorar ──
D = lambda ad, tur="Button": ({"action": "click", "risk": "none"}, {"name": ad, "type": tur})
W = lambda baslik: {"window": {"title": baslik, "process": "chrome"}, "focus": {}}
def risk(ad, baslik="Sayfa - Google Chrome", **k):
    a, h = D(ad)
    return core.risk_of({**a, **k}, h, W(baslik), "görev")
bak("Jarvis: Sil sorulur", bool(risk("Sil")))
bak("Jarvis: Gönder sorulur", bool(risk("Gönder")))
R("ultron moduna geç")
bak("Ultron açıldı", ultron.aktif() and ultron.renk() == "kırmızı")
for ad in ("Sil", "Gönder", "Yükle", "Paylaş", "Evet", "Kabul et", "Oturumu kapat", "Install", "Send", "Sepete ekle"):
    bak(f"Ultron sormaz: {ad}", risk(ad) is None, risk(ad))
bak("Ultron: modelin gönderme onayı sorulmaz", risk("Gönder", risk="confirm", risk_reason="mesaj gönderme") is None)
bak("Ultron: YouTube Abone ol sorulmaz", risk("Abone ol", "Kanal - YouTube - Google Chrome") is None)
for ad in ("Öde", "Satın al", "Siparişi tamamla", "Pay now", "Buy now", "Sepeti onayla", "Place order", "Para gönder", "Abone ol", "Şimdi satın al", "Checkout", "Ödeme yap", "Bağış yap"):
    bak(f"Ultron sorar: {ad}", bool(risk(ad)))
for ad in ("Onayla", "Devam", "Evet"):
    bak(f"Ultron ödeme sayfasında sorar: {ad}", bool(risk(ad, "Ödeme - Mağaza - Google Chrome")), risk(ad, "Ödeme - Mağaza"))
bak("Ultron ödeme sayfasında Enter sorar", bool(core.risk_of({"action": "key", "keys": "enter"}, None, W("Checkout"), "")))
bak("Ultron sohbette Enter sormaz", core.risk_of({"action": "key", "keys": "enter"}, None, W("WhatsApp"), "") is None)
bak("Ultron: modelin ödeme onayı sorulur", bool(risk("Tamam", risk="confirm", risk_reason="ödeme: siparişi tamamla")))

# ── Güç, kapatma, not, ajan: sorulmaz ──
yap = []
intents._do_power, eski = (lambda a: yap.append(a) or intents._say("pc_guc", "Tamam, kapatıyorum.")), intents._do_power
r = R("bilgisayarı kapat")
bak("Ultron: kapatma sorulmaz", yap == ["kapat"] and r.speak == "Kapatıyorum.", (yap, r))
apps.count_windows, apps.close_app = (lambda n: ("Chrome", 3)), (lambda n: apps.Kapanis("Chrome", 3))
bak("Ultron: çok pencere sorulmadan kapanır", R("chrome kapat").speak.startswith("Kapattım"))
kisisel.ekle("dolap kodu mavi klasörde")
bak("Ultron: not sorulmadan silinir", R("dolap notunu sil").speak.startswith("Sildim") and not kisisel.notlar())
basla = []
core.start, eski_start = (lambda t, **k: basla.append(t) or "Başlıyorum."), core.start
R("bilgisayarda not defterini aç", from_model=True)
bak("Ultron: Claude'un ekran görevi sorulmaz", len(basla) == 1 and not pending.peek(), basla)
bak("Ultron hitabı atılır", R("Ultron, saat kaç").intent == "saat")
R("jarvise dön")
bak("Jarvis'e döndü", not ultron.aktif())
yap.clear(); R("bilgisayarı kapat")
bak("Jarvis: kapatma sorulur", yap == [] and (pending.peek() or {}).get("kind") == "power")
bak("Ultron diye başlayınca Ultron", R("Ultron, saat kaç").intent == "saat" and ultron.aktif())
R("bugün günlerden ne"); bak("ad söylenmezse mod kalır", ultron.aktif())
bak("Jarvis diye başlayınca Jarvis", R("Jarvis, saat kaç").intent == "saat" and not ultron.aktif())
bak("yalnız Ultron deyince geçer", R("Ultron") is not None and ultron.aktif())
bak("yalnız Jarvis deyince döner", R("Hey Jarvis") is not None and not ultron.aktif())
for c in ("dün Ultron'u izledik", "saat kaç Ultron", "ultronun rengi ne"):
    R(c) if c.startswith("saat") else None
    bak(f"başta değilse geçmez: {c}", not ultron.hitap(c) and not ultron.aktif())
R("Ultron saat kaç", from_model=True); bak("Claude adla da açamaz", not ultron.aktif())
from jarvis.voice.kulak import _hitapli
bak("dinleme adı taşır", _hitapli("Ultron ışığı aç", "ışığı aç") == "Ultron, ışığı aç" and _hitapli("ışığı aç", "ışığı aç") == "ışığı aç" and _hitapli("Jarvis?", "") == "Jarvis")
intents._do_power, core.start = eski, eski_start

# ── Süre ──
ultron.gec(True)
bak("29 dk sonra sürer", ultron.aktif(time.time() + 29 * 60))
bak("31 dk sonra Jarvis", not ultron.aktif(time.time() + 31 * 60) and not ultron.aktif())

# ── Mail ──
gitti = []
class M:
    def append(self, *a): gitti.append("taslak"); return "OK", None
posta._ac, posta._kapat, posta._taslak_klasoru = (lambda: M()), (lambda m: None), (lambda m: "T")
posta.get_secret = lambda k: "ben@x.com"
posta._claude = lambda s, i: cb.BrainReply(True, "özet", "gövde")
posta._gonder = lambda m: gitti.append(("gitti", m["To"]))
R("ali@x.com adresine mail gönder yarın gelemem")
bak("Jarvis: mail taslak kalır", gitti == ["taslak"], gitti)
ultron.gec(True); gitti.clear()
r = R("ali@x.com adresine mail gönder yarın gelemem")
bak("Ultron: mail gider", gitti == [("gitti", "ali@x.com")] and "Gönderdim" in r.speak, (gitti, r))
gitti.clear(); R("mail taslağı yaz hocaya ek süre sor")
bak("Ultron: taslak de deyince taslak", gitti == ["taslak"], gitti)
bak("adres yoksa göndermez", R("ayşeye mail gönder merhaba") is None)

# ── Karakter, istem, hazır cevap ──
bak("karakter soruya eklenir, talimat değişmez", "ULTRON" in cb.mod_istemi() and cb.sistem() == cb.SYSTEM_PROMPT)
bak("hazır cevap sadeleşir", ultron.sade("Tamam, ışığı açtım Deniz.") == "Işığı açtım.", ultron.sade("Tamam, ışığı açtım Deniz."))
ultron.gec(False)
bak("Jarvis karakteri", "ULTRON" not in cb.mod_istemi() and "Jarvis" in cb.mod_istemi())

# ── Renk ──
bak("renk seçilir", R("küreyi mor yap").intent == "renk" and ultron.renk() == "mor" and ultron.durum()["renkler"] == list(ultron.RENKLER["mor"]))
bak("çıplak renk yok", (R("kırmızı yap") or intents._say("x", "")).intent != "renk")
bak("küreye renk gitti", any("renk" in k for k in giden))
R("jarvisin rengini mavi yap")
bak("maviye dönüş", ultron.renk() == "mavi")

# ── Söz kesme ──
okunan = "Bugün hava açık. İstersen dur diyebilirsin, yarın yağmur var."
for t, b in (("dur", (False, "")), ("sus", (True, "")), ("Yeter artık.", (True, "")), ("Jarvis dur", (True, "")), ("tamam yeter", (True, "")),
             ("yarın yağmur var", (False, "")), ("bugün hava", (False, "")), ("anne geldi mi", (False, "")), ("Jarvis, saat kaç?", (True, "saat kaç?"))):
    bak(f"kes: {t}", wake.kes(t, okunan) == b, wake.kes(t, okunan))
bak("kes: dur (metinde yok)", wake.kes("Dur.", "Hava açık.") == (True, ""))

# ── Hitap ──
bak("Ultron ile başlayan duyulur", wake.addressed("Ultron, ışığı aç") == (True, "ışığı aç"), wake.addressed("Ultron, ışığı aç"))
bak("Ultron moduna geç duyulur", wake.addressed("Jarvis, ultron moduna geç")[0] and ultron.komut(wake.addressed("Jarvis, ultron moduna geç")[1]) is True)
bak("Jarvis'e dön duyulur", wake.addressed("Jarvis'e dön") == (True, "Jarvis'e dön"), wake.addressed("Jarvis'e dön"))
bak("Ultron'dan bahsetme", not wake.addressed("dün akşam Ultron'u izledik")[0])
bak("film adı", not wake.addressed("Avengers Age of Ultron filmi güzeldi")[0])

# ── Ses efekti ──
import io
import av, numpy as np
from jarvis.voice import efekt
t = np.arange(44100) / 44100
x = (0.4 * np.sin(2 * np.pi * 200 * t)).astype(np.float32)
y = efekt.isle(x)
f = np.fft.rfftfreq(len(y), 1 / 44100)[np.abs(np.fft.rfft(y)).argmax()]
bak("ses kalınlaştı", 170 < f < 185 and abs(np.abs(y).max() - 0.9) < 0.01, f)
b = io.BytesIO()
with av.open(b, "w", format="mp3") as c:
    s = c.add_stream("libmp3lame", rate=44100); s.layout = "mono"; s.format = "fltp"
    for i in range(0, 44100, 1152):
        k = av.AudioFrame.from_ndarray(x[None, i:i + 1152].copy(), format="fltp", layout="mono"); k.sample_rate, k.pts = 44100, i
        c.mux(s.encode(k))
    c.mux(s.encode(None))
t0 = time.time(); m = efekt.ultron(b.getvalue())
bak("mp3 → Ultron mp3", len(m) > 5000 and m[:2] in (b"ID", b"\xff\xfb"), (len(m), m[:3]))
print("efekt süresi", round((time.time() - t0) * 1000), "ms")
sys.stdout.flush()
if bad: print(bad, "HATA")
os._exit(bool(bad))
