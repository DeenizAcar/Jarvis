"""Sabah önerileri ve kendini geliştirme (claude sahte, git geçici depoda).   uv run python tests/test_gelisim.py"""
import json, os, subprocess, sys, tempfile, time
from datetime import datetime, timedelta
from pathlib import Path
os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp(); os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")
from jarvis.storage import db  # noqa: E402
if hasattr(db, "init_db"): db.init_db()
from jarvis.modules import commands, gelistir as G, kisisel, oneri as O, posta, ultron  # noqa: E402
from jarvis.notify import outbox  # noqa: E402
from jarvis.router.intents import route as R  # noqa: E402
bad = 0
def bak(ad, ok, ek=""):
    global bad
    bad += not ok; print("OK  " if ok else "FAIL", ad, "" if ok else ek)
# ── Öneriler ──
now = datetime.now().replace(hour=8, minute=0, second=0, microsecond=0)
db.kv_set("learn_snapshot", json.dumps({"fetched_at": now.isoformat(), "grades": [], "tests": [],
    "assignments": [{"id": 1, "group": "open", "due": (now + timedelta(hours=15)).isoformat(), "title": "Hafta 12", "course": "Java"}]}))
posta.bagli = lambda: True; posta.liste = lambda *a, **k: [{}] * 3
kisisel.gosterge = lambda: {"disk": 200}
commands.hava_ozet = lambda: {"yagis": 80}
v = O.uret(now); s, d = O.metin(v)
bak("üç öneri: ödev, mail, yağmur", len(v) == 3 and v[0]["is"] == "hatirlat" and "3 okunmamış" in v[1]["metin"] and "şemsiye" in v[2]["metin"], v)
bak("ödev hatırlatması akşam 6", v[0]["an"][11:16] == "18:00", v[0])
bak("söyleyiş", s.startswith("Üç önerim var. Birincisi:") and "hepsini yap" in s, s)
kur = []; commands.add_timer = lambda sn, ne, **k: kur.append((sn, ne))
yarin = (datetime.now() + timedelta(hours=2)).isoformat(timespec="minutes")
v[0]["an"] = yarin; db.kv_set(O.KV, json.dumps({"gun": datetime.now().date().isoformat(), "liste": v}))
r = R("birincisini yap"); bak("birincisini yap hatırlatma kurar", r and kur and "Hafta 12" in kur[0][1], r)
db.kv_set(O.KV, None); bak("öneri yokken karışmaz", O.yap(0) is None)
posta.liste = lambda *a, **k: 1 / 0
bak("bir kaynak bozulsa ötekiler sürer", len(O.uret(now)) == 2)
# ── Kendini geliştirme ──
kok = Path(tempfile.mkdtemp()) / "repo"
for p in ("server/jarvis", "server/tests", "hud"): (kok / p).mkdir(parents=True)
(kok / "server/jarvis/a.py").write_text("x=1\n"); (kok / "server/jarvis/auth.py").write_text("g=1\n")
def g(*a): return subprocess.run(["git", *a], cwd=kok, capture_output=True, text=True, check=True).stdout.strip()
g("init", "-q", "-b", "main"); g("config", "user.email", "t@t"); g("config", "user.name", "t"); g("config", "core.autocrlf", "false"); g("add", "-A"); g("commit", "-qm", "ilk")
G.repo = lambda: kok
haber = []; outbox.push = lambda *a, **k: haber.append(a)
yazilan = {"server/jarvis/b.py": "y=2\n"}; cagri = []
def sahte(istek, k, hata=""):
    cagri.append(hata)
    for yol, m in yazilan.items(): (k / yol).write_text(m)
    return {"ok": True, "ozet": "Zar atabiliyorum.", "nasil": "zar at"}
G._claude = sahte; G.sina = lambda k: ""
class Es:  # iş parçacığı yerine hemen
    def __init__(self, target, **k): self.t = target
    def start(self): self.t()
G.threading = type("T", (), {"Thread": Es, "Lock": G.threading.Lock, "Timer": G.threading.Timer})
r = R("kendine şu özelliği ekle: iki zar at deyince zar atsın")
bak("Jarvis'te önce sorar", "Başlayayım mı" in r.speak and not cagri, r.speak)
r = R("evet"); bak("evet → yazar, hazır olur", G.durum()["durum"] == "hazir" and haber[-1][0] == "Yeni özellik hazır", G.durum())
bak("istek kelimesi kelimesine", "iki zar at deyince" in G.durum()["istek"], G.durum()["istek"])
bak("canlı koda dokunmadı", not (kok / "server/jarvis/b.py").exists())
bak("Claude alamaz", (R("yeni özelliği al", from_model=True) or r).intent != "gelistir" or G.durum()["durum"] == "hazir")
(kok / "server/jarvis/a.py").write_text("x=3\n"); r = R("yeni özelliği al")
bak("kaydedilmemiş değişiklik varken almaz", "kaydedilmemiş" in r.speak and G.durum()["durum"] == "hazir", r.speak)
g("checkout", "-q", "--", "."); r = R("yeni özelliği al")
bak("al → birleşir, dal temizlenir", (kok / "server/jarvis/b.py").exists() and "oz/" not in g("branch") and G.durum()["durum"] == "alindi", r.speak)
r = R("son özelliği geri al"); bak("geri al", not (kok / "server/jarvis/b.py").exists() and "Geri aldım" in r.speak, r.speak)
ultron.gec(True); yazilan = {"server/jarvis/auth.py": "g=2\n"}
r = R("kendine zar atma özelliği ekle"); bak("Ultron sormaz; korumalı dosya reddedilir", G.durum()["durum"] == "hata" and "auth.py" in G.durum()["ozet"], G.durum())
r = R("yeni özelliği sil"); bak("sil", "sildim" in r.speak and "oz/" not in g("branch"), r.speak)
yazilan = {"docs.md": "x"}; R("kendine zar atma özelliği ekle"); bak("izinsiz klasör reddedilir", G.durum()["durum"] == "hata"); R("yeni özelliği sil")
yazilan = {"server/jarvis/c.py": "z=1\n"}; cagri.clear(); G.sina = lambda k: "" if len(cagri) > 1 else "test_x.py: FAIL"
R("kendine zar atma özelliği ekle"); bak("test hatası bir kez geri verilir", G.durum()["durum"] == "hazir" and "FAIL" in cagri[1], cagri)
R("yeni özelliği sil"); ultron.gec(False)
for t in ("kendine iyi bak", "yeni özellikler neler", "bana bir şey öner", "iki çay yap"):
    r = R(t); bak(f"karışmaz: {t}", not r or r.intent not in ("gelistir", "oneri"), r)
print("HATALI:", bad); sys.stdout.flush(); os._exit(bool(bad))
