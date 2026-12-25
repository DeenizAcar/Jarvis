"""PC kurulum dosyası (kurulum/) ve `jarvis-service.exe --hud`. Pencere açılmaz, servis başlamaz."""

import logging
import os
import re
import sys
import tempfile
from pathlib import Path

os.environ["JARVIS_NO_SCHEDULER"] = "1"
os.environ.setdefault("JARVIS_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

import urllib.request  # noqa: E402

from jarvis import service  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
hata = 0


def bak(ad: str, kosul: bool) -> None:
    global hata
    hata += not kosul
    print("OK  " if kosul else "HATA", ad)


# --- --hud ---
class Olay:
    already_running = True

    def wait(self, _sn):
        return True  # durdurma istendi: gözetmen döngüsü hemen biter


class Cevap:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class Cocuk:
    pid, stdout, returncode = 1, [], 0

    def poll(self):
        return None


acilan, dogan = [], []
service._setup_logging = lambda: logging.getLogger("test")
service._StopEvent = Olay
service.open_hud = lambda greet=False: acilan.append(greet) or True
service._spawn = lambda: dogan.append(1) or Cocuk()
service._kill_tree = lambda _c: None
service._enter_kill_on_close_job = lambda: 1
urllib.request.urlopen = lambda *_a, **_k: Cevap()


class Hemen:  # iş parçacığı yerine hemen çalıştır
    def __init__(self, target, args=(), **_k):
        self.is_ = lambda: target(*args)

    def start(self):
        self.is_()

    def join(self, _sn=None):
        pass


service.threading = type("T", (), {"Thread": Hemen})


def calistir(calisiyor: bool, *arg: str) -> int:
    acilan.clear(), dogan.clear()
    Olay.already_running, sys.argv = calisiyor, ["jarvis-service", *arg]
    return service.main()


bak("servis açıkken --hud: yalnız HUD açılır, ikinci servis başlamaz", calistir(True, "--hud") == 0 and acilan == [False] and not dogan)
bak("servis açıkken düz çalıştırma: hiçbir şey açılmaz", calistir(True) == 0 and not acilan and not dogan)
bak("servis kapalıyken --hud: servis başlar, HUD özet okumadan açılır", calistir(False, "--hud") == 0 and acilan == [False] and dogan == [1])
bak("servis kapalıyken düz çalıştırma: pencere açılmaz", calistir(False) == 0 and not acilan and dogan == [1])

# --- kurulum dosyaları ---
for ad in ("kur.ps1", "durdur.ps1", "derle.ps1"):
    bak(f"{ad} ASCII (PowerShell 5.1)", (REPO / "kurulum" / ad).read_bytes().isascii())
iss = (REPO / "kurulum" / "jarvis.iss").read_text(encoding="utf-8-sig")
silinen = "\n".join(re.findall(r'^Type: \w+; Name: "([^"]+)"', iss, re.M))
bak("güncelleme ve kaldırma hafızaya, ayara sormadan dokunmaz", silinen and not re.search(r"\\server$|\\data|config\.toml|\{app\}$", silinen, re.M))
bak("kaynak kod klasörünün üstüne kurmaz", "KlasorHatasi(ExpandConstant('{app}'))" in iss)
bak("masaüstündeki Jarvis kısayolunun üstüne yazmaz", bool(re.search(r'Tasks: masaustu; Check: MasaustuBos$', iss, re.M)))
bak("kaldırırken hafıza silme sorusunda varsayılan: kalsın", "MB_DEFBUTTON2" in iss and "IDNO) = IDYES" in iss)
bak("hiçbir betikte sabit repo yolu yok", not any("GitHub\\Jarvis" in p.read_text(encoding="utf-8", errors="replace")
    for p in [REPO / "Jarvis.bat", *(REPO / "scripts").glob("*.ps1"), *(REPO / "kurulum").glob("*.ps1")]))
bak("örnek ayarda kur.ps1'in kapattığı satır duruyor", bool(re.search(r"(?m)^hud_on_login = true ", (REPO / "server/config.example.toml").read_text(encoding="utf-8"))))

print("TAMAM" if not hata else f"{hata} HATA")
sys.exit(1 if hata else 0)
