"""Devir yardımcısı: bu repodaki son Claude Code oturumlarının konuşmasını (sadece metin) gösterir.

Diğer hesaptaki oturum limit yüzünden yarıda kesildiyse, docs/devir.md'de yazmayan son konuşmayı buradan okursun.
Oturum kayıtları ~/.claude/projects/<repo-yolu>/*.jsonl (aynı Windows kullanıcısında iki hesap için ortak).

  uv --directory server run python ../scripts/son-oturum.py            # oturum listesi
  uv --directory server run python ../scripts/son-oturum.py 1 [N]      # 1. sıradaki (en yeni = 0) oturumun son N mesajı
"""
import json
import sys
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PROJ = Path.home() / ".claude" / "projects" / str(REPO).replace(":", "-").replace("\\", "-").replace("/", "-")


def texts(path: Path):
    out = []
    for line in path.open(encoding="utf-8", errors="replace"):
        try:
            o = json.loads(line)
        except ValueError:
            continue
        if o.get("type") not in ("user", "assistant") or o.get("isMeta"):
            continue
        c = (o.get("message") or {}).get("content")
        parts = [c] if isinstance(c, str) else [p.get("text", "") for p in c or [] if isinstance(p, dict) and p.get("type") == "text"]
        t = "\n".join(p for p in parts if p and not p.lstrip().startswith("<system-reminder>")).strip()
        if t:
            ts = o.get("timestamp", "")
            try:
                ts = datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone().strftime("%d.%m %H:%M")
            except ValueError:
                pass
            out.append((ts, o["type"], t))
    return out


def main():
    files = sorted(PROJ.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
    if len(sys.argv) < 2:
        for i, f in enumerate(files[:8]):
            msgs = texts(f)
            first = next((t for _, r, t in msgs if r == "user"), "")[:90].replace("\n", " ")
            print(f"{i}  {datetime.fromtimestamp(f.stat().st_mtime):%d.%m %H:%M}  {len(msgs):4} mesaj  {first}")
        print("\n0 = büyük ihtimalle şu anki oturum. Okumak için: son-oturum.py <sıra> [mesaj sayısı]")
        return
    f = files[int(sys.argv[1])]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    for ts, role, t in texts(f)[-n:]:
        print(f"--- {ts} {'Deniz' if role == 'user' else 'Claude'}\n{t[:3000]}\n")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
