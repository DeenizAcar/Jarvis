"""Konuşma metni + ses önbelleği testi (23 Ara denetimi). Ağ yok: ElevenLabs/edge sahte.

    uv run python tests/test_speech.py
"""
import os, sys, tempfile
from pathlib import Path

os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

from jarvis.voice import tts  # noqa: E402
from jarvis.voice.speech_text import for_speech, strip_markup  # noqa: E402

bad = 0


def check(name, cond, extra=""):
    global bad
    print(("OK  " if cond else "FAIL"), name, extra if not cond else "")
    bad += 0 if cond else 1


CASES = {
    # anlamı bozulan / yanlış okunan
    "2*3=6": "2 çarpı 3 eşittir 6", "5 > 3": "5 büyüktür 3", "a >= b": "a büyük eşittir b", "C# ödevi": "C şarp ödevi",
    "dosya_adi.py": "dosya adi.py", "[Ödev](https://x.com/a_(b))": "Ödev", "~~eski~~ yeni": "eski yeni",
    "**kalın** ve *eğik*": "kalın ve eğik", "- bir\n- iki": "bir. iki", "| Ders | Not |\n|---|---|\n| Java | 85 |": "Ders, Not. Java, 85",
    "```python\nprint(1)\n```": "(kod ekranda)", "Bekle... geliyor…": "Bekle... geliyor…", "Harika 🎉": "Harika", "🙂": "",
    # sayı, para, tarih, saat
    "Saat 11:30.": "Saat on bir otuz.", "11:30'da dersin var.": "on bir otuzda dersin var.", "Saat 00:00.": "Saat gece on iki.",
    "12:00-13:30 arası": "on iki ile on üç otuz arası", "16:10 ekran oranı": "16:10 ekran oranı", "12:05:30 kaldı": "12:05:30 kaldı",
    "22.12.2026 tarihinde": "22 Aralık 2026 tarihinde", "2026-12-22": "22 Aralık 2026", "1. sınıf": "birinci sınıf",
    "%45 doldu": "yüzde 45 doldu", "%100'e": "yüzde 100'e", "1.234,56 TL": "1234 virgül 56 lira", "₺150": "150 lira",
    "-5 derece": "eksi 5 derece", "5-10 dakika": "5 ila 10 dakika", "25°C": "25 derece", "~5 sn": "yaklaşık 5 saniye",
    # adresler ve kısaltmalar
    "https://learn.ieu.edu.tr/course?id=3#top": "lörn nokta İ E Ü nokta edu nokta tr", "ali@okul.edu": "ali et okul nokta edu",
    "Dr. Ayşe vb.": "Doktor Ayşe ve benzeri", "Ahmet & Mehmet": "Ahmet ve Mehmet",
    # dokunulmaması gerekenler
    "RTX 5060": "RTX 5060", "COVID-19": "COVID-19", "Maç 3:1 bitti": "Maç 3:1 bitti", "Merhaba Deniz, 3 ödevin var.": "Merhaba Deniz, 3 ödevin var.",
    "IP 100.119.168.10": "IP 100.119.168.10", "Oda 101": "Oda 101", "": "",
}
for src, want in CASES.items():
    got = for_speech(strip_markup(src))
    check(repr(src), got == want, f"→ {got!r}, beklenen {want!r}")

# Önbellek: bozuk/boş kayıt kalıcı olmasın, yazılamıyorsa ses kaybolmasın, kullanım hatası her cümlede beklenmesin
tts.CACHE_DIR = Path(tempfile.mkdtemp())
p = tts.CACHE_DIR / "elevenlabs-x.mp3"
p.write_bytes(b"")
check("boş önbellek dosyası atılır", tts._cache_get(p) is None and not p.exists())
tts._cache_put(p, b"x" * 1000)
check("önbellek yazılır, geçici dosya kalmaz", tts._cache_get(p) == b"x" * 1000 and len(list(tts.CACHE_DIR.iterdir())) == 1)
tts._cache_put(tts.CACHE_DIR / "kisa.mp3", b"abc")
check("kısa/bozuk ses önbelleğe girmez", not (tts.CACHE_DIR / "kisa.mp3").exists())

calls = {"eleven": 0, "usage": 0, "edge": 0}
tts.get_secret = lambda k: "sahte"


def _req(path, key, payload=None, timeout=20):
    if "subscription" in path:
        calls["usage"] += 1
        raise tts.TtsError("ulaşılamadı")
    calls["eleven"] += 1
    return b"m" * 2000


tts._request = _req
tts._edge = lambda text, cfg: calls.__setitem__("edge", calls["edge"] + 1) or b"e" * 2000
real_dir = tts.CACHE_DIR
tts.CACHE_DIR = Path(tempfile.mkdtemp()) / "dosya"
tts.CACHE_DIR.write_bytes(b"")  # klasör yerine dosya: yazma her zaman hata verir
sp = tts.synthesize("Merhaba dünya")
check("önbelleğe yazılamasa da ses çalınır", sp.engine == "elevenlabs" and len(sp.audio) == 2000, sp)
tts.CACHE_DIR = real_dir
for t in ("bir", "iki", "üç"):
    tts.synthesize(t)
check("kullanım okunamazsa her cümlede yeniden sorulmaz", calls["usage"] == 1, calls)
check("ikinci istek önbellekten", tts.synthesize("bir").cached and calls["eleven"] == 4, calls)

print(f"\nHATALI: {bad}")
sys.exit(1 if bad else 0)
