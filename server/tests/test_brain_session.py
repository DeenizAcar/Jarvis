"""Claude oturum sınırı (16 Ara test raporu, hata 21): 30 dk sessizlik ya da 20 tur → yeni oturum.

Çalıştır: uv run python tests/test_brain_session.py
"""
import os
import sys
import tempfile
import time

os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from jarvis.api import app  # noqa: E402

bad = 0


def check(name, cond):
    global bad
    bad += not cond
    print("OK  " if cond else "FAIL", name)


check("hiç oturum yokken None", app._brain_session() is None)
app._brain_session_used("s1", None)
check("yeni oturum sürdürülür", app._brain_session() == "s1")
check("30 dk sonra yeni oturum", app._brain_session(time.time() + 31 * 60) is None)
check("29 dk sonra hâlâ aynı", app._brain_session(time.time() + 29 * 60) == "s1")
for _ in range(app.BRAIN_MAX_TURNS - 1):
    app._brain_session_used("s1", "s1")
check("20 turdan sonra yeni oturum", app._brain_session() is None)
app._brain_session_used("s2", None)
check("yeni oturumda sayaç sıfırlanır", app._brain_session() == "s2")
app.kv_set("brain_prompt_id", "eski")
check("talimat değişince yeni oturum", app._brain_session() is None)

print("\nHATALI:", bad)
sys.exit(1 if bad else 0)
