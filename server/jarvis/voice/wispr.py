"""Wispr Flow köprüsü (24 Ara, Deniz: "bağla whisprı"). Yalnız Tab basılıyken çalışır; adla seslenme yerel Whisper'da kalır.

Wispr'ın geliştirici API'si onaylı kuruluşlara açık, ücretsiz planda yok. Uygulamanın kendi dış bağlantısı kullanılır:
`wispr-flow://start-hands-free` / `stop-hands-free`. Wispr yazıyı öndeki pencereye yapıştırır → Jarvis o sırada küçük bir yazı
kutusunu öne alır, yazıyı oradan okur, önceki pencereye geri döner. Wispr ilk seferde "başka programlar dikteyi başlatabilsin mi"
diye sorabilir: ona Deniz cevap verir, ayarına dokunulmaz. (Enjekte edilen Caps Lock'u Wispr görmüyor, 24 Ara denendi.)

Whisper her zaman paralel dinler: Wispr'dan yazı gelmezse beklenmeden o kullanılır.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import threading
import time

from jarvis.testguard import real_effect

log = logging.getLogger("jarvis.wispr")
AYAR = "wispr"                      # KV: "0" = kapalı
EN_AZ, BEKLE, KUTU_KAL = 1.2, 3.5, 6.0  # sn: başlat-durdur arası en az; yazıyı bekleme; geç gelen yazı başka yere düşmesin
HATA_SINIR, ARA = 3, 900


def acik(ac: bool | None = None) -> bool:
    from jarvis.storage.db import kv_get, kv_set

    if ac is not None:
        kv_set(AYAR, None if ac else "0")
        wispr.hata = 0
    return kv_get(AYAR) != "0"


def calisiyor() -> bool:
    """Wispr açık mı? Kapalıyken bağlantı göndermek uygulamayı başlatırdı."""
    try:
        c = subprocess.run(["tasklist", "/fi", "imagename eq Wispr Flow.exe", "/fo", "csv", "/nh"], capture_output=True, timeout=5,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        return b"Wispr Flow.exe" in c
    except (OSError, subprocess.SubprocessError):
        return False


@real_effect(None)
def _baglanti(ad: str) -> None:
    os.startfile(f"wispr-flow://{ad}")


class Kutu:
    """Yazı kutusu ayrı süreçte (tkinter servis içinde kapanışta çöküyor). Satır satır JSON konuşur."""

    def __init__(self):
        self.p: subprocess.Popen | None = None
        self.metin, self.t = "", 0.0
        self.kilit = threading.Lock()

    @real_effect(None)
    def soyle(self, ne: str) -> None:
        with self.kilit:
            if self.p is None or self.p.poll() is not None:
                exe = sys.executable.replace("python.exe", "pythonw.exe")
                self.p = subprocess.Popen([exe, "-m", "jarvis.voice.wispr"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                          stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                threading.Thread(target=self._oku, args=(self.p,), daemon=True, name="wispr-kutu").start()
            try:
                self.p.stdin.write((ne + "\n").encode())  # type: ignore[union-attr]
                self.p.stdin.flush()  # type: ignore[union-attr]
            except OSError:
                self.p = None

    def _oku(self, p) -> None:
        for s in p.stdout:
            try:
                self.metin, self.t = json.loads(s)["m"], time.monotonic()
            except (ValueError, KeyError):
                pass


class Wispr:
    def __init__(self, kutu=None, baglanti=None, var=None, saat=time.monotonic, uyu=time.sleep):
        self.kutu, self.baglanti, self.var = kutu or Kutu(), baglanti or _baglanti, var or calisiyor
        self.saat, self.uyu = saat, uyu
        self.tur = 0            # her Tab basışı yeni tur: eski iş parçacıkları yenisine karışmasın
        self.t0 = 0.0
        self.hata, self.ara_son = 0, 0.0
        self.acildi = threading.Event()

    def bas(self) -> None:
        self.tur += 1
        self.t0 = 0.0
        self.acildi.clear()
        if self.saat() < self.ara_son or not acik():
            return
        threading.Thread(target=self._ac, args=(self.tur,), daemon=True, name="wispr").start()

    def _ac(self, tur: int) -> None:
        try:
            if not self.var() or tur != self.tur:
                return
            self.kutu.metin = ""
            self.kutu.soyle("ac")
            self.baglanti("start-hands-free")
            self.t0 = self.saat()
        except Exception:  # noqa: BLE001 - Whisper zaten dinliyor
            log.exception("Wispr başlatılamadı")
        finally:
            self.acildi.set()

    def birak(self) -> None:
        """Dikteyi bitirir. Durdurma iki kez gider: başlatma geç işlendiyse ilki boşa düşer, mikrofon Wispr'da açık kalmasın."""
        if acik():
            threading.Thread(target=self._kapat, args=(self.tur,), daemon=True, name="wispr-dur").start()

    def _kapat(self, tur: int) -> None:
        self.acildi.wait(6)
        if not self.t0 or tur != self.tur:
            return
        self.uyu(max(0.0, EN_AZ - (self.saat() - self.t0)))
        self.baglanti("stop-hands-free")
        b = self.saat()
        while self.saat() - b < KUTU_KAL and tur == self.tur and not self._hazir():
            self.uyu(0.05)
        if tur != self.tur:
            return
        if not self.kutu.metin:
            self.baglanti("stop-hands-free")
        self.kutu.soyle("kapat")

    def _hazir(self) -> bool:
        return bool(self.kutu.metin.strip()) and time.monotonic() - self.kutu.t > 0.15

    def al(self, sure: float = BEKLE) -> str:
        """Tab bırakıldıktan sonra Wispr'ın yazdığı; gelmediyse boş."""
        self.acildi.wait(1)
        if not self.t0:
            return ""
        b = self.saat()
        while self.saat() - b < sure:
            if self._hazir():
                self.hata = 0
                return self.kutu.metin.strip()
            self.uyu(0.05)
        self.hata += 1
        log.info("Wispr'dan yazı gelmedi (%d)", self.hata)
        if self.hata >= HATA_SINIR:  # her komutta boşuna bekletmesin
            self.hata, self.ara_son = 0, self.saat() + ARA
        return ""


wispr = Wispr()


# ── Kutu süreci ──
def _kutu() -> None:
    import ctypes
    import tkinter as tk

    u = ctypes.windll.user32
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except OSError:
        pass
    r = tk.Tk()
    r.withdraw()
    r.overrideredirect(True)
    r.attributes("-topmost", True)
    r.attributes("-alpha", 0.94)
    r.configure(bg="#5cc8ff")
    ic = tk.Frame(r, bg="#0b1420")
    ic.pack(fill="both", expand=True, padx=1, pady=1)
    tk.Label(ic, text="Wispr dinliyor", bg="#0b1420", fg="#5cc8ff", font=("Segoe UI", 9)).pack(anchor="w", padx=14, pady=(8, 0))
    e = tk.Text(ic, height=2, bg="#0b1420", fg="#eaf4ff", insertbackground="#5cc8ff", relief="flat", font=("Segoe UI", 13), wrap="word")
    e.pack(fill="both", expand=True, padx=12, pady=(2, 8))
    d = {"once": 0, "son": "", "acik": False}

    def one(h: int) -> None:
        ben, o = ctypes.windll.kernel32.GetCurrentThreadId(), u.GetWindowThreadProcessId(u.GetForegroundWindow(), None)
        u.AttachThreadInput(ben, o, True)
        u.SetForegroundWindow(h)
        u.AttachThreadInput(ben, o, False)

    def ac() -> None:
        if not d["acik"]:
            d["once"] = u.GetForegroundWindow()
        d["acik"], d["son"] = True, ""
        e.delete("1.0", "end")
        g, y = r.winfo_screenwidth(), r.winfo_screenheight()
        r.geometry(f"560x96+{(g - 560) // 2}+{y - 240}")
        r.deiconify()
        r.update()
        one(u.GetParent(r.winfo_id()) or r.winfo_id())
        e.focus_force()

    def kapat() -> None:
        ben_onde = u.GetForegroundWindow() in (r.winfo_id(), u.GetParent(r.winfo_id()))
        if d["acik"] and ben_onde and d["once"] and u.IsWindow(d["once"]):
            one(d["once"])
        d["acik"] = False
        e.delete("1.0", "end")
        r.withdraw()

    def bak() -> None:
        s = e.get("1.0", "end").strip()
        if d["acik"] and s != d["son"]:
            d["son"] = s
            sys.stdout.write(json.dumps({"m": s}) + "\n")
            sys.stdout.flush()
        r.after(40, bak)

    def oku() -> None:
        for s in sys.stdin:
            r.after(0, {"ac": ac, "kapat": kapat}.get(s.strip(), lambda: None))
        r.after(0, r.destroy)

    threading.Thread(target=oku, daemon=True).start()
    bak()
    r.mainloop()


if __name__ == "__main__":
    _kutu()
