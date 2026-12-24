"""Akılda tutma, pano, PC durumu, misafir modu.   uv run python tests/test_kisisel.py"""
import os, sys, tempfile
os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")
from jarvis.storage import db  # noqa: E402
if hasattr(db, "init_db"):
    db.init_db()
from jarvis.modules import kisisel as k  # noqa: E402
from jarvis.router import intents  # noqa: E402
bad = 0
def bak(ad, ok, ek=""):
    global bad
    bad += not ok
    print("OK  " if ok else "FAIL", ad, ek)
R = intents.route
r = R("Aklında tut: arabayı B2'ye park ettim"); bak("ekle", r and r.intent == "akil" and "B2'ye" in r.speak, r)
r = R("wifi şifrem 12345 bunu aklında tut"); bak("şifre saklanmaz", r and "saklamıyorum" in r.speak and len(k.notlar()) == 1, r)
i, d = k.claude_istemi("arabayı nereye park etmiştim"); bak("Claude'a ilgili not gider", d is None and "B2" in i)
i, d = k.claude_istemi("bana bir fıkra anlat"); bak("ilgisiz soruda not gitmez", i == "bana bir fıkra anlat")
R("not al: yarın kitabı götür"); r = R("aklında ne var"); bak("liste", r and "2 not" in r.speak, r)
R("misafir var"); r = R("aklında ne var"); bak("misafir varken okunmaz", r.speak == "Ekrana yazdım." and "B2" in r.display, r)
R("misafir gitti"); bak("misafir gitti", "2 not" in R("aklında ne var").speak)
r = R("araba notunu sil"); bak("silmeden önce sorar", "sileyim mi" in r.speak and "B2" in r.speak and len(k.notlar()) == 2, r)
R("hayır"); bak("hayır → silmez", len(k.notlar()) == 2)
R("araba notunu sil"); R("saat kaç"); bak("araya cümle girince evet silmez", (R("evet"), len(k.notlar()))[1] == 2)
R("araba notunu sil"); r = R("evet"); bak("evet → siler", r and len(k.notlar()) == 1, r)
k.pano = lambda: "Merhaba dünya"
bak("pano oku", R("panoda ne var").speak == "Merhaba dünya")
bak("pano özetle Claude'a gider", R("panoyu özetle") is None and "<pano>" in k.claude_istemi("Panoyu özetle.")[0])
k.pano = lambda: "kart 4111 1111 1111 1111"
bak("panodaki kart gitmez", k.claude_istemi("panoyu özetle")[0] == "" and "okumuyorum" in R("panoda ne var").speak)
r = R("bilgisayar ne durumda"); bak("pc durumu", r and "gigabayt" in r.speak, r)
r = R("en çok ram ne yiyor"); bak("bellek", r and "MB" in r.display, r)
bak("eski komut bozulmadı", R("saat kaç").intent == "saat")
print("HATALI:", bad); sys.exit(1 if bad else 0)
