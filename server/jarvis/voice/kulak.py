"""Kulak (24 Ara): HUD kapalıyken de "Jarvis, …" / "Ultron, …" duyar, Tab basılıyken doğrudan dinler, cevabı PC'den okur.

Mikrofon winmm waveIn ile (ek paket yok), 16 kHz tek kanal. Konuşma parçaları yalnız bu bilgisayardaki Whisper'a gider; adla
başlamayan konuşma atılır, loglanmaz, saklanmaz. HUD açık ve dinliyorsa kulak susar (aynı cümle iki kez işlenmesin); Tab hep çalışır.
Jarvis konuşurken yalnız "dur/sus…" ya da "Jarvis, …" dinlenir; kendi yankısı okunan metinle karşılaştırılıp elenir (`wake.kes`).
"""

from __future__ import annotations

import asyncio
import ctypes
import io
import logging
import math
import queue
import re
import tempfile
import threading
import time
import wave
from concurrent.futures import ThreadPoolExecutor
from ctypes import wintypes as w
from pathlib import Path

from jarvis.testguard import real_effect, testing

log = logging.getLogger("jarvis.kulak")
SR, KARE = 16000, 1024  # 64 ms
DOLGU = 1.8  # listedeki işler ~1,2 sn sürer, onlarda çalmasın
MIN_RMS, BITIS, ERKEN, ON_KAYIT, TAKIP, YENI = 0.0022, 0.75, 0.25, 0.6, 30.0, 8.0  # YENI: takip süresinin her cümleyi kabul eden başı (wake.takip)
CANLI = 0.55  # söz sürerken ekrandaki yazı en sık bu kadar saniyede bir yenilenir
TAM = 0.4  # yazıya çevrilen söz sonu belli bir komutsa bu kadar sessizlik yeter
# Peşine söz eklenmeyen, yanlış bölünse de zararsız işler. "Işığı aç, 5 dakika sonra kapat" ya da "Chrome'u aç, …" gibi süren sözler bilerek yok
_TAM_IS = {"kaydir", "video", "kisayol", "muzik_durdur", "muzik_sonraki", "muzik_onceki", "muzik_devam"}
YANKI = 1.0  # konuşma bittikten sonra bu kadar içinde başlayan parça kendi sesi olabilir
AYAR = "kulak"  # KV: "0" = sürekli dinleme kapalı (Tab yine çalışır)


# ── Mikrofon ──
class _WAVEHDR(ctypes.Structure):
    _fields_ = [("lpData", ctypes.c_void_p), ("dwBufferLength", w.DWORD), ("dwBytesRecorded", w.DWORD), ("dwUser", ctypes.c_size_t),
                ("dwFlags", w.DWORD), ("dwLoops", w.DWORD), ("lpNext", ctypes.c_void_p), ("reserved", ctypes.c_size_t)]


class _WFX(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("tag", w.WORD), ("ch", w.WORD), ("rate", w.DWORD), ("avg", w.DWORD), ("align", w.WORD), ("bits", w.WORD), ("cb", w.WORD)]


class Mikrofon:
    """Varsayılan mikrofon. `kareler()` None verirse aygıt gitti (kulaklık çıktı, uyku): yeniden açılır."""

    @real_effect(None)
    def ac(self, no: int = -1):
        """no: aygıt sırası, -1 = Windows varsayılanı."""
        mm = self.mm = ctypes.WinDLL("winmm")
        self.h = ctypes.c_void_p()
        f = _WFX(1, 1, SR, SR * 2, 2, 16, 0)
        if mm.waveInOpen(ctypes.byref(self.h), ctypes.c_uint(no & 0xFFFFFFFF), ctypes.byref(f), None, None, 0):
            self.h = None
            raise OSError("mikrofon açılamadı")
        self.tampon = [ctypes.create_string_buffer(KARE * 2) for _ in range(16)]
        self.bas = []
        for b in self.tampon:
            d = _WAVEHDR(ctypes.cast(b, ctypes.c_void_p), KARE * 2)
            mm.waveInPrepareHeader(self.h, ctypes.byref(d), ctypes.sizeof(d))
            mm.waveInAddBuffer(self.h, ctypes.byref(d), ctypes.sizeof(d))
            self.bas.append(d)
        self.sira, self.son = 0, time.monotonic()
        mm.waveInStart(self.h)
        return self

    def kareler(self):
        import numpy as np

        out = []
        while self.bas[self.sira].dwFlags & 1:  # WHDR_DONE
            d = self.bas[self.sira]
            out.append(np.frombuffer(self.tampon[self.sira].raw[:d.dwBytesRecorded], "<i2").astype(np.float32) / 32768)
            d.dwFlags &= ~1
            if self.mm.waveInAddBuffer(self.h, ctypes.byref(d), ctypes.sizeof(d)):
                return None
            self.sira = (self.sira + 1) % len(self.bas)
        if out:
            self.son = time.monotonic()
        return None if time.monotonic() - self.son > 3 else out

    def kapat(self) -> None:
        if self.h:
            self.mm.waveInReset(self.h)
            for d in self.bas:
                self.mm.waveInUnprepareHeader(self.h, ctypes.byref(d), ctypes.sizeof(d))
            self.mm.waveInClose(self.h)
            self.h = None


class Secici:
    """Hangi mikrofon? Varsayılan, kapalı bir kablosuz kulaklıksa tam sessizlik gelir (24 Ara: JBL): sıradaki aygıta geçilir.
    Yedekteyken 5 dakikada bir varsayılana dönülüp bakılır. Hepsi sessizse en yüksek gürültülü olanda kalınır."""

    OLU, BEKLE, DON = 6e-5, 2.5, 300.0

    def __init__(self, sayi):
        self.sayi, self.no, self.denenen = sayi, -1, {}
        self.t0 = self.canli = 0.0

    def acildi(self, simdi: float) -> None:
        self.t0, self.canli, self.tepe = simdi, 0.0, 0.0

    def kare(self, rms: float, simdi: float, mesgul: bool = False) -> bool:
        """True: başka aygıta geç (`no` değişti)."""
        self.tepe = max(self.tepe, rms)
        if rms > self.OLU:
            self.canli, self.denenen = simdi, {}
        if mesgul:
            return False
        if self.no != -1 and simdi - self.t0 > self.DON:
            self.no, self.denenen = -1, {}
            return True
        if simdi - max(self.t0, self.canli) < (self.BEKLE if not self.canli else 20) or self.denenen.get("bitti"):
            return False
        self.denenen[self.no] = self.tepe
        kalan = [i for i in range(self.sayi()) if i not in self.denenen]
        yeni = kalan[0] if kalan else max((k for k in self.denenen), key=lambda k: self.denenen[k])
        if not kalan:
            self.denenen["bitti"] = 1
        degisti, self.no = yeni != self.no, yeni
        return degisti


class Nobetci:
    """Yedek mikrofondayken varsayılan da açık durur; ses verdiği an ona dönülür ve sözün başı ondan alınır.
    27 Ara: Windows'un gürültü bastırması sessiz odada tam sıfır veriyor, `Secici` bunu kapalı kulaklık sanıp boğuk mikrofona geçti;
    Deniz'in 20 cümlesinin neredeyse hiçbiri anlaşılmadı."""

    SAKLA = 20  # kare, ~1,3 sn

    def __init__(self):
        self.on, self.sesli = [], 0

    def kare(self, f) -> list | None:
        """Varsayılan mikrofondan bir kare → uyandıysa biriken kareler."""
        self.on = (self.on + [f])[-self.SAKLA:]
        rms = math.sqrt(float((f * f).mean())) if len(f) else 0.0
        self.sesli = self.sesli + 1 if rms > MIN_RMS else 0
        return self.on if self.sesli >= 2 else None


def _wav(pcm) -> bytes:
    import numpy as np

    b = io.BytesIO()
    with wave.open(b, "wb") as d:
        d.setnchannels(1)
        d.setsampwidth(2)
        d.setframerate(SR)
        d.writeframes((np.clip(pcm, -1, 1) * 32767).astype("<i2").tobytes())
    return b.getvalue()


# ── Hoparlör ──
class Ses:
    """Tek seferde tek konuşma; `kes()` anında susturur."""

    def __init__(self):
        self.kilit, self.dur, self.metin = threading.Lock(), threading.Event(), ""
        self.son, self.bitti = "", -1e9  # en son okunan metin ve bittiği an: hemen ardından duyulan aynı söz yankıdır
        self.soz_sonu = 0.0  # cevaplanan sözün bittiği an (yalnız süre ölçümü)
        self.basladi = 0.0  # hoparlörden ses ne zaman çıkmaya başladı (0: daha çıkmadı)

    def kes(self) -> None:
        self.dur.set()

    def _kalan(self, devam: queue.Queue) -> str:
        while not self.dur.is_set():
            try:
                return devam.get(timeout=0.05)
            except queue.Empty:
                pass
        return ""

    @real_effect(None)
    def soyle(self, metin: str, kart: dict | None = None, kalin: bool | None = None, devam: queue.Queue | None = None) -> None:
        """Okur, bitene ya da kesilene kadar bekler. devam: metnin kalanı buradan gelir (Claude hâlâ yazıyor); "" = kalan yok."""
        import winsound

        import numpy as np
        from faster_whisper.audio import decode_audio

        from jarvis.modules import kure
        from jarvis.voice import tts

        with self.kilit:
            self.dur.clear()
            self.basladi, self.metin = 0.0, metin
            if kart is not None:
                kure.kart(**kart)
            try:
                parcalar, i = tts.parcala(metin), -1
                while not self.dur.is_set():
                    i += 1
                    if i == len(parcalar) and devam is not None:
                        kalan = self._kalan(devam)
                        devam = None
                        if kalan:
                            self.metin = metin = f"{metin} {kalan}"
                            parcalar += tts.parcala(kalan)
                    if i == len(parcalar):
                        break
                    p = parcalar[i]
                    if i + 1 < len(parcalar):  # bu okunurken sıradaki cümle hazırlansın
                        threading.Thread(target=tts.hazirla, args=(parcalar[i + 1], kalin), daemon=True, name="tts-sonraki").start()
                    sp = tts.synthesize(p, kalin)
                    if self.dur.is_set():
                        break
                    pcm = decode_audio(io.BytesIO(sp.audio), sampling_rate=24000)
                    yol = Path(tempfile.gettempdir()) / f"jarvis-ses-{threading.get_ident()}.wav"
                    with wave.open(str(yol), "wb") as d:
                        d.setnchannels(1)
                        d.setsampwidth(2)
                        d.setframerate(24000)
                        d.writeframes((np.clip(pcm, -1, 1) * 32767).astype("<i2").tobytes())
                    kure.durum("speaking")
                    kure.seviye(tts.envelope(sp.audio))
                    if not self.basladi:
                        self.basladi = time.monotonic()
                        if 0 < self.basladi - self.soz_sonu < 30:
                            log.info("Söz sonundan sese: %d ms", (self.basladi - self.soz_sonu) * 1000)
                        self.soz_sonu = 0.0
                    kure.okunan(metin, sum(map(len, parcalar[:i])) + i, len(p), len(pcm) / 24000)
                    winsound.PlaySound(str(yol), winsound.SND_FILENAME | winsound.SND_ASYNC)
                    kesildi = self.dur.wait(len(pcm) / 24000 + 0.05)
                    winsound.PlaySound(None, 0)
                    yol.unlink(missing_ok=True)
                    if kesildi:
                        break
            except Exception:  # noqa: BLE001 - ses olmazsa cevap kartta yazılı kalır
                log.exception("PC'de seslendirilemedi")
            finally:
                if self.basladi:
                    self.son, self.bitti = metin, time.monotonic()
                self.metin = ""
                kure.seviye([])
                kure.okunan("", 0, 0, 0)
                kure.durum("idle")


ses = Ses()


class Akis:
    """Claude cevabı yazarken ilk cümleyi okumaya başlar. Kısa cevapta beklemez de başlamaz da: "Tamam" bir iş olabilir, sonucu söylenecek."""

    EN_AZ = 70

    def __init__(self, basla=None):
        self.basla, self.ilk, self.tam, self.is_, self.q = basla, "", "", None, queue.Queue()

    def __call__(self, metin: str, bitti: bool) -> None:
        from jarvis.voice import tts

        if not self.ilk:
            p = tts.parcala(metin)
            if len(tts.clean(metin)) < self.EN_AZ or len(p) < 2 and not bitti:
                return
            self.ilk = p[0]
            if self.basla:
                self.basla(self.ilk)
            self.is_ = threading.Thread(target=ses.soyle, args=(self.ilk,), kwargs={"devam": self.q}, daemon=True, name="kulak-akis")
            self.is_.start()
        if bitti:
            self.tam = tts.clean(metin)
            self.q.put(self.tam[len(self.ilk):].strip() if self.tam.startswith(self.ilk) else " ".join(tts.parcala(metin)[1:]))

    def bitir(self, soyle: str) -> str:
        """Okuma bitene kadar bekler → hâlâ söylenmesi gereken metin (cevap akandan farklı çıktıysa)."""
        from jarvis.voice import tts

        if not self.is_:
            return soyle
        self.q.put("")
        self.is_.join(180)
        return "" if ses.dur.is_set() or tts.clean(soyle) == self.tam else soyle


class _Bos:
    """Wispr yok."""

    def bas(self) -> None: ...

    def birak(self) -> None: ...

    def al(self) -> str:
        return ""


# ── Dinleme ──
class Kulak:
    def __init__(self, cevapla=None, yaz=None, wispr=None):
        self.akar = cevapla is None              # cevap yazılırken okunabilir
        self.cevapla = cevapla or _cevapla       # komut → (söylenecek, gösterilecek)
        self.yaz = yaz or _yaz                   # wav → metin, emin mi
        self.yaz_dur = yaz or _yaz_dur           # aynısı, yalnız "dur" arar
        self.yaz_canli = None if yaz else _yaz_canli  # söz sürerken ekrana yazılan kaba metin
        self.kaba = None                         # süren kaba çeviri
        self.kaba_t = 0.0
        self.kaba_yok = 0                        # bu parçada kaç kez adsız çıktı
        self.kaba_var = False                    # ekranda canlı yazı duruyor
        self.aygit = -1                          # hangi mikrofon (-1 varsayılan)
        self.on: list = []                       # ön kayıt
        self.parca: list | None = None
        self.sessiz = self.sesli = 0.0
        self.okunan = ""                         # parça başlarken Jarvis'in okuduğu ya da az önce bitirdiği metin
        self.gecmis: list[float] = []
        self.taban = 0.0008
        self.tab: float | None = None            # Tab basılı: başladığı an
        self.tab_iptal = False
        self.takip_son = 0.0                     # bu ana kadar ad söylemeden de dinler
        self.mesgul = False
        self.hud_son = -1e9                      # HUD en son ne zaman "ben dinliyorum" dedi
        self.wispr = wispr or _Bos()             # Tab'da Wispr Flow da dinler (voice/wispr.py)
        self.is_: queue.Queue = queue.Queue(maxsize=3)
        self.isci = None
        self.istek_son = -1e9                    # HUD en son ne zaman "sen dinle" dedi
        self.istekli: dict = {}                  # /api/kulak'ı bilen HUD sayfaları
        self.isteyen: dict = {}                  # ... ve dinlememi isteyenler
        self.canli = -1e9                        # mikrofondan son ses ne zaman geldi
        self.erken = None                        # bitmek üzere olan cümle için önden başlayan yazıya çevirme
        self.havuz = ThreadPoolExecutor(1, "kulak-erken")
        self.yokla = None                        # Jarvis konuşurken/düşünürken "dur" dendi mi diye bakılan son parça
        self.yokla_t = 0.0
        self.sessiz_ger = self.son_sessiz = 0.0
        self.vazgec = False                      # düşünürken "dur" dendi: gelen cevap okunmaz

    # HUD ve Tab
    def hud(self, dinle: int, kim: str) -> None:
        """HUD'un bildirimi. 2 = HUD'un kendi hoparlörü çalıyor (müzikli özet): sus. 1 = kendi mikrofonuyla dinliyor: kulağı bilen yeni HUD
        ise susma, mikrofonum açılınca HUD bana geçer; yalnız eski HUD'a yer ver."""
        t = time.monotonic()
        if dinle == 2 or dinle == 1 and t - self.istekli.get(kim, -1e9) > 12:
            self.hud_son = t

    def istek(self, dinle: bool, kim: str) -> None:
        t = time.monotonic()
        self.istekli = {k: v for k, v in self.istekli.items() if t - v < 12 and k != kim} | {kim: t}
        self.isteyen = {k: v for k, v in self.isteyen.items() if t - v < 6 and k != kim} | ({kim: t} if dinle else {})
        self.istek_son = max(self.isteyen.values(), default=-1e9)  # biri kapattıysa öbür açık HUD için dinlemeyi sürdür

    def dinlemeli(self) -> bool:
        """Deniz'in sürekli dinleme ayarı açık ya da HUD açık ve dinlememi istiyor."""
        return acik() or time.monotonic() - self.istek_son < 6

    def saglikli(self) -> bool:
        """Kulak gerçekten duyuyor: HUD kendi mikrofonunu açmaz, bunun durumunu gösterir."""
        return self.dinlemeli() and time.monotonic() - self.canli < 3

    def hud_dinliyor(self) -> bool:
        return time.monotonic() - self.hud_son < 9

    def tabda(self) -> bool:
        """HUD aynı cümleyi ikinci kez işlemesin."""
        return self.tab is not None or time.monotonic() - getattr(self, "tab_son", -1e9) < 2.5

    def tab_bas(self) -> None:
        from jarvis.modules import kure
        from jarvis.voice import stt

        stt.hazirla()  # model boşta indiyse konuşurken geri yüklensin
        ses.kes()
        self.tab, self.tab_iptal = time.monotonic(), False
        self.parca, self.sessiz, self.sesli = list(self.on[-6:]), 0.0, 0.0
        self.kaba, self.kaba_t, self.kaba_yok = None, time.monotonic(), 0
        kure.durum("listening")
        kure.kart(baslik="Dinliyorum", ben="", sure=60)
        self.wispr.bas()

    def tab_birak(self, iptal: bool = False) -> None:
        self.tab_iptal = iptal
        if self.tab is not None:
            self.tab_son = time.monotonic()
            p, self.parca, t0, self.tab = self.parca, None, self.tab, None
            self.wispr.birak()
            from jarvis.modules import kure

            if iptal or not p or time.monotonic() - t0 < 0.25:
                kure.durum("idle")
                kure.kart(sure=0)
                return
            kure.durum("thinking")
            self._gonder(p, "tab")

    # Ses akışı
    def besle(self, f) -> None:
        """Bir mikrofon karesi (float32, 16 kHz)."""
        import numpy as np

        sn, self.canli = len(f) / SR, time.monotonic()
        rms = math.sqrt(float((f * f).mean())) if len(f) else 0.0
        self.gecmis = (self.gecmis + [rms])[-64:]
        if len(self.gecmis) >= 12:
            self.taban = max(0.0003, sorted(self.gecmis)[len(self.gecmis) // 5])
        if self.tab is not None:
            if self.parca is not None and sum(map(len, self.parca)) < SR * 60:
                self.parca.append(f)
                self._canli_yaz("tab")
            from jarvis.modules import kure

            kure.seviye([min(1.0, rms / max(self.taban * 12, 0.03))])
            return
        konusuyor = bool(ses.metin) or self.mesgul  # düşünürken de "dur" duyulsun
        if self.hud_dinliyor() or not self.dinlemeli():
            self.on, self.parca, self.erken = (self.on + [f])[-10:], None, None
            self._canli_sil()
            return
        esik = max(self.taban * 3, MIN_RMS)
        if konusuyor:  # kendi sesinden sızan düzeyin belirgin üstü
            esik = max(esik, sorted(self.gecmis)[len(self.gecmis) // 2] * 2.0)
        if self.parca is None:
            self.on = (self.on + [f])[-int(ON_KAYIT * SR / KARE + 1):]
            self.sesli = self.sesli + sn if rms > esik else 0.0
            if self.sesli >= 0.12:
                self.parca, self.on, self.sessiz, self.tepe = self.on, [], 0.0, rms
                bas = time.monotonic() - self.sesli
                self.kaba, self.kaba_t, self.kaba_yok = None, time.monotonic(), 0
                self.okunan = ses.metin or (ses.son if bas - ses.bitti < YANKI else "")
                self.takipte = "" if bas >= self.takip_son else "takip" if bas < self.takip_son - TAKIP + YENI else "takip2"
            return
        self.parca.append(f)
        self.tepe = max(self.tepe, rms)
        self.sessiz = 0.0 if rms > esik * 0.7 else self.sessiz + sn
        self.sessiz_ger = self.sessiz  # "tam komut" sessizliği uzatılmış sayar, ölçüm gerçeğini ister
        if not self.sessiz:
            self.erken = None  # konuşma sürüyor: önden çevrilen eksik kaldı
        uzun = sum(map(len, self.parca)) / SR
        belirgin = uzun > 0.5 and self.tepe >= max(MIN_RMS * 2, self.taban * 4)
        if belirgin and not konusuyor and self.erken is None and ERKEN <= self.sessiz < BITIS:
            self.erken = self.havuz.submit(self._erken_yaz, _wav(np.concatenate(self.parca)), uzun)  # sessizliğin kalanını boşa bekleme
        if belirgin and not konusuyor:
            self._canli_yaz(self.takipte or "ad")
        if konusuyor and belirgin and self._dur_yokla():
            self.parca, self.sesli = None, 0.0
            return
        if self.erken is not None and self.erken.done() and not self.erken.exception():  # "dur" için cümle sonunu bekleme
            from jarvis.voice import wake

            r = self.erken.result()
            if wake.dur_mu(r[0]) or len(r) > 2 and r[2] and self.sessiz >= TAM:
                self.sessiz = max(self.sessiz, BITIS)
        if self.sessiz >= (0.35 if konusuyor else BITIS) or uzun > (2.8 if konusuyor else 15):
            p, self.parca, self.sesli = self.parca, None, 0.0
            hazir, self.erken = self.erken, None
            self.son_sessiz = self.sessiz_ger
            if not belirgin:
                self._canli_sil()
                self._kayit(np.concatenate(p), "", False, "kısa ya da kısık", False)
            if belirgin:
                self._gonder(p, "kes" if konusuyor else self.takipte or "ad", ses.metin if konusuyor else self.okunan, hazir)

    def _erken_yaz(self, wav: bytes, uzun: float) -> tuple:
        from jarvis.voice import wake

        if uzun < 1.6 and wake.durdurulacak():  # kaydırma/görev sürüyor: kısa söz büyük ihtimalle "dur"
            r = self.yaz_dur(wav)
            if r[1] and wake.dur_mu(r[0]):
                return r
        metin, emin = self.yaz(wav)
        return metin, emin, emin and _tam_komut(metin)

    def _canli_yaz(self, tur: str) -> None:
        """Söz sürerken duyduğum ekrana yazılır. Bana söylenmemiş söz ekrana HİÇ çıkmaz: metin kabul kuralından geçmeden gösterilmez."""
        import numpy as np

        from jarvis.modules import kure
        from jarvis.voice import wake

        if not self.yaz_canli:
            return
        if self.kaba is not None:
            if not self.kaba.done():
                return
            is_, self.kaba = self.kaba, None
            metin = "" if is_.exception() else is_.result()
            if metin and (tur == "tab" or (wake.takip(metin, tur == "takip") if tur in ("takip", "takip2") else wake.addressed(metin))[0]):
                if not self.kaba_var and tur != "tab":
                    kure.durum("listening")
                self.kaba_var = True
                kure.canli(metin)
            elif metin:
                self.kaba_yok += 1
        t = time.monotonic()
        # Sessizlikte başlatılmaz (asıl çeviri beklemesin); iki kez adsız çıkan söz bana değildir, boşuna çevrilmez
        if not self.sessiz and self.kaba_yok < 2 and t - self.kaba_t >= CANLI and sum(map(len, self.parca)) > SR * 0.8:
            self.kaba_t = t
            self.kaba = self.havuz.submit(self.yaz_canli, _wav(np.concatenate(self.parca)[-12 * SR:]))

    def _canli_sil(self) -> None:
        """Ekrandaki canlı yazı bir komuta dönmedi."""
        if self.kaba_var:
            from jarvis.modules import kure

            self.kaba_var = False
            kure.kart(sure=0)
            kure.canli("")
            if not self.mesgul and not ses.metin:
                kure.durum("idle")

    def _dur_yokla(self) -> bool:
        """Kendi sesi sürdüğü için sessizlik gelmez, "dur" 2,8 sn bekliyordu (25 Ara): son 1,5 sn'ye 0,3 sn'de bir bakılır. True: durduruldu."""
        import numpy as np

        from jarvis.voice import wake

        t = time.monotonic()
        if self.yokla is not None and self.yokla[0].done():
            (is_, okunan), self.yokla = self.yokla, None
            metin, kesin = ("", False) if is_.exception() else is_.result()
            # Yalnız kesin olan: "iki bakış" ve "ardından sessizlik" kuralları Jarvis'in kendi sesiyle 30 cümlenin 3'ünde yanlış durdurdu (25 Ara)
            if kesin and wake.yankida_dur(metin, okunan):
                self._kayit(np.concatenate(self.parca), metin, kesin, "dur", True)
                self._durdur()
                return True
        if ses.metin and ses.basladi and t - ses.basladi < 1.0:  # ilk hecelerini "dur" sanıyor; Deniz de bu kadar erken kesmez
            return False
        if self.yokla is None and t - self.yokla_t >= 0.3:
            self.yokla_t = t
            self.yokla = (self.havuz.submit(self.yaz_dur, _wav(np.concatenate(self.parca)[-int(1.5 * SR):])), ses.metin)
        return False

    def _durdur(self) -> None:
        """Konuşmayı, bekleyen cevabı, süren görevi ve kaydırmayı durdurur."""
        from jarvis.voice import wake

        ses.kes()
        self.vazgec = self.mesgul
        if wake.durdurulacak():
            threading.Thread(target=self.cevapla, args=("dur",), daemon=True, name="kulak-dur").start()

    def _gonder(self, parca, tur: str, okunan: str = "", hazir=None) -> None:
        import numpy as np

        if tur == "kes":  # sıradaki işçi o an konuşuyor: ona bırakılırsa "dur" konuşma bitince işlenir
            if sum(x.name == "kulak-kes" for x in threading.enumerate()) < 3:
                threading.Thread(target=self._kes_isle, args=(np.concatenate(parca), okunan), daemon=True, name="kulak-kes").start()
            return
        try:
            self.is_.put_nowait((np.concatenate(parca), tur, okunan, hazir))
        except queue.Full:
            self._canli_sil()
            return
        if self.isci is None or not self.isci.is_alive():
            self.isci = threading.Thread(target=self._isle_hep, daemon=True, name="kulak-is")
            self.isci.start()

    def _kayit(self, pcm, metin: str, emin: bool, tur: str, kabul: bool) -> None:
        """Yalnız Deniz deneme kaydını açtıysa (voice/deneme.py)."""
        from jarvis.voice import deneme

        if deneme.acik():
            deneme.yaz(_wav(pcm), duyulan=metin, emin=emin, tur=tur, kabul=kabul, aygit=self.aygit, taban=round(self.taban, 5),
                       tepe=round(float(abs(pcm).max()), 4) if len(pcm) else 0, okunan=ses.metin[:80])

    def _kes_isle(self, pcm, okunan: str) -> None:
        try:
            self.isle(pcm, "kes", okunan)
        except Exception:  # noqa: BLE001
            log.exception("Kulak (kes)")

    def _isle_hep(self) -> None:
        while True:
            try:
                p = self.is_.get(timeout=30)
            except queue.Empty:
                return
            try:
                if self.isle(*p) is None and p[1] != "tab":
                    self._canli_sil()
            except Exception:  # noqa: BLE001
                log.exception("Kulak")
            finally:
                self.is_.task_done()

    def isle(self, pcm, tur: str, okunan: str = "", hazir=None) -> str | None:
        """Parçayı yazıya çevirir, Jarvis'e söylendiyse yapar. Dönen: çalıştırılan komut (test için)."""
        from jarvis.modules import kure
        from jarvis.voice import uydurma, wake

        ses.soz_sonu = 0.0 if tur == "kes" else time.monotonic() - self.son_sessiz
        metin, emin = hazir.result()[:2] if hazir else self.yaz(_wav(pcm))
        if tur == "tab":
            w = uydurma.temizle(self.wispr.al() or "")[0]
            self._kayit(pcm, metin, emin, f"tab, Wispr: {w}", bool(w or metin and emin))
            if w:  # Wispr daha iyi duyuyor; Whisper'ın farkı düzeltme sözlüğüne aday olur
                from jarvis.modules import sozluk

                if metin and emin:
                    sozluk.ogren(metin, w)
                metin, emin = w, True
            if not metin or not emin:
                kure.durum("idle")
                kure.kart(ben="Duyamadım, bir daha söyler misin?" if not metin else "Tam anlayamadım, bir daha söyler misin?", sure=4)
                return None
            komut = metin
        elif tur == "kes":
            tamam, komut = wake.kes(metin, okunan, emin)
            self._kayit(pcm, metin, emin, "konuşurken", tamam)
            if not tamam:
                return None
            if self.mesgul and not ses.metin and not wake.dur_mu(metin):  # düşünürken yalnız açık "dur"; yeni istek üstüne başlatılmaz
                return None
            if not komut:
                self._durdur()
                return "dur"
            ses.kes()
            komut = _hitapli(metin, komut)
        else:
            if not metin:
                self._kayit(pcm, "", False, tur, False)
                return None
            if wake.yanki(metin, okunan):
                self._kayit(pcm, metin, emin, "yankı", False)
                return None
            if tur == "ad" and wake.durdurulacak():  # görev ya da kaydırma sürüyor: süre geçse de açık isteği adsız al
                tur = "takip2"
            tamam, komut = wake.takip(metin, tur == "takip") if emin and tur in ("takip", "takip2") else wake.addressed(metin)
            self._kayit(pcm, metin, emin, tur, tamam)
            if not tamam or self.hud_dinliyor():
                return None
            komut = _hitapli(metin, komut)
        self.mesgul, self.vazgec, self.kaba_var = True, False, False
        kure.durum("thinking")
        kure.kart(sen=metin, ben="", sure=90)
        dolgu = threading.Timer(DOLGU, self._dolgu)  # uzun düşünürse sessiz kalma
        dolgu.daemon = True
        if tur not in ("takip", "takip2"):  # adsız cümle belki bana değildi
            dolgu.start()
        akis = Akis(lambda ilk: (dolgu.cancel(), kure.kart(sen=metin, ben=ilk, sure=90))) if self.akar else None
        try:
            soyle, goster = self.cevapla(komut, akis) if akis else self.cevapla(komut)
        except Exception:  # noqa: BLE001
            log.exception("Kulak komutu")
            soyle = goster = "Bir şey ters gitti, yapamadım."
        finally:
            dolgu.cancel()
            self.mesgul = False
        if self.vazgec:
            self.vazgec = False
            if akis:
                akis.q.put("")
            kure.durum("idle")
            kure.kart(sen=metin, ben="Tamam, bıraktım.", sure=3)
            return komut
        if not soyle and not goster:  # Claude: "bu bana söylenmedi"
            kure.durum("idle")
            kure.kart(sen="", ben="", sure=1)
            return None
        kure.kart(sen=metin, ben=_kisa(goster, soyle), sure=max(6, len(soyle) / 12))
        if kalan := akis.bitir(soyle) if akis else soyle:
            ses.soyle(kalan)
        self.takip_son = time.monotonic() + TAKIP
        return komut

    def _dolgu(self) -> None:
        import random

        from jarvis.api.app import FILLERS, FILLERS_ULTRON
        from jarvis.modules import ultron

        if self.mesgul and not ses.metin:
            ses.soyle(random.choice(FILLERS_ULTRON if ultron.aktif() else FILLERS))
            if self.mesgul:
                from jarvis.modules import kure

                kure.durum("thinking")

    def asila_don(self, kareler: list) -> None:
        """Varsayılan mikrofon ses verdi: yedekten alınan parça atılır, aynı sözün varsayılandan geleni işlenir."""
        self.aygit, self.gecmis, self.on, self.erken = -1, [], [], None
        self.parca, self.sessiz, self.sesli = ([] if self.tab is not None else None), 0.0, 0.0
        self._canli_sil()
        for f in kareler:
            self.besle(f)

    # Sürekli çalışan döngü
    def calis(self) -> None:
        mik = asil = None  # asil: yedekteyken arkada açık duran varsayılan mikrofon
        nobet, asil_t = Nobetci(), -1e9

        def birak() -> None:
            nonlocal asil
            if asil:
                asil.kapat()
                asil = None

        sec = Secici(lambda: ctypes.WinDLL("winmm").waveInGetNumDevs())
        while True:
            try:
                istenen = self.tab is not None or (self.dinlemeli() and not self.hud_dinliyor())
                if not istenen:
                    birak()
                    if mik:
                        mik.kapat()
                        mik = None
                    time.sleep(0.1)
                    continue
                if mik is None:
                    if sec.no == -1:
                        birak()
                    mik = Mikrofon().ac(sec.no)
                    if self.aygit != sec.no:
                        log.info("Mikrofon değişti: %d → %d", self.aygit, sec.no)
                    self.aygit = sec.no
                    sec.acildi(time.monotonic())
                    self.gecmis = []
                if sec.no != -1 and asil is None and time.monotonic() - asil_t > 10:
                    asil_t, nobet = time.monotonic(), Nobetci()
                    try:
                        asil = Mikrofon().ac(-1)
                    except OSError:
                        asil = None
                if asil:
                    ka, uyandi = asil.kareler(), None
                    if ka is None:
                        birak()
                    for f in ka or ():
                        uyandi = nobet.kare(f) or uyandi
                    if uyandi:
                        log.info("Mikrofon değişti: %d → -1 (varsayılan ses verdi)", sec.no)
                        mik.kapat()
                        mik, asil, sec.no = asil, None, -1
                        sec.acildi(time.monotonic())
                        self.asila_don(uyandi)
                        continue
                k = mik.kareler()
                if k is None:
                    mik.kapat()
                    mik = None
                    time.sleep(1)
                    continue
                gec = False
                for f in k:
                    self.besle(f)
                    gec = sec.kare(self.gecmis[-1], time.monotonic(), self.parca is not None and self.tab is None) or gec
                if gec:
                    mik.kapat()
                    mik = None
                    continue
                time.sleep(0.03)
            except OSError:
                mik = None
                if sec.no != -1:
                    sec.no = -1
                time.sleep(2 if self.tab is not None else 5)
            except Exception:  # noqa: BLE001
                log.exception("Kulak döngüsü")
                time.sleep(2)


def _kisa(goster: str, soyle: str) -> str:
    """Kartta gösterilecek: kısa cevapta ekran metni, uzunda konuşma metni."""
    from jarvis.voice.speech_text import strip_markup

    g = strip_markup(goster or "").strip()
    return g if 0 < len(g) <= 420 else soyle


def _hitapli(duyulan: str, komut: str) -> str:
    """Hangi adla başladıysa komutun başına konur: modu yönlendirici buna göre değiştirir."""
    from jarvis.modules import ultron

    from jarvis.voice import wake

    ad = {True: "Ultron", False: "Jarvis"}.get(ultron.hitap(wake.hitap_cumlesi(duyulan) or duyulan))
    if not ad or ultron.komut(komut) is not None:
        return komut or "jarvis"
    return f"{ad}, {komut}" if komut else ad


def _tam_komut(metin: str) -> bool:
    """Cümle bitmiş, sonu belli bir komut mu: sessizliğin kalanı beklenmez."""
    from jarvis.router import intents
    from jarvis.voice import wake

    if not re.search(r"[.!?]\s*$", metin) or metin.rstrip().endswith("..") or len(metin.split()) < 2:
        return False
    hitap, komut = wake.addressed(metin)
    return intents._planned(komut if hitap else metin, lambda ad: ad in _TAM_IS)


def _yaz_dur(wav: bytes) -> tuple[str, bool]:
    from jarvis.voice import stt

    return stt.dur_duy(wav)


def _yaz_canli(wav: bytes) -> str:
    from jarvis.voice import stt

    return stt.canli(wav)


def _yaz(wav: bytes) -> tuple[str, bool]:
    from jarvis.voice import stt

    t = stt.transcribe(wav, False)
    return t.text, not t.unsure


_dongu: asyncio.AbstractEventLoop | None = None


def _cevapla(komut: str, akis=None) -> tuple[str, str]:
    from jarvis.api.app import _answer
    from jarvis.storage.db import Device

    r = asyncio.run_coroutine_threadsafe(_answer(komut[:4000], Device(id=None, name="PC", token_hash=""), akis), _dongu).result(300)
    return r.speak, r.display


def acik(ac: bool | None = None) -> bool:
    global _acik, _acik_t
    from jarvis.storage.db import kv_get, kv_set

    if ac is not None:
        kv_set(AYAR, None if ac else "0")
        _acik_t = -1e9
        if ac:
            from jarvis.voice import stt

            stt.hazirla()
    if time.monotonic() - _acik_t > 2:  # saniyede 15 kare geliyor, her karede veritabanına bakma
        _acik, _acik_t = kv_get(AYAR) != "0", time.monotonic()
    return _acik


_acik, _acik_t = True, -1e9
kulak = Kulak()


def baslat(dongu) -> None:
    global _dongu
    _dongu = dongu
    if not testing():
        from jarvis.voice.wispr import wispr

        kulak.wispr = wispr
        threading.Thread(target=kulak.calis, daemon=True, name="kulak").start()
