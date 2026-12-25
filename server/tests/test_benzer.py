"""Sesi benzeyen komut (router/benzer.py) ve Whisper'ın örnek cümleyi uydurması (yan etki yok).   uv run --no-sync python tests/test_benzer.py"""
import asyncio, os, sys, tempfile
from pathlib import Path

os.environ["JARVIS_DATA_DIR"], os.environ["JARVIS_NO_SCHEDULER"] = tempfile.mkdtemp(), "1"
sys.stdout.reconfigure(encoding="utf-8")
dongu = asyncio.new_event_loop()  # harness ağı kapatmadan önce
D = Path(__file__).resolve().parents[2] / "scripts" / "olcum"
sys.path.insert(0, str(D))
import harness as H  # noqa: E402
from jarvis.modules import ultron  # noqa: E402
from jarvis.router import benzer as B, intents as I, pending  # noqa: E402
from jarvis.voice import gorusme, stt, wake  # noqa: E402

bad = 0
gorusme.var = lambda: False


def ok(ad, k, *ek):
    global bad
    bad += not k
    print("OK  " if k else "FAIL", ad, *(() if k else ek))


# ── Bütün set: doğru iş ya da Claude; komut olmayan sözde hiçbir şey ──
yapan = toplam = 0
for s in (D / "benzer_set.txt").read_text("utf-8").splitlines():
    if not s or s[0] == "#":
        continue
    k, m, d = s.split("|")
    r = B.bul(m)
    if d == "-":
        ok(f"komut değil: {m}", not (r and r[1]), r)
    elif d != "?" and I._plan(m, lambda a: True) is None:
        toplam += 1
        dogru = bool(r) and B._is(r[0]) == B._is(I._simplify(I.normalize(d))[0])
        yapan += dogru
        ok(f"başka iş yok: {m}", not r or dogru, r)
ok(f"en az %85'i Claude'suz tanınır ({yapan}/{toplam})", yapan >= 0.85 * toplam)
for s in (D / "corpus.txt").read_text("utf-8").splitlines() + (D / "yaris/set.txt").read_text("utf-8").splitlines():
    if s.startswith("-|") and I._plan(s.split("|")[1], lambda a: True) is None and (r := B.bul(s.split("|")[1])) and r[1]:
        ok(f"derlem: {s}", False, r)

# ── Kendi komutları kendine en yakın ──
for c in B._hazir():
    c = c.replace("{n}", "20")
    r = B.bul(c)
    if r and B._is(r[0]) != B._is(c):
        ok(f"aday kendini bulur: {c}", False, r)
ok("silme, gönderme, ajan, PC kapatma aday değil", not any(w in " ".join(B._hazir()) for w in ("sil", "gönder", "bilgisayarı kapat", "uyut", "yeniden başlat")))
for m in ("bilgisayarı kabat", "bilgisayarı gapat", "bilgisayarı yeniden paşlat", "masaüstündeki raporu zil", "ışığı kapatma", "ışığı kabatma", "sesi kısma"):
    ok(f"hiç aday olmaz: {m}", B.bul(m) is None, B.bul(m))

# ── Yapma, sorma ──
H.reset()
r = B.dene("Spotify'ın sesini %10 kız")
ok("kesin olan yapılır", ("vol", None, -10) in H.calls and "anladım" in r.display and "anladım" not in r.speak, H.calls, r)
H.reset()
r = B.dene("ekmeği kapat")
ok("arada kalan sorulur", r and r.intent == "benzer" and "mi dedin" in r.speak and pending.peek()["kind"] == "benzer" and not H.calls, r)
bas = []
eski = I.tek_komut
I.tek_komut = lambda c, phone=False: bas.append(c) or I._say("kisayol", "Kapattım.")
r = I.route("evet")
ok("evet → yapılır", bas == ["sekmeyi kapat"], bas, r)
ok("onaylanan bir daha sorulmaz", B.bul("ekmeği kapat") == ("sekmeyi kapat", True), B.bul("ekmeği kapat"))
I.tek_komut = eski
B._soruldu.clear()
r = B.dene("bilgisayarı kilitledi")
ok("güç: kendi sorusu, kendiliğinden yapmaz", not any(c[0] == "power" for c in H.calls) and (r is None or "kilitleyeyim" in r.speak), r, H.calls)
pending.clear(); B._soruldu.clear()
B.dene("seni kız")
ok("başka söz soruyu düşürür", (I.route("saat kaç"), pending.peek())[1] is None)
ok("aynı soru iki kez sorulmaz", B.dene("seni kız") is None)
B._soruldu.clear()
ok("adsız sözde sorulmaz", B.dene("seni kız", adsiz=True) is None and pending.peek() is None)
ultron.gec(True)
ok("Ultron sormaz, Claude'a ipucu gider", B.dene("seni kız") is None and "sesi kıs" in B.ipucu("seni kız"))
ultron.gec(False)
ok("ilgisiz soruda ipucu yok", B.ipucu("kara delik nasıl oluşur") == "")

# ── Adsız söz ──
ok("susup 8 sn geçince: sesi benzeyen komut geçer", wake.takip("sesi kız", False)[0])
for m in ("bu kız çok güzel", "kız kardeşim aradı", "sesin çok güzel"):
    ok(f"adsız sohbet geçmez: {m}", not wake.takip(m, False)[0])
ok("Jarvis konuşurken gevşemez", wake.kes("sesi kız", "Bugün hava güneşli.", True) == (False, ""))


# ── Whisper verilen örneği uydurursa ──
class Sahte:
    def __init__(self, ornekli, duz):
        self.v = ornekli, duz

    def transcribe(self, pcm, **k):
        t = self.v[0] if k.get("initial_prompt") else self.v[1]
        return [type("S", (), {"text": t, "avg_logprob": -0.2})()], None


import numpy as np  # noqa: E402

stt._decode = lambda d: (np.zeros(32000, "float32"), 0.5, -20.0)
for o, d, b in (("Jarvis, ışığı aç.", "Şarkıyı değiştir.", ""), ("Discord'u önüme getir.", "Diskort aç", ""), ("Jarvis, ışığı aç.", "Carvis ışığı aç", "Jarvis, ışığı aç."),
                ("Ultron, sekmeyi kapat.", "Ultron sekmeye kapat", "Ultron, sekmeyi kapat."), ("Jarvis, ışığı kapat.", "bambaşka bir söz", "Jarvis, ışığı kapat.")):
    stt._ensure = lambda force_cpu=False, m=Sahte(o, d): m
    t = stt.transcribe(b"", False).text
    ok(f"örnek uydurması: {o} / {d}", t == b, t)

# ── Uçtan uca: Claude'a gitmeden ──
from jarvis.api import app as A  # noqa: E402
from jarvis.storage.db import Device  # noqa: E402

soru = []


class Kopru:
    async def ask(self, istem, sid, **k):
        soru.append(istem)
        return A.BrainReply(ok=True, speak="Peki.", display="Peki.")


A.bridge = lambda: Kopru()
H.reset()
r = dongu.run_until_complete(A._answer("Jarvis, sesi kız", Device(id=None, name="PC", token_hash="")))
ok("_answer: Claude'suz yapıldı", not soru and any(c[0] == "vol" for c in H.calls), soru, H.calls, r)
r = dongu.run_until_complete(A._answer("Jarvis, kara delik nasıl oluşur", Device(id=None, name="PC", token_hash="")))
ok("_answer: soru Claude'a, ipucusuz", len(soru) == 1 and "Ses benzerliği" not in soru[0], r)

print("\nHepsi geçti." if not bad else f"\n{bad} hata")
sys.exit(bool(bad))
