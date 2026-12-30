"""Boşta Whisper'ı ekran kartından indirme (31 Ara). Model, ses ve saat sahte.

    uv run python tests/test_stt_bosalt.py
"""
import os
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
from unittest import mock

os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

import numpy as np  # noqa: E402

from jarvis.modules import ders  # noqa: E402
from jarvis.voice import deneme, kulak, stt, wake  # noqa: E402

bad = 0


def check(ad, kosul):
    global bad
    bad += not kosul
    print("OK  " if kosul else "FAIL", ad)


class Motor:
    """ctranslate2 modelinin kullandığımız üç üyesi."""
    model_is_loaded, yukleme, hata = True, 0, None

    def unload_model(self):
        self.model_is_loaded = False

    def load_model(self):
        if self.hata:
            raise self.hata
        self.model_is_loaded, self.yukleme = True, self.yukleme + 1


class Sahte:
    def __init__(self):
        self.model = Motor()

    def transcribe(self, *a, **k):
        assert self.model.model_is_loaded, "boşaltılmış modelle çözümleme"
        return [SimpleNamespace(text="Jarvis, saat kaç?", avg_logprob=-0.2)], None


cfg = stt.load_config()
cfg.voice.stt_bosalt_dakika = 10
stt.load_config = lambda: cfg
stt._decode = lambda d: (np.zeros(16000, "float32"), 0.5, -20.0)
kulak.acik(False)
simdi = [time.monotonic() + 1000]
stt.time = SimpleNamespace(monotonic=lambda: simdi[0])


def kur(device="cuda"):
    stt._model, stt._device, stt._son, stt._olmadi = Sahte(), device, simdi[0], -1e9
    return stt._model.model


m = kur()
simdi[0] += 599
stt.bosta_bak()
check("süre dolmadan boşaltılmaz", m.model_is_loaded)
simdi[0] += 1
stt.bosta_bak()
check("süre dolunca boşaltılır", not m.model_is_loaded and not stt.status()["loaded"])
check("canlı yazı yükleme başlatmaz", stt.canli(b"") == "" and not m.model_is_loaded)
check("sıradaki söz modeli geri yükler", stt.transcribe(b"", False).text == "Jarvis, saat kaç?" and m.yukleme == 1)
simdi[0] += 599
stt.bosta_bak()
check("ses işi sayacı sıfırlar", m.model_is_loaded)
stt.canli(b"")
simdi[0] += 599
stt.bosta_bak()
check("canlı yazı da ses işidir", m.model_is_loaded)

for ad, yama in {
    "sürekli dinleme açık": lambda: mock.patch.object(kulak, "acik", lambda ac=None: True),
    "HUD dinletiyor": lambda: mock.patch.object(kulak.kulak, "istek_son", simdi[0] - 20),
    "Tab basılı": lambda: mock.patch.object(kulak.kulak, "tab", 1.0),
    "ders kaydı sürüyor": lambda: mock.patch.object(ders, "_kayit", object()),
    "deneme kaydı sürüyor": lambda: mock.patch.object(deneme, "acik", lambda: True),
    "ajan görevi sürüyor": lambda: mock.patch.object(wake, "durdurulacak", lambda: True),
}.items():
    m = kur()
    simdi[0] += 6000
    with yama():
        stt.bosta_bak()
    check(f"{ad}: boşaltılmaz", m.model_is_loaded)
    stt.bosta_bak()
    check(f"{ad}: bitince boşaltılır", not m.model_is_loaded)

m = kur()
simdi[0] += 6000
with stt._lock:  # çözümleme sürüyor
    is_ = threading.Thread(target=stt.bosta_bak, daemon=True)
    is_.start()
    is_.join(5)
    check("çözümleme sırasında boşaltılmaz, beklenmez", m.model_is_loaded and not is_.is_alive())
cfg.voice.stt_bosalt_dakika = 0
stt.bosta_bak()
check("0 = hiç boşaltma", m.model_is_loaded)

# Konuşmadan önce arkada yükleme (testlerde kapı kapalı: asıl fonksiyon çağrılır)
hazirla = stt.hazirla.__wrapped__


def bekle():
    for t in threading.enumerate():
        if t.name == "whisper-hazirla":
            t.join(5)


m.unload_model()
hazirla()
bekle()
check("hazirla geri yükler", m.model_is_loaded and m.yukleme == 1)
hazirla()
bekle()
check("yüklüyken hazirla bir şey yapmaz", m.yukleme == 1)

# Ekran kartı o sırada dolmuşsa işlemciye düşer; işlemcideki model boşaltılınca kart yeniden denenir
denenen = []


def yukle(device):
    denenen.append(device)
    if device == "cuda" and len(denenen) == 1:
        raise RuntimeError("CUDA failed with error out of memory")
    return Sahte()


cfg.voice.stt_device = "auto"
with mock.patch.object(stt, "_load", yukle):
    m.unload_model()
    m.hata = RuntimeError("CUDA failed with error out of memory")
    t = stt.transcribe(b"", False)
    check("geri yüklenemezse işlemciyle duyar", t.text and t.device == "cpu" and denenen == ["cuda", "cpu"])
    check("işlemcideki model tümüyle bırakılır", stt.bosalt() and stt._model is None)
    check("sıradaki söz ekran kartını yeniden dener", stt.transcribe(b"", False).device == "cuda")
with mock.patch.object(stt, "_ensure", side_effect=stt.SttError("yok")) as e:
    stt._model = None
    for _ in range(5):
        hazirla()
        bekle()
    check("başarısız ön yükleme peş peşe denenmez", e.call_count == 1)

print("\nHATALI:", bad)
sys.exit(1 if bad else 0)
