"""Öndeki pencereye tek tuş ya da pencere işi (25 Ara): "sekmeyi kapat", "aşağı kaydır", "tam ekran yap". Eskiden bunlar ekran ajanına gidip 5-20 sn sürüyordu.
Yazılmış işi bozacak tuş (Delete, Enter, Alt+F4) burada YOK."""

from __future__ import annotations

import ctypes
import logging
import re

from jarvis.modules import geri
from jarvis.testguard import real_effect

log = logging.getLogger("jarvis.kisayol")
TARAYICI = {"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe"}
# ad: (tuşlar, söz, tersi, yalnız tarayıcıda mı)
TUS: dict[str, tuple[str, str, str | None, bool]] = {
    "sekmeyi kapat": ("ctrl+w", "Sekmeyi kapattım.", "kapanan sekmeyi aç", True),
    "kapanan sekmeyi aç": ("ctrl+shift+t", "Sekmeyi geri açtım.", "sekmeyi kapat", True),
    "yeni sekme aç": ("ctrl+t", "Yeni sekme açtım.", "sekmeyi kapat", True),
    "sonraki sekme": ("ctrl+tab", "Sonraki sekme.", "önceki sekme", True),
    "önceki sekme": ("ctrl+shift+tab", "Önceki sekme.", "sonraki sekme", True),
    "sayfayı yenile": ("f5", "Yeniledim.", None, True),
    "önceki sayfa": ("alt+left", "Geri gittim.", "sonraki sayfa", True),
    "sonraki sayfa": ("alt+right", "İleri gittim.", "önceki sayfa", True),
    "aşağı kaydır": ("pagedown", "Tamam.", "yukarı kaydır", False),
    "yukarı kaydır": ("pageup", "Tamam.", "aşağı kaydır", False),
    "esc bas": ("esc", "Bastım.", None, False),
}
PENCERE = {"pencereyi büyüt": (3, "Büyüttüm.", "pencereyi eski boyutuna getir"), "pencereyi küçült": (6, "Küçülttüm.", None),
           "pencereyi eski boyutuna getir": (9, "Eski boyutuna getirdim.", "pencereyi büyüt")}


def _on() -> tuple[int, str, str]:
    from jarvis.agent import winio

    h, ad = winio.foreground()
    return h, ad, winio._process_name(h).lower()


@real_effect(None)
def _bas(tus: str) -> None:
    from jarvis.agent import winio

    winio.press(tus)


@real_effect(None)
def _goster(h: int, nasil: int) -> None:
    ctypes.windll.user32.ShowWindow(h, nasil)


def yap(ad: str) -> str:
    h, baslik, exe = _on()
    if not h or baslik.strip().lower().startswith("jarvis"):
        return "Önde Jarvis'in penceresi var; önce istediğin pencereye tıkla."
    if ad in PENCERE:
        nasil, soz, ters = PENCERE[ad]
        _goster(h, nasil)
        geri.kaydet("pencere", ters)
        return soz
    tus, soz, ters, tar = TUS[ad]
    if tar and exe not in TARAYICI:
        return "Önde tarayıcı yok, bir şeye basmadım."
    _bas(tus)
    geri.kaydet("sayfa", ters)
    return soz


_ADRES = re.compile(r"https://(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,24}(?:/[^\s\"'<>\\^`{|}]*)?", re.I)


@real_effect("Panoyu açtım.")
def pano() -> str:
    """HUD penceresini (pano: renkler, işlemci, program, konuşma) açar ya da öne getirir; pano geniş pencere istediği için büyütür."""
    import ctypes
    import time

    from jarvis import service
    from jarvis.agent import apps, winio

    def bul():
        # simge durumundakini de bulur; aynı adlı başka pencereyi değil, yalnız Edge penceresini
        return next((h for h, baslik, exe in apps._windows() if baslik in ("Jarvis", "Ultron") and exe == "msedge.exe"), None)

    h = bul()
    if not h:
        if not service.open_hud():
            return "Panoyu açamadım, Edge bulunamadı."
        for _ in range(40):
            time.sleep(0.2)
            if h := bul():
                break
    if not h:
        return "Panoyu açmayı denedim ama pencere gelmedi."
    ctypes.windll.user32.ShowWindow(h, 3)  # SW_MAXIMIZE: eski dar boyutunu hatırlamasın
    winio.bring_to_front(h)
    return "Panoyu açtım."


def adres(url: str) -> str:
    """Claude'un kurduğu adres: yalnız https, gerçek alan adı, IP/kullanıcı adı/port yok."""
    from jarvis.modules import pc

    if len(url) > 400 or not _ADRES.fullmatch(url):
        return "Bu adres güvenli görünmedi, açmadım."
    yer = url.split("/")[2].removeprefix("www.")
    return f"{yer} açıldı." if pc.open_url(url) else "Sayfayı açamadım."
