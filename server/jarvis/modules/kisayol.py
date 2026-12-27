"""Öndeki pencereye tek tuş ya da pencere işi (25 Ara): "sekmeyi kapat", "aşağı kaydır", "tam ekran yap". Eskiden bunlar ekran ajanına gidip 5-20 sn sürüyordu.
Yazılmış işi bozacak tuş (Delete, Enter, Alt+F4) burada YOK."""

from __future__ import annotations

import ctypes
import logging
import re
import threading
from contextvars import ContextVar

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


def _benim(baslik: str) -> bool:
    return baslik.strip().lower().startswith(("jarvis", "ultron"))


@real_effect(None)
def _arkadaki(tarayici: bool):
    """Pano öndeyken ya da tarayıcı arkadayken: üstten ilk uygun pencereyi öne alır → (hwnd, başlık, exe)."""
    from jarvis.agent import winio

    for p in winio.windows():
        exe = p["process"].lower()
        if p["layered"] or _benim(p["title"]) or p["title"] == "Program Manager" or tarayici and exe not in TARAYICI:
            continue
        return (p["hwnd"], p["title"], exe) if winio.bring_to_front(p["hwnd"]) else None
    return None


@real_effect(None)
def _sekme_acildi(h: int, onceki: str) -> bool | None:
    """Ctrl+T'den sonra başlık değişti mi (en çok 1 sn). Zaten boş sekmedeyse başlık aynı kalır: None = bilinmiyor."""
    import time

    from jarvis.agent import winio

    if re.match(r"(?:yeni sekme|new tab)\b", onceki.strip(), re.I):
        return None
    son = time.monotonic() + 1.0
    while time.monotonic() < son:
        fg, baslik = winio.foreground()
        if fg != h or baslik != onceki:
            return True if fg == h else None
        time.sleep(0.05)
    return False


@real_effect(None)
def _site_penceresi(site: str) -> int:
    """Görünen sekmesi o site olan tarayıcı penceresini öne alır → hwnd (0: yok ya da öne gelmedi)."""
    from jarvis.agent import winio

    for p in winio.windows():
        if p["process"].lower() in TARAYICI and not p["layered"] and not _benim(p["title"]) and re.search(rf"\b{site}\b", p["title"], re.I):
            return p["hwnd"] if winio.bring_to_front(p["hwnd"]) else 0
    return 0


def site_kapat(site: str) -> str | None:
    """Sitenin görünen sekmesini kapatır; siteler `ek_pc._SITE_KAPAT`ta (kendi uygulaması olabilen Claude, WhatsApp, GitHub bilerek yok). Görünmüyorsa None: başka bir sekmeyi yanlışlıkla kapatmaktansa hiçbir şeye basmaz."""
    h = _site_penceresi(site)
    if not h:
        return None
    on, baslik, _exe = _on()
    if on != h or not re.search(rf"\b{site}\b", baslik, re.I):
        return None
    _bas("ctrl+w")
    geri.kaydet("sayfa", "kapanan sekmeyi aç")
    return f"{'YouTube' if site == 'youtube' else site.capitalize()} sekmesini kapattım."


def yap(ad: str) -> str:
    import time

    h, baslik, exe = _on()
    ilk = h
    if ad in ("yeni sekme aç", "kapanan sekmeyi aç") and (_benim(baslik) or exe not in TARAYICI):  # zararsız: tarayıcıyı kendisi öne alır
        h, baslik, exe = _arkadaki(True) or (h, baslik, exe)
    elif h and _benim(baslik):
        h, baslik, exe = _arkadaki(False) or (h, baslik, exe)
    if not h or _benim(baslik):
        return "Önde Jarvis'in penceresi var; önce istediğin pencereye tıkla."
    if ad in PENCERE:
        nasil, soz, ters = PENCERE[ad]
        _goster(h, nasil)
        geri.kaydet("pencere", ters)
        return soz
    tus, soz, ters, tar = TUS[ad]
    if tar and exe not in TARAYICI:
        return "Önde tarayıcı yok, bir şeye basmadım."
    if h != ilk:
        time.sleep(0.15)  # yeni öne gelen pencere odağını alsın, yoksa tuş boşa gidebilir
    _bas(tus)
    if ad == "yeni sekme aç":  # 27 Ara: "açtım" dedi, Deniz "açmadın" dedi. Sonuca bakmadan söyleme
        oldu = _sekme_acildi(h, baslik)
        log.info("Yeni sekme (%s): %s", exe, {True: "açıldı", False: "AÇILMADI", None: "bilinmiyor"}[oldu])
        if oldu is False:
            return "Tuşa bastım ama yeni sekme açılmadı."
    geri.kaydet("sayfa", ters)
    return soz


# ── Sürekli kaydırma: ajansız, durdurulana kadar (25 Ara: ajan her adımda 4 sn düşünüyordu, "durdur" da geç ulaşıyordu) ──
HIZ = (45, 90, 170, 320, 600)  # piksel/sn
KAYDIR_EN_COK = 300.0
_kay: dict = {"no": 0, "acik": False, "hiz": 1, "yon": -1}


@real_effect(None)
def _tekerlek(h: int, delta: int) -> bool:
    """Fareye dokunmadan pencerenin ortasına tekerlek iletisi yollar; pencere kapandıysa False."""
    from ctypes import wintypes

    u = ctypes.windll.user32
    if not u.IsWindow(h):
        return False
    r = wintypes.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    x, y = (r.left + r.right) // 2, (r.top + r.bottom) // 2
    u.PostMessageW(wintypes.HWND(h), 0x020A, wintypes.WPARAM((delta & 0xFFFF) << 16), wintypes.LPARAM((y & 0xFFFF) << 16 | x & 0xFFFF))
    return True


def kaydir(yon: int, hiz: int = 1) -> str:
    """yon: -1 aşağı, 1 yukarı."""
    h, baslik, _exe = _on()
    if h and _benim(baslik):
        h, baslik, _exe = _arkadaki(False) or (h, baslik, _exe)
    if not h or _benim(baslik):
        return "Önde Jarvis'in penceresi var; önce istediğin pencereye tıkla."
    _kay.update(no=_kay["no"] + 1, acik=True, yon=yon, hiz=hiz)
    no = _kay["no"]

    def is_() -> None:
        import time

        son, artik, t = time.monotonic() + KAYDIR_EN_COK, 0.0, time.monotonic()
        while _kay["acik"] and _kay["no"] == no and time.monotonic() < son:
            time.sleep(0.05)
            simdi = time.monotonic()
            artik += HIZ[_kay["hiz"]] * (simdi - t) * 1.2  # 120 birim yaklaşık 100 piksel
            t = simdi
            if int(artik):
                if not _tekerlek(h, _kay["yon"] * int(artik)):
                    break
                artik -= int(artik)
        if _kay["no"] == no:
            _kay["acik"] = False

    threading.Thread(target=is_, daemon=True, name="kaydir").start()
    return "Kaydırıyorum."


def kaydir_hiz(fark: int) -> str | None:
    if not _kay["acik"]:
        return None
    _kay["hiz"] = max(0, min(len(HIZ) - 1, _kay["hiz"] + fark))
    return "Hızlandırdım." if fark > 0 else "Yavaşlattım."


def _youtube() -> tuple[int, str, str] | None:
    h, baslik, exe = _on()
    if h and _benim(baslik):
        h, baslik, exe = _arkadaki(True) or (h, baslik, exe)
    return (h, baslik, exe) if exe in TARAYICI and re.search(r"(?:^|.* - |\) )YouTube\b", baslik) else None


def video(t: str) -> str | None:
    """Önde YouTube videosu varsa k tuşu (oynat/duraklat). Başka sayfada tuşun ne yapacağı belli değil: None."""
    y = _youtube()
    if not y or not re.search(r".+ - YouTube\b", y[1]):
        return None
    _bas("k")
    return "Durdurdum." if re.search(r"durdur|duraklat", t) else "Devam ettirdim."


def video_sar(sn: int, ileri: bool) -> str | None:
    """l/j = 10 sn, ok = 5 sn."""
    import time

    y = _youtube()
    if not y or not re.search(r".+ - YouTube\b", y[1]) or not 5 <= sn <= 600:
        return None
    for tus in ["l" if ileri else "j"] * (sn // 10) + ["right" if ileri else "left"] * round(sn % 10 / 5):
        _bas(tus)
        time.sleep(0.04)
    return f"{sn} saniye {'ileri' if ileri else 'geri'} aldım."


def sekme_no(n: int) -> str:
    """1-8; 9 = son sekme."""
    h, baslik, exe = _on()
    if _benim(baslik) or exe not in TARAYICI:
        h, baslik, exe = _arkadaki(True) or (h, baslik, exe)
    if exe not in TARAYICI or _benim(baslik):
        return "Önde tarayıcı yok, bir şeye basmadım."
    _bas(f"ctrl+{n}")
    return "Son sekmedesin." if n == 9 else "İlk sekmedesin." if n == 1 else f"{n}. sekmedesin."


_SURELI = re.compile(r"\b(\d+) (?:saniye|dakika|saat)$")
_ui = None


@real_effect({})
def _ogeler() -> dict:
    global _ui
    from jarvis.agent import uia

    _ui = _ui or uia.Uia()
    return _ui.snapshot()


def isit() -> None:
    """Açılışta: PowerShell süreci hazır olsun, ilk tıklama 1 sn beklemesin."""
    try:
        _ogeler()
    except Exception:  # noqa: BLE001 - ısınamazsa ilk tıklama biraz geç olur
        pass


@real_effect(None)
def _tikla(x: int, y: int) -> None:
    from jarvis.agent import winio

    winio.click(x, y)


def video_adaylari(ogeler: list[dict], pencere: list[int]) -> list[tuple[int, int, str]]:
    """Görünen video başlıkları, yukarıdan aşağı. Üst 230 piksel alınmaz: sayfa kaymışsa başlık YouTube çubuğunun altında kalır ve tıklama
    çubuğa gider (25 Ara: ajan aynı videoya 4 kez boşuna tıkladı). Bir dakikadan kısalar (Shorts, reklam) sona."""
    ust, alt = pencere[1] + 230, pencere[3] - 40
    v = []
    for e in ogeler:
        r = e.get("rect") or [0, 0, 0, 0]
        x, y = (r[0] + r[2]) // 2, (r[1] + r[3]) // 2
        if e.get("type") == "Hyperlink" and _SURELI.search(e.get("name", "")) and r[1] > ust and r[3] < alt and pencere[0] < x < pencere[2]:
            v.append((e["name"].endswith("saniye"), y // 60, x, y, e["name"]))
    return [(x, y, ad) for _k, _s, x, y, ad in sorted(v)]


def video_ac(rastgele: bool = False) -> str | None:
    """Öndeki YouTube sayfasında görünen bir videoyu açar ve başlığın değiştiğini görür; olmazsa sıradakini dener."""
    import random
    import time

    y = _youtube()
    if not y:
        return None
    kaydir_dur()
    d = _ogeler()
    adaylar = video_adaylari(d.get("elements") or [], (d.get("window") or {}).get("rect") or [0, 0, 0, 0])
    if rastgele:
        random.shuffle(adaylar)
    for x, yy, _ad in adaylar[:3]:
        if _on()[0] != y[0]:  # Deniz başka pencereye geçti: oraya tıklama
            return "Pencere değişti, tıklamadım."
        _tikla(x, yy)
        for _ in range(25):
            time.sleep(0.1)
            if _on()[1] != y[1]:
                from jarvis.modules import geri

                geri.kaydet("sayfa", "önceki sayfa")
                return "Açtım."
    return None


def kaydir_dur() -> bool:
    vardi, _kay["acik"] = _kay["acik"], False
    return vardi


# ── Aynı sekmede açma ──
AYNI: ContextVar[bool] = ContextVar("ayni_sekme", default=False)


@real_effect(False)
def ayni_sekme(url: str) -> bool:
    """Öndeki tarayıcıda boş sekme varsa (ya da "aynı sekmede" dendiyse) adresi oraya yazar; olmadıysa False, yeni sekme açılır."""
    import time

    from jarvis.agent import winio

    h, baslik, exe = _on()
    if AYNI.get() and (exe not in TARAYICI or _benim(baslik)):
        h, baslik, exe = _arkadaki(True) or (0, "", "")
    if not h or exe not in TARAYICI or _benim(baslik) or not (AYNI.get() or baslik.lower().startswith(("yeni sekme", "new tab"))):
        return False
    winio.press("ctrl+l")
    time.sleep(0.12)
    baska = lambda: winio.foreground()[0] != h  # noqa: E731  (Deniz başka pencereye geçtiyse oraya yazma)
    if baska():
        return False
    winio.type_text(url, stop=baska)
    if baska():
        return False
    winio.press("delete")  # tarayıcının kendiliğinden tamamladığı kısmı sil
    winio.press("enter")
    return True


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
