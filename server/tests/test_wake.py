"""Sürekli dinleme hitap kuralı (jarvis/voice/wake.py): Jarvis'e mi söylendi, yoksa ondan mı bahsediliyor?

    uv run python tests/test_wake.py
"""
import os, sys

os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

from jarvis.voice.wake import addressed  # noqa: E402

CASES = [
    # (duyulan, takip penceresi, beklenen (mi, komut))
    ("Jarvis, saat kaç?", False, (True, "saat kaç?")),
    ("Hey Jarvis bilgisayarda github.com'u aç", False, (True, "bilgisayarda github.com'u aç")),
    ("Saat kaç Jarvis?", False, (True, "Saat kaç")),
    ("Carvis ödevlerim ne durumda", False, (True, "ödevlerim ne durumda")),
    ("Jarvıs dur", False, (True, "dur")),
    ("Jarvis?", False, (True, "")),
    ("Dün Jarvis'e sordum, bilmedi", False, (False, "")),
    ("Jarvis'in sesi güzel", False, (False, "")),
    ("Bugün Jarvis çok iyi çalıştı", False, (False, "")),
    ("Jarvisi kapat", False, (False, "")),
    ("Annem yemeğe çağırıyor", False, (False, "")),
    ("İzlediğiniz için teşekkürler.", False, (False, "")),
    ("peki yarın ne var", True, (True, "peki yarın ne var")),
    ("evet", True, (True, "evet")),
    ("evet", False, (False, "")),
    ("şey", True, (False, "")),
    # 16 Ara test raporu (hata 5): "r"siz biçimler hitap değil
    ("ceviz kırmak lazım", False, (False, "")),
    ("gaviz", False, (False, "")),
    ("bu çavız ne", False, (False, "")),
    ("Cervis saat kaç", False, (True, "saat kaç")),
]
bad = 0
for text, follow, want in CASES:
    got = addressed(text, follow)
    ok = got == want
    bad += not ok
    print("OK  " if ok else "FAIL", repr(text), follow, got if not ok else "")
print(f"\nHATALI: {bad}")
sys.exit(1 if bad else 0)
