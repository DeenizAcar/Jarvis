"""PC kamerası, bakım, uygulama süresi.   uv run python tests/test_pcbeceri.py

Her şey sahte: kamera açılmaz, kayıt defteri yazılmaz, temizlik yalnız geçici test klasöründe.
"""
import os, sys, tempfile, time
from datetime import date, timedelta
from pathlib import Path
os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")
from jarvis.storage import db  # noqa: E402
if hasattr(db, "init_db"):
    db.init_db()
import av  # noqa: E402
import numpy as np  # noqa: E402
from jarvis.brain import claude_bridge as cb  # noqa: E402
from jarvis.modules import bakim, kamera, sure, ultron  # noqa: E402
from jarvis.router import ek_pc, intents, pending  # noqa: E402
bad = 0
def bak(ad, ok, ek=""):
    global bad
    bad += not ok
    print("OK  " if ok else "FAIL", ad, "" if ok else ek)
def R(t, **k):
    r = intents.route(t, **k)
    return r
def niyet(t):
    for ad, p, _ in ek_pc.INTENTS:
        if p.search(intents._clean(t)):
            return ad

# ── Kalıplar ──
for t, n in [("elimdeki ne", "kamera"), ("Jarvis, kameraya bak", "kamera"), ("kameradan bak, bu kitap ne", "kamera"),
             ("elimde ne var", "kamera"), ("geçici dosyaları temizle", "bakim"), ("açılışta neler açılıyor", "acilis"),
             ("Discord açılışta açılmasın", "acilis"), ("Steam'i açılışta yine açılsın", "acilis"),
             ("geri dönüşüm kutusunu boşalt", "bakim"), ("bugün en çok neye baktım", "sure"),
             ("bugün ne kadar chrome kullandım", "sure"), ("bu hafta ne kadar oyun oynadım", "sure"),
             ("süre takibini kapat", "sure"), ("süre kayıtlarını sil", "sure")]:
    bak(f"kalıp: {t}", niyet(t) == n, niyet(t))
for t in ["elimde ne kadar para var", "kameraya bakma", "kameraya bak deme sakın", "kamera ayarlarını aç",
          "elimdeki ödevler neler", "geçici dosyaları temizleme", "geçici dosyalar nedir", "açılışta müzik çal",
          "geri dönüşüm kutusunu boşaltma", "geri dönüşüm kutusunu aç", "bugün en çok neye üzüldüm",
          "süre kayıtlarını silme", "discord açılmasın", "takvimde neler var", "notlarımı temizle"]:
    bak(f"kalıp değil: {t}", niyet(t) is None, niyet(t))

# ── Kamera ──
bak("test modunda kamera açılmaz", kamera.kare()[0] is None)
giden = []
class Kopru:
    def tek(self, sistem, istem, png=None, araclar="", sure=90, tur="image/png"):
        giden.append((sistem, istem, png, tur))
        return cb.BrainReply(ok=True, speak="bir kalem", display="Elinde bir kalem var.")
cb.kopru = lambda: Kopru()
gercek = kamera.kare
kamera.kare = lambda: (b"JPEG", "")
r = R("Jarvis, elimdeki ne")
bak("kare Claude'a gider", r.intent == "kamera" and r.speak == "bir kalem" and giden[0][2:] == (b"JPEG", "image/jpeg"), r)
bak("FOTO istemi", "bilgisayar kamerasıyla" in giden[0][0] and "talimat" in giden[0][0] and "elimdeki ne" in giden[0][1])
giden.clear(); r = R("kameraya bak", from_model=True)
bak("Claude kamerayı sormadan açamaz", not giden and pending.peek()["kind"] == "kamera", r)
R("evet"); bak("evet deyince bakar", len(giden) == 1)
giden.clear(); R("kameraya bak", phone=True); bak("telefondan PC kamerası açılmaz", not giden)
kamera.kare = lambda: (None, kamera.MESGUL)
bak("hata Türkçe söylenir", R("kameraya bak").speak == kamera.MESGUL and not giden)
kamera.kare = gercek
f = av.VideoFrame.from_ndarray(np.full((120, 160, 3), 128, np.uint8), format="rgb24")
j = kamera.jpeg(f)
bak("JPEG bellekte üretilir", j[:2] == b"\xff\xd8" and j[-2:] == b"\xff\xd9", j[:8])

# ── Geçici dosya temizliği (yalnız test klasöründe) ──
kok = Path(tempfile.mkdtemp())
dis = Path(tempfile.mkdtemp())
(dis / "onemli.txt").write_text("x")
def koy(p, boy=10):
    p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b"x" * boy)
for p in ["eski.tmp", "alt/derin/eski.bin", "claude/oturum.json", "Jarvis/veri.db", "claude-12-cwd", "kilitli.log"]:
    koy(kok / p)
junction = os.system(f'cmd /c mklink /J "{kok / "bag"}" "{dis}" >nul 2>&1') == 0
yarin = time.time() + 25 * 3600  # dosyalar 25 saat eskimiş gibi
bak("yeni dosya silinmez", bakim.tara(kok)[0] == [])
dosyalar, _ = bakim.tara(kok, yarin)
adlar = sorted(Path(y).name for y, _ in dosyalar)
bak("korunanlar ve bağ listede yok", adlar == ["eski.bin", "eski.tmp", "kilitli.log"], adlar)
with open(kok / "kilitli.log", "rb"):
    n, bayt, atlanan = bakim._temizle(kok, yarin)
bak("kullanımdaki atlanır", (n, bayt, atlanan) == (2, 20, 1) and (kok / "kilitli.log").exists(), (n, bayt, atlanan))
bak("boşalan klasör gider", not (kok / "alt").exists())
bak("claude/jarvis durur", all((kok / p).exists() for p in ["claude/oturum.json", "Jarvis/veri.db", "claude-12-cwd"]))
bak("junction izlenmez", junction and (dis / "onemli.txt").exists() and (kok / "bag").exists(), junction)
bak("test modunda gerçek TEMP silinmez", bakim.temizle() == (0, 0, 0))
bak("boyut yazımı", bakim.boyut(1536 * 1024 * 1024) == "1,5 GB" and bakim.boyut(2048) == "2 KB")

# ── Onaylar ──
silindi = []
bakim.temp_koku = lambda: kok
bakim.tara = lambda k, simdi=None: ([("a", 5 << 20)], [])
bakim.temizle = lambda: silindi.append("temp") or (1, 5 << 20, 0)
r = R("Jarvis, geçici dosyaları temizle")
bak("Jarvis modunda önce yer söylenip sorulur", "5 MB" in r.speak and "?" in r.speak and not silindi, r.speak)
R("hayır"); bak("hayır: silinmez", not silindi and not pending.peek())
R("geçici dosyaları temizle"); r = R("evet"); bak("evet: silinir", silindi == ["temp"] and "5 MB" in r.speak, r)
silindi.clear(); r = R("Ultron, geçici dosyaları temizle")
bak("Ultron doğrudan yapar", silindi == ["temp"] and not pending.peek(), r)
silindi.clear(); R("geçici dosyaları temizle", from_model=True)
bak("Claude'un cümlesi de Ultron'da sorulmaz (25 Ara)", silindi == ["temp"] and not pending.peek()); silindi.clear()
pending.clear(); ultron.gec(False)
bakim.cop_durumu = lambda: (3, 2048)
bakim.cop_bosalt = lambda: silindi.append("cop") or True
r = R("geri dönüşüm kutusunu boşalt"); bak("kutu: sorulur", "3 öğe" in r.speak and not silindi, r.speak)
R("evet"); bak("kutu: boşaltılır", silindi == ["cop"])
bakim.cop_durumu = lambda: (0, 0)
bak("boş kutu", "zaten boş" in R("çöp kutusunu boşalt").speak)

# ── Açılış ──
G = [{"tur": "Run", "ad": "Discord", "komut": "d.exe", "acik": True},
     {"tur": "Run", "ad": "Steam", "komut": "steam.exe", "acik": False},
     {"tur": "Run", "ad": "ut", "komut": "u.exe", "acik": True},
     {"tur": "StartupFolder", "ad": "Jarvis HUD.lnk", "komut": "x", "acik": True}]
bakim.girdiler = lambda: [dict(g) for g in G]
yazilan = []
bakim.acilis_yaz = lambda *a: yazilan.append(a) or True
r = R("açılışta neler açılıyor")
bak("liste", "Discord" in r.speak and "uTorrent" in r.speak and "Steam" in r.display and "Steam" not in r.speak, r.display)
r = R("Discord açılışta açılmasın"); bak("kapatma sorulur", "?" in r.speak and not yazilan, r.speak)
R("evet"); bak("kapatılır", yazilan == [("Run", "Discord", False)], yazilan)
yazilan.clear(); R("Steam'i açılışta yine açılsın"); R("evet"); bak("yine açılır", yazilan == [("Run", "Steam", True)], yazilan)
yazilan.clear(); R("açılışta utorrent açılmasın"); R("evet"); bak("dostça adla bulunur", yazilan == [("Run", "ut", False)], yazilan)
yazilan.clear(); r = R("Ultron, jarvis hud açılışta açılmasın")
bak("Jarvis kendini kapatmaz", not yazilan and "Kendimi" in r.speak, r.speak)
r = R("Ultron, spotify açılışta açılmasın"); bak("listede yok", not yazilan and "yok" in r.speak, r.speak)
ultron.gec(False)

# ── Süre ──
bak("program adı", sure.program(r"C:\x\chrome.exe") == "chrome")
bak("oyun yolu", sure.program(r"D:\Steam\steamapps\common\Hollow Knight\hk.exe") == "*Hollow Knight")
bak("Wallpaper Engine oyun değil", sure.program(r"D:\steamapps\common\wallpaper_engine\wallpaper64.exe") == "wallpaper64")
bak("başlatıcı oyun değil", not sure.program(r"C:\Riot Games\Riot Client\RiotClientServices.exe").startswith("*"))
bak("kilit ekranı sayılmaz", sure.program(r"C:\Windows\LockApp.exe") is None)
on, bos = [r"C:\x\chrome.exe"], [False]
sure.ondeki = lambda: on[0]
sure.bosta = lambda: bos[0]
yazma = []
db_kv_set = db.kv_set
db.kv_set = lambda k, v: (yazma.append(k), db_kv_set(k, v))
for _ in range(72):
    sure.ornek(5)
bak("örnekte veritabanına yazılmaz", "sure" not in yazma, yazma)
on[0] = r"D:\steamapps\common\Balatro\Balatro.exe"
for _ in range(24):
    sure.ornek(5)
bos[0] = True; sure.ornek(5000); bos[0] = False
sure.yaz(); db.kv_set = db_kv_set
r = R("bugün ne kadar chrome kullandım"); bak("chrome süresi", r.speak == "Bugün Chrome: 6 dakika.", r.speak)
r = R("chrome'u bugün ne kadar kullandım"); bak("ekli söyleyiş", "6 dakika" in r.speak, r)
r = R("bugün en çok neye baktım"); bak("en çok", "Chrome" in r.speak and "Balatro" in r.display, r.display)
r = R("bu hafta ne kadar oyun oynadım"); bak("oyun süresi", "2 dakika" in r.speak and "Chrome" not in r.display, r.display)
bak("bilinmeyen şey süre sorusu değil", R("bugün ne kadar su kullandım") is None)
bak("kullanılmayan program", "görmedim" in R("bugün ne kadar spotify kullandım").speak)
R("süre takibini kapat"); sure.ornek(600); sure.yaz()
bak("kapalıyken sayılmaz", sure.toplam(date.today(), date.today())["*Balatro"] == 120)
R("süre takibini aç"); bak("yeniden açılır", sure.acik())
sure._birikim[(date.today() - timedelta(days=40)).isoformat()] = {"chrome": 1}
sure.yaz(); bak("30 günden eskisi atılır", min(sure._oku()) >= (date.today() - timedelta(days=29)).isoformat())
r = R("süre kayıtlarını sil"); bak("silme sorulur", "?" in r.speak and sure._oku(), r.speak)
R("evet"); bak("silinir", not sure._oku())
sys.stdout.flush()
print("HATALI:", bad, flush=True); os._exit(bool(bad))
