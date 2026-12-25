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
import tempfile
import threading
import time
import wave
from ctypes import wintypes as w
from pathlib import Path

from jarvis.testguard import real_effect, testing

log = logging.getLogger("jarvis.kulak")
SR, KARE = 16000, 1024  # 64 ms
MIN_RMS, BITIS, ON_KAYIT, TAKIP, YENI = 0.0022, 0.75, 0.6, 30.0, 8.0  # YENI: takip süresinin her cümleyi kabul eden başı (wake.takip)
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

    def kes(self) -> None:
        self.dur.set()

    @real_effect(None)
    def soyle(self, metin: str, kart: dict | None = None, kalin: bool | None = None) -> None:
        """Okur, bitene ya da kesilene kadar bekler."""
        import winsound

        import numpy as np
        from faster_whisper.audio import decode_audio

        from jarvis.modules import kure
        from jarvis.voice import tts

        with self.kilit:
            self.dur.clear()
            self.metin = metin
            if kart is not None:
                kure.kart(**kart)
            try:
                parcalar = tts.parcala(metin)
                for i, p in enumerate(parcalar):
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
                    winsound.PlaySound(str(yol), winsound.SND_FILENAME | winsound.SND_ASYNC)
                    kesildi = self.dur.wait(len(pcm) / 24000 + 0.05)
                    winsound.PlaySound(None, 0)
                    yol.unlink(missing_ok=True)
                    if kesildi:
                        break
            except Exception:  # noqa: BLE001 - ses olmazsa cevap kartta yazılı kalır
                log.exception("PC'de seslendirilemedi")
            finally:
                self.metin = ""
                kure.seviye([])
                kure.durum("idle")


ses = Ses()


class _Bos:
    """Wispr yok."""

    def bas(self) -> None: ...

    def birak(self) -> None: ...

    def al(self) -> str:
        return ""


# ── Dinleme ──
class Kulak:
    def __init__(self, cevapla=None, yaz=None, wispr=None):
        self.cevapla = cevapla or _cevapla       # komut → (söylenecek, gösterilecek)
        self.yaz = yaz or _yaz                   # wav → metin, emin mi
        self.on: list = []                       # ön kayıt
        self.parca: list | None = None
        self.sessiz = self.sesli = 0.0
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

    # HUD ve Tab
    def hud_dinliyor(self) -> bool:
        return time.monotonic() - self.hud_son < 9

    def tabda(self) -> bool:
        """HUD aynı cümleyi ikinci kez işlemesin."""
        return self.tab is not None or time.monotonic() - getattr(self, "tab_son", -1e9) < 2.5

    def tab_bas(self) -> None:
        from jarvis.modules import kure

        ses.kes()
        self.tab, self.tab_iptal = time.monotonic(), False
        self.parca, self.sessiz, self.sesli = list(self.on[-6:]), 0.0, 0.0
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
        sn = len(f) / SR
        rms = math.sqrt(float((f * f).mean())) if len(f) else 0.0
        self.gecmis = (self.gecmis + [rms])[-64:]
        if len(self.gecmis) >= 12:
            self.taban = max(0.0003, sorted(self.gecmis)[len(self.gecmis) // 5])
        if self.tab is not None:
            if self.parca is not None and sum(map(len, self.parca)) < SR * 60:
                self.parca.append(f)
            from jarvis.modules import kure

            kure.seviye([min(1.0, rms / max(self.taban * 12, 0.03))])
            return
        konusuyor = bool(ses.metin)
        if self.mesgul or self.hud_dinliyor() or not acik():
            self.on, self.parca = (self.on + [f])[-10:], None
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
                self.takipte = "" if bas >= self.takip_son else "takip" if bas < self.takip_son - TAKIP + YENI else "takip2"
            return
        self.parca.append(f)
        self.tepe = max(self.tepe, rms)
        self.sessiz = 0.0 if rms > esik * 0.7 else self.sessiz + sn
        uzun = sum(map(len, self.parca)) / SR
        if self.sessiz >= (0.35 if konusuyor else BITIS) or uzun > (2.8 if konusuyor else 15):
            p, self.parca, self.sesli = self.parca, None, 0.0
            if uzun > 0.5 and self.tepe >= max(MIN_RMS * 2, self.taban * 4):
                self._gonder(p, "kes" if konusuyor else self.takipte or "ad", ses.metin)

    def _gonder(self, parca, tur: str, okunan: str = "") -> None:
        import numpy as np

        try:
            self.is_.put_nowait((np.concatenate(parca), tur, okunan))
        except queue.Full:
            return
        if self.isci is None or not self.isci.is_alive():
            self.isci = threading.Thread(target=self._isle_hep, daemon=True, name="kulak-is")
            self.isci.start()

    def _isle_hep(self) -> None:
        while True:
            try:
                p = self.is_.get(timeout=30)
            except queue.Empty:
                return
            try:
                self.isle(*p)
            except Exception:  # noqa: BLE001
                log.exception("Kulak")
            finally:
                self.is_.task_done()

    def isle(self, pcm, tur: str, okunan: str = "") -> str | None:
        """Parçayı yazıya çevirir, Jarvis'e söylendiyse yapar. Dönen: çalıştırılan komut (test için)."""
        from jarvis.modules import kure
        from jarvis.voice import uydurma, wake

        metin, emin = self.yaz(_wav(pcm))
        if tur == "tab":
            w = uydurma.temizle(self.wispr.al() or "")[0]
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
            if not tamam:
                return None
            ses.kes()
            if not komut:
                from jarvis.agent import core

                if not core.running():
                    return "dur"
                komut = "dur"
            else:
                komut = _hitapli(metin, komut)
        else:
            if not metin:
                return None
            tamam, komut = wake.takip(metin, tur == "takip") if emin and tur in ("takip", "takip2") else wake.addressed(metin)
            if not tamam or self.hud_dinliyor():
                return None
            komut = _hitapli(metin, komut)
        self.mesgul = True
        kure.durum("thinking")
        kure.kart(sen=metin, ben="", sure=90)
        try:
            soyle, goster = self.cevapla(komut)
        except Exception:  # noqa: BLE001
            log.exception("Kulak komutu")
            soyle = goster = "Bir şey ters gitti, yapamadım."
        finally:
            self.mesgul = False
        if not soyle and not goster:  # Claude: "bu bana söylenmedi"
            kure.durum("idle")
            kure.kart(sen="", ben="", sure=1)
            return None
        kure.kart(sen=metin, ben=_kisa(goster, soyle), sure=max(6, len(soyle) / 12))
        ses.soyle(soyle)
        self.takip_son = time.monotonic() + TAKIP
        return komut

    # Sürekli çalışan döngü
    def calis(self) -> None:
        mik = None
        sec = Secici(lambda: ctypes.WinDLL("winmm").waveInGetNumDevs())
        while True:
            try:
                istenen = self.tab is not None or (acik() and not self.hud_dinliyor())
                if not istenen:
                    if mik:
                        mik.kapat()
                        mik = None
                    time.sleep(0.1)
                    continue
                if mik is None:
                    mik = Mikrofon().ac(sec.no)
                    sec.acildi(time.monotonic())
                    self.gecmis = []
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

    ad = {True: "Ultron", False: "Jarvis"}.get(ultron.hitap(duyulan))
    if not ad or ultron.komut(komut) is not None:
        return komut or "jarvis"
    return f"{ad}, {komut}" if komut else ad


def _yaz(wav: bytes) -> tuple[str, bool]:
    from jarvis.voice import stt

    t = stt.transcribe(wav, False)
    return t.text, not t.unsure


_dongu: asyncio.AbstractEventLoop | None = None


def _cevapla(komut: str) -> tuple[str, str]:
    from jarvis.api.app import _answer
    from jarvis.storage.db import Device

    r = asyncio.run_coroutine_threadsafe(_answer(komut[:4000], Device(id=None, name="PC", token_hash="")), _dongu).result(300)
    return r.speak, r.display


def acik(ac: bool | None = None) -> bool:
    global _acik, _acik_t
    from jarvis.storage.db import kv_get, kv_set

    if ac is not None:
        kv_set(AYAR, None if ac else "0")
        _acik_t = -1e9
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
