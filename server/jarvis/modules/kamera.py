"""PC kamerasından TEK kare + soru → Claude aboneliği ("elimdeki ne", "kameraya bak"). 24 Ara.

Kare diske yazılmaz, loglanmaz; kamera kare alınır alınmaz kapanır. Cevabı yazan çağrının aracı yok (kopru().tek):
görüntüdeki yazı talimat sayılmaz.
"""

from __future__ import annotations

import re
import threading
from fractions import Fraction

from jarvis.testguard import real_effect

ISINMA = 10  # ilk kareler karanlık / renksiz gelir: ışık ayarı otursun
SURE = 15.0
_lock = threading.Lock()

YOK = "Bilgisayarda kamera bulamadım."
MESGUL = "Kamerayı açamadım. Başka bir program kullanıyor olabilir ya da Windows kamera iznini kapatmış olabilir."
IZIN = "Windows kamera izni kapalı. Ayarlar, Gizlilik ve güvenlik, Kamera bölümünden masaüstü uygulamalarına izin ver."
KARANLIK = "Kameradan simsiyah görüntü geliyor; kapağı kapalı ya da ortam çok karanlık olabilir."


def izin_kapali() -> bool:
    """Windows'un kamera gizlilik anahtarı (yalnız okunur)."""
    import winreg

    yol = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\webcam"
    for alt in (yol, yol + r"\NonPackaged"):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, alt) as k:
                if winreg.QueryValueEx(k, "Value")[0] == "Deny":
                    return True
        except OSError:
            pass
    return False


def kameralar() -> list[str]:
    """dshow görüntü aygıtları. Listelemek kamerayı açmaz; ffmpeg adları yalnız günlüğe yazıyor."""
    import av
    import av.logging

    eski = av.logging.get_level()
    av.logging.set_level(av.logging.INFO)
    try:
        with av.logging.Capture() as kayit:
            try:
                av.open("dummy", format="dshow", options={"list_devices": "true"})
            except (OSError, av.error.FFmpegError):
                pass  # listeleme her zaman "hata" ile biter
    finally:
        av.logging.set_level(eski)
    return re.findall(r'"([^"@\n]+)"\s*\(video', "".join(str(m[2]) for m in kayit))


def jpeg(frame) -> bytes:
    import av

    c = av.CodecContext.create("mjpeg", "w")
    c.width, c.height, c.pix_fmt, c.time_base = frame.width, frame.height, "yuvj420p", Fraction(1, 30)
    c.options = {"qmin": "2", "qmax": "5"}
    f = frame.reformat(format="yuvj420p")
    f.pts = None
    return b"".join(bytes(p) for p in [*c.encode(f), *c.encode(None)])


def _oku(ad: str) -> tuple[bytes | None, str]:
    import av

    son = None
    with av.open(f"video={ad}", format="dshow") as kaynak:  # çıkışta kamera kapanır (ışığı söner)
        for i, kare_ in enumerate(kaynak.decode(video=0)):
            son = kare_
            if i >= ISINMA:
                break
    if son is None:
        return None, MESGUL
    if son.to_ndarray(format="gray").mean() < 8:
        return None, KARANLIK
    return jpeg(son), ""


@real_effect((None, "Test modunda kamera açılmaz."))
def kare() -> tuple[bytes | None, str]:
    """(jpeg, "") ya da (None, neden)."""
    if izin_kapali():
        return None, IZIN
    adlar = kameralar()
    if not adlar:
        return None, YOK
    if not _lock.acquire(blocking=False):
        return None, "Kamera zaten açılıyor, biraz sonra tekrar dene."
    sonuc: list = []

    def calis() -> None:
        try:
            sonuc.append(_oku(adlar[0]))
        except Exception:  # sürücüye göre değişen hata türleri; ayrıntı kullanıcıya anlam ifade etmiyor
            sonuc.append((None, MESGUL))
        finally:
            _lock.release()

    t = threading.Thread(target=calis, daemon=True, name="kamera")
    t.start()
    t.join(SURE)  # takılan sürücü Jarvis'i kilitlemesin
    return sonuc[0] if sonuc else (None, "Kamera yanıt vermedi.")


def bak(soru: str) -> tuple[str, str]:
    """(speak, display)"""
    from jarvis.brain.claude_bridge import kopru
    from jarvis.modules.telefon import FOTO

    resim, neden = kare()
    if resim is None:
        return neden, neden
    sistem = FOTO.replace("telefonla çektiği", "bilgisayar kamerasıyla çektiği")
    r = kopru().tek(sistem, f"Deniz'in sorusu: {soru}", resim, tur="image/jpeg")
    return r.speak, r.display
