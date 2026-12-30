"""Whisper'ın bellek bedeli, aşama aşama. Ayrı süreçte yalnız `jarvis.voice.stt` çalışır: sunucu, zamanlayıcı, mikrofon ve bildirim yok, veri klasörü geçici.
`server/` içinden:  .venv/Scripts/python -X utf8 ../scripts/olcum/bellek.py      (~20 sn, ekran kartı kullanır; aynı anda tek kopya)
OLC_CT=int8_float16 hesap türünü dener. Ekran kartı sayısı toplamdan farktır: başka programlar ±100 MB oynatabilir."""
import ctypes, ctypes.wintypes as w, io, os, subprocess, tempfile, time, wave

os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
k, ps = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
k.GetCurrentProcess.restype = w.HANDLE


class PMC(ctypes.Structure):
    _fields_ = [("cb", w.DWORD), ("faults", w.DWORD)] + [(n, ctypes.c_size_t) for n in (
        "peak_ws", "ws", "a", "b", "c", "d", "pagefile", "peak_pagefile", "private")]


ps.GetProcessMemoryInfo.argtypes = [w.HANDLE, ctypes.c_void_p, w.DWORD]


def kart() -> int:
    r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True)
    return int(r.stdout.strip() or -1)


k0 = kart()


def olc(ad: str) -> None:
    c = PMC()
    c.cb = ctypes.sizeof(c)
    ps.GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(c), c.cb)
    print(f"{ad:44s} özel={c.private >> 20:5d} MB  RAM={c.ws >> 20:5d} MB  ekran kartı+={kart() - k0:5d} MB", flush=True)


olc("boş Python")
import jarvis.main  # noqa: E402,F401  (OPENBLAS ayarı burada)
import jarvis.api.app  # noqa: E402,F401
import numpy as np  # noqa: E402
from jarvis.voice import kulak, stt  # noqa: E402

kulak.acik(False)
ayar = stt.load_config()
ayar.voice.stt_compute = os.environ.get("OLC_CT", "float16")
stt.load_config = lambda: ayar
olc("Jarvis içe aktarıldı")
b = io.BytesIO()
with wave.open(b, "wb") as f:
    f.setnchannels(1); f.setsampwidth(2); f.setframerate(16000)
    f.writeframes((np.random.default_rng(0).standard_normal(16000 * 12) * 1600).astype("<i2").tobytes())


def duy(ad: str) -> None:
    t = time.monotonic()
    stt.transcribe(b.getvalue(), False)
    olc(f"{ad} ({(time.monotonic() - t) * 1000:.0f} ms)")


stt.warmup()
olc("açılış ısıtması")
for _ in range(3):
    stt.transcribe(b.getvalue(), False)
duy("çalışırken, 12 sn ses")
if hasattr(stt, "bosta_bak"):  # eski sürümle karşılaştırmak için
    ayar.voice.stt_bosalt_dakika = 0.02
    time.sleep(1.5)
    stt.bosta_bak()
    assert not stt._yuklu()
    time.sleep(1)
    olc("boşta (bosta_bak sonrası)")
    duy("boşaltılmış modelle ilk söz")
    duy("sonraki söz")
