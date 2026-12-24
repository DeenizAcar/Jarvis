"""Uydurma metin süzgeci (jarvis/voice/uydurma.py) ve bütün dinleme yollarında çalıştığı. Whisper, Wispr sahte; ses/ağ yok.

    uv run python tests/test_uydurma.py
"""
import os, sys, tempfile
from types import SimpleNamespace

os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

import numpy as np  # noqa: E402

from jarvis.voice import kulak, stt  # noqa: E402
from jarvis.voice.uydurma import temizle  # noqa: E402

bad = 0


def check(ad, got, want):
    global bad
    ok = got == want
    bad += not ok
    print("OK  " if ok else "FAIL", ad, "" if ok else f"→ {got!r} beklenen {want!r}")


YT = " ".join(["YouTube"] * 200)
for t, w in [
    # Gerçek kayıtlardan
    ("www.feyyaz.tv", ("", False)), (YT, ("", False)), ("IŞIĞIM" + "Ğ" * 100, ("", False)),
    ("İzlediğiniz için teşekkür ederim.", ("", False)),
    # Uydurma kuyruk atılır, komut kalır
    ("Işığı kapat. İzlediğiniz için teşekkürler.", ("Işığı kapat.", False)),
    ("Jarvis, ışığı aç. www.feyyaz.tv", ("Jarvis, ışığı aç.", False)),
    ("Jarvis, ışığı aç " + YT, ("Jarvis, ışığı aç", True)),
    (" ".join(["bir şey var mı"] * 20) + " bir şey", ("", False)),
    ("Altyazı M.K.", ("", False)), ("Abone olmayı unutmayın!", ("", False)),
    ("Bir sonraki videoda görüşmek üzere.", ("", False)), ("haha" * 10, ("", False)),
    ("YouTube YouTube YouTube YouTube YouTube", ("YouTube", True)),
    # İnsanın gerçekten yaptığı tekrar
    ("dur dur dur dur", ("dur", False)), ("Dur, dur, dur, dur, dur, dur, dur, dur, dur!", ("Dur,", False)),
    ("Jarvis Jarvis Jarvis Jarvis", ("Jarvis", False)),
    # Dokunulmayanlar
    *[(x, (x, False)) for x in (
        "Jarvis, saat kaç?", "evet evet evet", "çok çok teşekkürler", "github.com'a git", "www.github.com'u aç", "altyazıları aç",
        "teşekkür ederim", "bana 1000000 lira", "5 5 5 5 5 5 5 5 5", "YouTube YouTube aç", "hmmmm olabilir",
        "Mert'e izlediğiniz için teşekkürler yaz", "kanalıma nasıl abone toplarım", "ışığı aç, sonra ışığı kapat, sonra ışığı aç", "")],
]:
    check(repr(t[:60]), temizle(t), w)

# stt.transcribe ve stt.parca: HUD, kulak, telefon ve ders buradan geçer
soz = {"t": ""}
stt._ensure = lambda *a, **k: SimpleNamespace(transcribe=lambda *a, **k: ([SimpleNamespace(text=soz["t"], avg_logprob=-0.2)], None))
stt._decode = lambda d: (np.zeros(16000, "float32"), 0.5, -20.0)
for t, w in [("www.feyyaz.tv", ("", False)), (YT, ("", False)), ("YouTube " * 5, ("YouTube", True)), ("Işığı kapat. İzlediğiniz için teşekkürler.", ("Işığı kapat.", False))]:
    soz["t"] = t
    r = stt.transcribe(b"x", False)
    check("transcribe " + t[:25], (r.text, r.unsure), w)
soz["t"] = "Kalıtım genlerle aktarılır. " + YT
check("ders parçası", stt.parca(np.full(16000, 0.6, "float32")), "Kalıtım genlerle aktarılır.")

# Kulak: takip penceresinde uydurma göreve gitmez, gerçek ek söz gider; Tab'da Wispr'ın yazısı da süzülür
yapilan = []
kulak.ses.soyle = lambda *a, **k: None
kl = kulak.Kulak(cevapla=lambda k: yapilan.append(k) or ("tamam", "tamam"))
for t in ("www.feyyaz.tv", YT, "YouTube " * 5):
    soz["t"] = t
    kl.isle(np.zeros(16000, "float32"), "takip")
check("takipte uydurma komut olmaz", yapilan, [])
soz["t"] = "bir de tarihi yaz"
kl.isle(np.zeros(16000, "float32"), "takip")
check("takipte gerçek söz geçer", yapilan, ["bir de tarihi yaz"])
yapilan.clear()
kl.wispr = SimpleNamespace(al=lambda: YT)
soz["t"] = "saat kaç"
kl.isle(np.zeros(16000, "float32"), "tab")
check("Wispr uydurursa Whisper kullanılır", yapilan, ["saat kaç"])
print(f"\nHATALI: {bad}")
sys.exit(bool(bad))
