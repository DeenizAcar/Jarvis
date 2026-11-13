"""Aşama 0 köprü testi: claude -p'ye iki mesaj gönderir (ikincisi --resume ile).

Kullanım:
    uv run jarvis-brain-test
    uv run jarvis-brain-test "kendi sorum"
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict

from jarvis.brain.claude_bridge import ClaudeBridge
from jarvis.config import load_config


def _show(title: str, reply) -> None:
    print(f"\n=== {title} ===")
    data = asdict(reply)
    usage = data.pop("usage") or {}
    if reply.ok:
        data["tokens"] = {k: usage.get(k) for k in ("input_tokens", "output_tokens",
                                                   "cache_read_input_tokens")}
    else:
        data["detail"] = usage.get("_detail")
    print(json.dumps(data, ensure_ascii=False, indent=2))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    first = " ".join(sys.argv[1:]) or "Merhaba Jarvis! Kendini tek cümleyle tanıt ve benim adımı söyle."
    bridge = ClaudeBridge(load_config().brain)
    print(f"claude: {bridge.exe}")

    r1 = bridge.ask_sync(first)
    _show("1. mesaj", r1)
    if not r1.ok:
        return 1

    r2 = bridge.ask_sync("Az önce sana ilk olarak ne sormuştum? Kısaca söyle.", r1.session_id)
    _show("2. mesaj (--resume, aynı oturum)", r2)
    same = r1.session_id == r2.session_id
    print(f"\nOturum devam etti mi: {'evet' if r2.ok else 'hayır'} (session_id aynı: {same})")
    return 0 if r2.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
