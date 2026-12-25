"""Gösteri (26 Ara, Deniz'in isteği): "kendini göster" → Jarvis kendini ~1 dakikada tanıtır. HUD'u açar, canlı yazıyı, görev adımlarını,
renklerini ve Ultron yüzünü gösterir. Hiçbir iş yapmaz: ışık, müzik, uygulama, ayar ve gerçek mod değişmez, örnekler yalnız çizimdir.
Program ve ödev kartları gösteri boyunca gizlenir (yanında başkası var). "Dur", Tab ya da yeni bir komut bitirir."""

from __future__ import annotations

import logging
import threading
import time

from jarvis.testguard import real_effect, testing

log = logging.getLogger("jarvis.gosteri")
_dur = threading.Event()
_is: threading.Thread | None = None

SELAM = "Merhaba, ben Jarvis. Deniz'in bilgisayarında yaşıyorum."
DINLE = "Benimle konuşmak için adımı söylemen yeter. Söylediklerin, sen konuşurken ekrana düşer."
ORNEK_SOZ = "Jarvis, ışığı biraz kıs ve sakin bir şeyler çal"
YEREL = "Işığı, müziği, pencereleri ve hatırlatmaları ben hallederim. Sesini bu bilgisayarda, kendi başıma yazıya çeviririm."
GOREV = "Daha uzun bir iş verirsen ekrana bakar, adım adım yaparım. Adımlarımı da böyle görürsün."
ADIMLAR = ["Açtım: Chrome", "Yazdım: hafta sonu hava durumu", "Tıkladım: Cumartesi"]
RENK = "Rengimi de seçebilirsin."
OBUR = "Bir de öbür yüzüm var."
ULTRON = "Ben Ultron. Az konuşurum, işi bitiririm. Kibarlığı Jarvis'e bıraktım."
SON = "Onu fazla ciddiye alma. Sıra sende Deniz, bir şey iste."
SOZLER = [(SELAM, False), (DINLE, False), (YEREL, False), (GOREV, False), (RENK, False), (OBUR, False), (ULTRON, True), (SON, False)]


class _Bitti(Exception):
    pass


def suruyor() -> bool:
    return _is is not None and _is.is_alive()


def basla() -> str:
    global _is
    from jarvis.agent import core

    if suruyor():
        return "Zaten gösterinin ortasındayım."
    if core.running():
        return "Önce elimdeki görevi bitireyim, sonra gösteririm."
    if not testing():
        _dur.clear()
        _is = threading.Thread(target=_calis, daemon=True, name="gosteri")
        _is.start()
    return "Memnuniyetle."


def dur() -> bool:
    if not suruyor():
        return False
    _dur.set()
    return True


def _bekle(sn: float) -> None:
    if _dur.wait(sn):
        raise _Bitti


def _soyle(metin: str, kalin: bool = False) -> None:
    from jarvis.voice.kulak import ses

    if _dur.is_set():
        raise _Bitti
    ses.soyle(metin, kart={"ben": metin, "baslik": "Ultron" if kalin else "Jarvis", "sure": max(6, len(metin) / 11)}, kalin=kalin)
    if ses.dur.is_set():  # "dur" dendi, Tab'a basıldı ya da yeni bir komut geldi
        raise _Bitti


@real_effect("")
def _pano() -> str:
    from jarvis.modules import kisayol

    return kisayol.pano()


def _hazirla() -> None:
    """Sözler önden seslendirilir (bir kez; sonra önbellekten gelir): sahneler arasında boşluk kalmasın."""
    from jarvis.voice import tts

    for metin, kalin in SOZLER:
        for p in tts.parcala(metin):
            if _dur.is_set():
                return
            tts.hazirla(p, kalin)


def _canli_yazi() -> None:
    from jarvis.modules import kure

    sozler = ORNEK_SOZ.split()
    kure.kart(sen="", ben="", baslik="Dinliyorum", sure=8)
    kure.durum("listening")
    for i in range(1, len(sozler) + 1):
        kure.canli(" ".join(sozler[:i]))
        kure.seviye([0.35 + 0.5 * (i % 3) / 2])
        _bekle(0.24)
    kure.seviye([])
    _bekle(0.8)
    kure.kart(sen=ORNEK_SOZ, ben="", sure=4)
    kure.durum("thinking")
    _bekle(0.7)


def _adimlar() -> None:
    from jarvis.modules import kure

    simdi = ["Uygulamayı açıyorum", "Aramayı yazıyorum", "Doğru günü buluyorum", "Bitti"]
    for i, s in enumerate(simdi):
        if _dur.wait(1.5 if i else 0.3):
            return
        kure.gorev("Örnek görev", ADIMLAR[:i], s, ornek=True)


def _calis() -> None:
    from jarvis.modules import kure, ultron
    from jarvis.voice import kulak

    R = ultron.RENKLER
    try:
        threading.Thread(target=_hazirla, daemon=True, name="gosteri-ses").start()
        kure.sahne("jarvis", R["mavi"])
        _pano()
        t = time.monotonic()
        while kulak.ses.metin and time.monotonic() - t < 10:  # "Memnuniyetle." bitsin
            _bekle(0.1)
        _bekle(0.6)
        _soyle(SELAM)
        _soyle(DINLE)
        _canli_yazi()
        _soyle(YEREL)
        adim = threading.Thread(target=_adimlar, daemon=True, name="gosteri-adim")
        adim.start()
        _soyle(GOREV)
        adim.join(8)
        _bekle(1.2)
        kure.gorev("")
        _soyle(RENK)
        for r in ("yeşil", "mor", "turuncu", "mavi"):
            kure.sahne("jarvis", R[r])
            _bekle(1.1)
        _soyle(OBUR)
        kure.sahne("ultron", R["kırmızı"])
        _bekle(1.4)
        _soyle(ULTRON, True)
        _bekle(0.5)
        kure.sahne("jarvis", R["mavi"])
        _bekle(1.0)
        _soyle(SON)
        kulak.kulak.takip_son = time.monotonic() + kulak.TAKIP
    except _Bitti:
        log.info("Gösteri yarıda kesildi")
    except Exception:  # noqa: BLE001
        log.exception("Gösteri")
    finally:
        _dur.set()  # adım çizen iş parçacığı da dursun
        kure.gorev("")
        kure.sahne(None)
        kure.seviye([])
        if not kulak.ses.metin and not kulak.kulak.mesgul:  # yeni komut geldiyse onun durumuna karışma
            kure.durum("idle")
