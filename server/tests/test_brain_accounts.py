"""İki Claude hesabı (claude_bridge): biri limite takılınca öbür token'la denenir, çalışan hesapta kalınır.

    uv run python tests/test_brain_accounts.py

claude çağrılmaz, keyring okunmaz: get_secret ve _run sahte.
"""
import os, sys

os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

from jarvis.brain import claude_bridge as cb  # noqa: E402

SECRETS = {"claude_oauth_token": "tokA", "claude_oauth_token_2": "tokB"}
cb.get_secret = lambda k: SECRETS.get(k)

calls: list[str | None] = []
behaviour: dict[str | None, str] = {}  # token → "ok" | "quota" | "auth" | "failed"


def fake_run(self, prompt, session_id, token=None):
    calls.append(token)
    kind = behaviour.get(token, "ok")
    if kind == "ok":
        return cb.BrainReply(True, "tamam", "tamam", "s1")
    return cb.BrainReply(False, "hata", "hata", session_id, kind)


cb.ClaudeBridge._run = fake_run
bridge = cb.ClaudeBridge.__new__(cb.ClaudeBridge)  # find_claude gerekmesin

failures = 0


def check(name, cond):
    global failures
    print(("OK   " if cond else "HATA ") + name)
    failures += not cond


def ask(beh):
    calls.clear()
    behaviour.clear()
    behaviour.update(beh)
    return bridge.ask_sync("selam")


r = ask({})
check("ilk hesap çalışıyorsa sadece o", r.ok and calls == ["tokA"] and cb._active_key == "claude_oauth_token")

r = ask({"tokA": "quota"})
check("ilk hesap limitte → ikinciyle cevap", r.ok and calls == ["tokA", "tokB"])
check("ikinci hesap aktif oldu", cb._active_key == "claude_oauth_token_2")

r = ask({"tokA": "quota"})
check("sonraki soruda doğrudan ikinci hesap", r.ok and calls == ["tokB"])

r = ask({"tokB": "auth"})
check("ikinci hesabın token'ı geçersiz → ilkine döner", r.ok and calls == ["tokB", "tokA"])

r = ask({"tokA": "quota", "tokB": "quota"})
check("iki hesap da limitte → limit hatası", (not r.ok) and r.error == "quota" and calls == ["tokA", "tokB"])

r = ask({"tokA": "failed"})
check("limit dışı hata hesap değiştirmez", (not r.ok) and calls == ["tokA"])

check("ortam: verilen token alt sürece gider", cb._child_env("tokB")["CLAUDE_CODE_OAUTH_TOKEN"] == "tokB")
cb._active_key = "claude_oauth_token_2"
check("ortam: token verilmezse aktif hesap", cb._child_env()["CLAUDE_CODE_OAUTH_TOKEN"] == "tokB")

del SECRETS["claude_oauth_token_2"]
cb._active_key = None
r = ask({"tokA": "quota"})
check("tek token varken eski davranış", (not r.ok) and r.error == "quota" and calls == ["tokA"])

print("\nHepsi geçti." if not failures else f"\n{failures} test başarısız.")
sys.exit(1 if failures else 0)
