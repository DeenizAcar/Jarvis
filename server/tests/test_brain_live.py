"""Kalıcı Claude süreci (claude_bridge._Live): yeniden kullanım, oturum değişimi, ölme, zaman aşımı, limit.

    uv run python tests/test_brain_live.py

Gerçek claude çağrılmaz: tests/fake_claude_stream.py taklit eder. Keyring okunmaz.
"""
import os, sys
from pathlib import Path

os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

from jarvis.brain import claude_bridge as cb  # noqa: E402
from jarvis.config import BrainConfig  # noqa: E402

FAKE = Path(__file__).with_name("fake_claude_stream.py")
cb.get_secret = lambda k: None  # token yok: tek süreç

bridge = cb.ClaudeBridge.__new__(cb.ClaudeBridge)
bridge.cfg = BrainConfig(timeout_seconds=3, persistent=True)
bridge.workdir = Path(os.environ.get("TEMP", "."))
bridge._live, bridge._live_lock = {}, __import__("threading").Lock()
bridge._args = lambda resume: [sys.executable, str(FAKE), "-p", "--output-format", "json"] + (
    ["--resume", resume] if resume else [])
once = []
bridge._run_once = lambda prompt, sid, token=None: once.append(prompt) or cb.BrainReply(True, "tek", "tek", sid)

failures = 0


def check(name, cond, extra=""):
    global failures
    print(("OK   " if cond else "HATA ") + name + (f"  ({extra})" if extra and not cond else ""))
    failures += not cond


def pid(r):
    return r.speak.rsplit("pid ", 1)[-1] if r.ok and "pid" in r.speak else None


r1 = bridge.ask_sync("selam")
check("ilk soru cevaplandı", r1.ok and r1.session_id, r1)
r2 = bridge.ask_sync("nasılsın", r1.session_id)
check("aynı oturumda aynı süreç", r2.ok and pid(r1) == pid(r2) and r2.session_id == r1.session_id, (pid(r1), pid(r2)))

r3 = bridge.ask_sync("yeni konu", None)
check("oturum sıfırlanınca yeni süreç", r3.ok and pid(r3) != pid(r2) and r3.session_id != r1.session_id)
r4 = bridge.ask_sync("eskiye dön", r1.session_id)
check("başka oturum → --resume ile yeni süreç", r4.ok and r4.session_id == r1.session_id and pid(r4) != pid(r3))

r5 = bridge.ask_sync("limit dene", r4.session_id)
check("limit hatası quota olarak döner", not r5.ok and r5.error == "quota", r5.error)
r6 = bridge.ask_sync("hâlâ orada mısın", r4.session_id)
check("limit sonrası süreç yaşıyor", r6.ok and pid(r6) == pid(r4))

once.clear()
r7 = bridge.ask_sync("öl", r4.session_id)
check("süreç ölünce tek seferlik yola düşer", r7.ok and r7.speak == "tek" and once == ["öl"], once)
r8 = bridge.ask_sync("tekrar", r4.session_id)
check("sonraki soruda yeni süreç açılır", r8.ok and pid(r8) not in (None, pid(r6)))

r9 = bridge.ask_sync("uyu", r8.session_id)
check("cevap gelmezse zaman aşımı", not r9.ok and r9.error == "timeout", r9.error)
check("zaman aşımında süreç atılır", "" not in bridge._live)
r10 = bridge.ask_sync("uyandın mı", r8.session_id)
check("zaman aşımından sonra yeni süreç", r10.ok and pid(r10) != pid(r8))

gel = []
r12 = bridge.ask_sync("akıt", r10.session_id, lambda m, b: gel.append((m, b)))
check("cevap yazılırken okunacak metin akar, sonuç aynı", r12.ok and gel[-1] == ('Birinci "cümle" ğ.\nİkinci cümle.', True) and len(gel) > 3 and "akıt" in r12.speak, gel[-2:])
gel.clear()
r13 = bridge.ask_sync("akıt", r12.session_id)
check("akış istenmezse aynı süreç, sessiz", r13.ok and not gel and pid(r13) == pid(r12))
r14 = bridge.ask_sync("akıt", r13.session_id, lambda m, b: 1 / 0)
check("okuma hatası cevabı bozmaz", r14.ok)

bridge.cfg = BrainConfig(timeout_seconds=3, persistent=False)
once.clear()
r11 = bridge.ask_sync("eski yol", None)
check("persistent=false → tek seferlik", r11.speak == "tek" and once == ["eski yol"])

for t in list(bridge._live):
    bridge._drop(t or None)
print("\nHepsi geçti." if not failures else f"\n{failures} test başarısız.")
sys.exit(1 if failures else 0)
