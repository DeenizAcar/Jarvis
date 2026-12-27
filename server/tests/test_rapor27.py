"""27 Ara 05:49 deneme kaydında yanlış anlaşılanlar (yan etki yok).   uv run --no-sync python tests/test_rapor27.py"""
import os, sys, tempfile
from pathlib import Path

os.environ["JARVIS_DATA_DIR"], os.environ["JARVIS_NO_SCHEDULER"] = tempfile.mkdtemp(), "1"
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "olcum"))
import harness as H  # noqa: E402
from jarvis.modules import commands, kisayol as K  # noqa: E402
from jarvis.router import ek_gunluk, intents as I, pending  # noqa: E402
from jarvis.voice import deneme, gorusme, wake  # noqa: E402

bad = 0


def ok(ad, k, *ek):
    global bad
    bad += not k
    print("OK  " if k else "FAIL", ad, *(() if k else ek))


gorusme.var = lambda: False
bas, on, boyut = [], [1, "Kedi - YouTube - Google Chrome", "chrome.exe"], []
K._on, K._bas, K._arkadaki = lambda: tuple(on), bas.append, lambda tar: None

# ── Soru okunurken "evet" / "hayır" ──
soru = "Bunu ekranda yapayım mı: YouTube sekmelerini kapat?"
ok("soru yokken evet kesmez", not wake.kes("Evet.", soru, True)[0])
pending.ask("agent_task", task="x", phone=False)
for c in ("Evet.", "Hayır."):
    ok(f"soru okunurken {c}", wake.kes(c, soru, True) == (True, c), wake.kes(c, soru, True))
ok("emin değilse geçmez", not wake.kes("Evet.", soru, False)[0])
ok("Jarvis'in kendi 'evet'i onay sayılmaz", not wake.kes("Evet.", soru + " Evet dersen başlarım.", True)[0])
pending.clear()
ok("konuşurken tek sözcük site açtırmaz", not wake.kes("Youtube.", "Sekmeyi kapattım.", True)[0])
ok("konuşurken kapatır mısın sürer", wake.kes("Müziği kapatır mısın?", "Google Chrome önde.", True)[0])

# ── Yeni sekme: sonucu görmeden "açtım" deme ──
for sonuc, soz in ((True, "Yeni sekme açtım."), (None, "Yeni sekme açtım."), (False, "Tuşa bastım ama yeni sekme açılmadı.")):
    bas.clear(); K._sekme_acildi = lambda h, b, s=sonuc: s
    r = K.yap("yeni sekme aç"); ok(f"yeni sekme {sonuc}", r == soz and bas == ["ctrl+t"], r, bas)

# ── Site kapatma ──
K._site_penceresi = lambda s: 1 if s == "youtube" else 0
bas.clear(); r = I.route("YouTube'u kapat"); ok("YouTube'u kapat", r and bas == ["ctrl+w"], r, bas)
bas.clear(); r = I.route("Netflix'i kapat"); ok("görünmeyen site: hiçbir şeye basmaz", r and not bas and "değil" in r.speak, r, bas)
on[1] = "Banka - Google Chrome"; bas.clear(); I.route("YouTube'u kapat"); ok("öndeki sekme başkaysa basmaz", not bas, bas); on[1] = "Kedi - YouTube - Google Chrome"
bas.clear(); r = I.route("Kapat sekmeyi."); ok("kapat sekmeyi", r and bas == ["ctrl+w"], r, bas)
H.reset(); r = I.route("youtube penceresine geç"); ok("'penceresine geç' YouTube'da aranmaz", r is None and not H.calls, r, H.calls)

# ── Pencere ──
commands.pencere_boyut = lambda x, n: (boyut.append((x, n)), "Google Chrome" if x.startswith("chrome") else None)[1]
for c, n in (("Chrome'u küçült", 6), ("Chrome'u küçülttü.", 6), ("Chrome'u büyüt", 3)):
    boyut.clear(); r = I.route(c); ok(c, r and r.intent == "pencere" and boyut[-1][1] == n, r, boyut)
for c in ("yazıyı küçült", "sayfayı büyüt"):
    boyut.clear(); I.route(c); ok(f"pencere işi değil: {c}", not boyut, boyut)
for son, var in ((("yerlesim", "Spotify ana monitörde."), True), (("uygulama", "Açtım: Spotify."), True), (("", ""), False), (("muzik", "Durdurdum."), False)):
    ek_gunluk._son_is = lambda s=son: s
    H.reset(); r = I.route("Yan monitöre taşı."); ok(f"yan monitöre taşı, son iş {son}", bool(r) == var and (not var or ("place", "spotify", "yan") in H.calls), r, H.calls)

# ── Kayıt ──
acik = [True]
deneme.acik, deneme.bitir = lambda: acik[0], lambda: "bitti"
r = I.route("Kaydı durdur."); ok("deneme kaydı açıkken", r and r.intent == "deneme", r)
acik[0] = False; ok("kapalıyken Claude'a kalır", I.route("Kaydı durdur.") is None)

print(f"\nHATALI: {bad}"); sys.exit(bool(bad))
