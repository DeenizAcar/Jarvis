"""Claude'un yazdığı metni dosyaya koyup Not Defteri'nde açar (25 Ara: ekran ajanı aynı işi 25 sn'de yapıyordu).

`Belgeler\\Jarvis Yazıları\\<ilk satır>.txt`; var olan dosyanın üstüne asla yazmaz."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from jarvis.modules import dosya, duzen
from jarvis.testguard import real_effect

KLASOR = "Jarvis Yazıları"


def ad(metin: str) -> str:
    ilk = next((s for s in metin.splitlines() if s.strip()), "")
    s = re.sub(r"\s+", " ", re.sub(r"[^\w\s\-]", "", ilk)).strip()[:50].strip()
    return s or "Yazı"


def kaydet(metin: str, klasor: Path) -> Path:
    klasor.mkdir(parents=True, exist_ok=True)
    p = duzen._bos_ad(klasor / f"{ad(metin)}.txt")
    p.write_text(metin.replace("\r\n", "\n"), encoding="utf-8-sig", newline="\r\n")
    return p


@real_effect("Yazdım, Not Defteri'nde açık.")
def ac(metin: str) -> str:
    kok = next((p for a, p in dosya.kokler() if a == "Belgeler"), Path.home() / "Documents")
    try:
        p = kaydet(metin, kok / KLASOR)
        subprocess.Popen(["notepad.exe", str(p)])
    except OSError as e:
        return f"Yazıyı hazırladım ama dosyaya kaydedemedim ({type(e).__name__})."
    return "Yazdım, Not Defteri'nde açık."
