"""PC'de çalıştırılan küçük komutlar.

    uv run jarvis-pair                         # telefon eşleştirme kodu üret
    uv run jarvis-notify "Başlık" "Metin"      # telefona test bildirimi
    uv run jarvis-notify "Başlık" "Metin" --kanal okul
"""

from __future__ import annotations

import argparse
import sys

from jarvis.auth import CODE_TTL, new_pairing_code
from jarvis.notify.fcm import CHANNELS, NotifyError, send


def _utf8() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


def pair_main() -> int:
    _utf8()
    code = new_pairing_code()
    minutes = int(CODE_TTL.total_seconds() // 60)
    print("\nTelefondaki Jarvis uygulamasında Ayarlar → Eşleştir'e bu kodu gir:\n")
    print(f"        {code[:3]} {code[3:]}\n")
    print(f"Kod {minutes} dakika geçerli ve tek kullanımlık. (Bu kod gizli değil, token değil.)")
    return 0


def notify_main() -> int:
    _utf8()
    p = argparse.ArgumentParser(prog="jarvis-notify")
    p.add_argument("baslik")
    p.add_argument("metin")
    p.add_argument("--kanal", default="sistem", choices=CHANNELS)
    a = p.parse_args()
    try:
        r = send(a.baslik, a.metin, a.kanal)
    except NotifyError as e:
        print(f"HATA: {e}", file=sys.stderr)
        return 1
    print(f"Gönderildi: {r.sent}, başarısız: {r.failed}, silinen geçersiz token: {r.removed}")
    return 0 if r.sent else 1
