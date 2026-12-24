"""Ekrandaki yazıyı Windows'un kendi OCR'ıyla bulur (24 Ara): düğmelerini erişilebilirliğe bildirmeyen programlar için.

Görüntü bu PC'den çıkmaz, diske yazılmaz. Dönen öğeler UIA öğeleriyle aynı biçimde ({type, name, rect}): risk kapısı aynen çalışır.
"""

from __future__ import annotations

import json
import logging
import re
import subprocess

from jarvis.config import SERVER_DIR
from jarvis.testguard import real_effect

log = logging.getLogger("jarvis.agent")
SCRIPT = SERVER_DIR.parent / "scripts" / "ocr.ps1"
AZ = 6  # bundan az öğesi olan pencerede ajan yazıları da okur
TUR = "Yazı"
_GIZLI = re.compile(r"\b(şifre\w*|sifre\w*|parola\w*|password|passcode|cvv|cvc|kart numaras\w*|card number|güvenlik kodu)\b", re.I)


@real_effect([])
def satirlar(img) -> list[list[list]]:
    """img: RGB dizi → [[sözcük, x, y, en, boy], …] satırları, img pikseliyle. Okunamazsa []."""
    import numpy as np

    from jarvis.agent import winio

    k = 2 if max(img.shape[:2]) <= 2000 else 1  # küçük arayüz yazısı büyütülünce daha iyi okunuyor
    buyuk = np.repeat(np.repeat(img, k, 0), k, 1) if k > 1 else img
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT)],
                           input=winio.png(buyuk), capture_output=True, timeout=25, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        return []
    if r.returncode:
        log.warning("OCR: %s", r.stderr.decode("utf-8", "replace")[:200])
        return []
    out = []
    for s in r.stdout.decode("utf-8", "replace").splitlines():
        try:
            w = json.loads(s)["w"]
        except (ValueError, KeyError, TypeError):
            continue
        if w and isinstance(w[0], str):
            w = [w]
        out.append([[t, x / k, y / k, a / k, b / k] for t, x, y, a, b in w])
    return out


def _kutu(sozcuk: list[list], mon, boy) -> list[int]:
    (mx, my, mw, mh), (h, w) = mon, boy
    fx, fy = mw / w, mh / h
    return [round(mx + min(s[1] for s in sozcuk) * fx), round(my + min(s[2] for s in sozcuk) * fy),
            round(mx + max(s[1] + s[3] for s in sozcuk) * fx), round(my + max(s[2] + s[4] for s in sozcuk) * fy)]


def ogeler(sat: list[list[list]], mon, boy: tuple[int, int], en_cok: int = 80) -> list[dict]:
    """Satırlar → ajan öğeleri. Aralarında geniş boşluk olan sözcükler (yan yana düğmeler) ayrı öğe olur."""
    out = []
    for s in sat:
        grup = [s[0]]
        for a, b in zip(s, s[1:]):
            if b[1] - (a[1] + a[3]) > max(a[4], b[4]) * 1.5:
                out.append(grup)
                grup = []
            grup.append(b)
        out.append(grup)
    return [{"type": TUR, "name": " ".join(w[0] for w in g)[:80], "rect": _kutu(g, mon, boy)} for g in out[:en_cok]]


def gizli(sat: list[list[list]]) -> bool:
    return any(_GIZLI.search(" ".join(w[0] for w in s)) for s in sat)


def _duz(s: str) -> str:
    from jarvis.modules.dosya import _duz as d

    return re.sub(r"\W+", " ", d(s)).strip()


def bul(sat: list[list[list]], hedef: str, mon, boy) -> list[dict]:
    """Hedef sözcüklerin yazdığı yerler. Öğenin adı bütün satırdır ki risk kapısı bağlamı görsün."""
    h, out = _duz(hedef), []
    for s in sat if h else []:
        for i in range(len(s)):
            for j in range(i + 1, min(len(s), i + 10) + 1):
                if _duz(" ".join(w[0] for w in s[i:j])) == h:
                    out.append({"type": TUR, "name": " ".join(w[0] for w in s)[:120], "rect": _kutu(s[i:j], mon, boy)})
    return out


# ── "ekranda Devam yazana tıkla" (Gemini'siz) ──
def _hedefler(ne: str):
    """(öğeler, özet, neden). neden doluysa bakılmadı."""
    from jarvis.agent import privacy, uia, winio
    from jarvis.config import load_config

    ui = uia.Uia()
    try:
        winio.dpi_aware()
        mon = winio.active_monitor()
        img, snap, tur = privacy.look(ui, mon, 2000, load_config().agent.private_words)
    except OSError:
        return [], {}, "Ekranı göremiyorum, bilgisayar kilitli olabilir."
    finally:
        ui.close()
    if tur:
        return [], snap, f"Önde {'okuyamadığım bir sayfa' if tur == '?' else tur} var, orada tıklamıyorum."
    h = _duz(ne)
    v = [e for e in snap.get("elements") or [] if e.get("rect") and _duz(e.get("name") or "") == h and not e.get("password")]
    if not v:
        v = bul(satirlar(img), ne, mon, img.shape[:2])
    ayri: list[dict] = []
    for e in v:  # iç içe düğme + yazısı aynı yer
        x, y = (e["rect"][0] + e["rect"][2]) / 2, (e["rect"][1] + e["rect"][3]) / 2
        if not any(a["rect"][0] - 4 <= x <= a["rect"][2] + 4 and a["rect"][1] - 4 <= y <= a["rect"][3] + 4 for a in ayri):
            ayri.append(e)
    return ayri, snap, ""


@real_effect(("", None))
def tikla(ne: str, onayli: bool = False) -> tuple[str, str | None]:
    """(cevap, sorulacak risk). Risk doluysa tıklanmadı: Deniz evet derse onayli=True ile yeniden çağrılır, yer yeniden bulunur."""
    from jarvis.agent import core, winio

    v, snap, neden = _hedefler(ne)
    if neden:
        return neden, None
    if not v:
        return "", None
    if len(v) > 1:
        return f"Ekranda {len(v)} yerde \"{ne}\" yazıyor, hangisi olduğunu anlayamadım.", None
    e = v[0]
    risk = None if onayli else core.risk_of({"action": "click", "risk": "none"}, e, snap, ne)
    if risk:
        return "", risk
    r = e["rect"]
    winio.click((r[0] + r[2]) // 2, (r[1] + r[3]) // 2)
    return f"\"{ne}\" yazısına tıkladım.", None
