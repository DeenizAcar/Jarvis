"""Ekran küresi (24 Ara): hep görünen küçük, saydam küre ya da insansı yüz; yanında konuşma kartı. Dinlerken, düşünürken,
konuşurken biçim değiştirir. Tıkla: HUD. Sürükle: taşı. Sağ tık: menü. Tab basılı: dinler (`modules/tus.py`).

AYRI SÜREÇ (`python -m jarvis.modules.kure`), ajan şeridi gibi: stdin'den {"durum"|"gorunum"|...}, stdout'a {"olay": ...}.
Çizim numpy ile, piksel piksel saydam pencereye (UpdateLayeredWindow). Odak çalmaz, ekran görüntüsüne girmez, önde tam ekran
bir program (oyun, video) varken gizlenir. Ayar KV `kure`: {"acik", "gorunum": "kure"|"insansi", "yer": "alt"|"ust", "x", "y"}.
"""

from __future__ import annotations

import json
import logging
import subprocess
import sys
import threading
import time

from jarvis.testguard import real_effect

log = logging.getLogger("jarvis.kure")
KV = "kure"
DURUMLAR = ("idle", "listening", "thinking", "speaking", "working", "error")
_proc: subprocess.Popen | None = None
_kilit = threading.RLock()


# ── Servis tarafı ──
def ayar() -> dict:
    from jarvis.storage.db import kv_get

    try:
        d = json.loads(kv_get(KV) or "{}")
    except ValueError:
        d = {}
    d = d if isinstance(d, dict) else {}
    if d.get("surum") != 2:  # 24 Ara, Deniz: küre hep görünsün → eski "gizli" ayarı bir kez sıfırlanır
        d.pop("acik", None)
    return {"acik": True, "gorunum": "kure", "yer": "alt", "x": None, "y": None, **d, "surum": 2}


def _kaydet(**k) -> dict:
    from jarvis.storage.db import kv_set

    with _kilit:
        d = {**ayar(), **k}
        kv_set(KV, json.dumps(d))
        return d


son: dict = {"durum": "idle", "sen": "", "ben": "", "seviye": [], "t": 0.0, "yazi": "", "okunan": None, "gorev": None, "sahne": None}  # HUD da aynı durumu gösterir (GET /api/kulak)


def anlik() -> dict:
    """HUD için: durum, son cümleler, o anki ses yüksekliği."""
    v = son["seviye"]
    i = int((time.monotonic() - son["t"]) * 30)
    o = son["okunan"]
    return {"yazi": son["yazi"], "gorev": son["gorev"], "sahne": son["sahne"], "okunan": o and {**{k: o[k] for k in ("a", "b", "sure")}, "gecen": round(time.monotonic() - o["t"], 3)},
            "durum": son["durum"], "sen": son["sen"], "ben": son["ben"], "seviye": v[i] if len(v) > 1 and i < len(v) else v[0] if len(v) == 1 else 0}


def canli(metin: str) -> None:
    """Deniz konuşurken duyduğum kaba metin (yalnız bana söylendiği belli olunca gelir)."""
    son["yazi"] = metin[:300]
    if metin:
        _yolla(kart={"sen": "", "ben": metin[-220:], "baslik": "Dinliyorum", "sure": 6})


def okunan(metin: str, bas: int, uzun: int, sure: float) -> None:
    """Şu an okunan cümlenin yeri, HUD'daki yazının harfleriyle: sözcükler sesle birlikte parlar. uzun=0: okuma bitti."""
    if not uzun:
        son["okunan"] = None
        return
    ben = son["ben"]
    # Ekrandaki yazı okunanla aynı değilse (kısaltılmış, simgeli) yer oranla bulunur
    k = 1.0 if metin.startswith(ben[:60].rstrip()) and ben else len(ben) / max(1, len(metin))
    son["okunan"] = {"a": round(bas * k), "b": round((bas + uzun) * k), "sure": round(sure, 2), "t": time.monotonic()}


def gorev(ad: str, adimlar: list[str] | None = None, simdi: str = "", ornek: bool = False) -> None:
    """Bilgisayar görevinin adımları kürenin yanında ve HUD'da. ad boşsa kapanır."""
    g = {"ad": ad[:120], "adimlar": [a[:70] for a in (adimlar or [])[-3:]], "simdi": simdi[:120], "sayi": len(adimlar or []), "ornek": ornek} if ad else None
    if g != son["gorev"]:
        son["gorev"] = g
        _yolla(gorev=g)


def sahne(mod: str | None, renkler: tuple | None = None) -> None:
    """Gösteri: renk ve kılık GEÇİCİ değişir, ayar ve gerçek mod değişmez. mod=None: eskisine dön."""
    son["sahne"] = {"mod": mod, "renkler": list(renkler or ()), "renk": "", "gorunum": "parcacik", "is": False} if mod else None
    if mod and renkler:
        _yolla(renk=[[int(v) for v in x.split(",")] for x in (renkler[0], renkler[2])], mod=mod)
    elif not mod:
        renk_yolla()


_gizli = True


def gorunur() -> bool:
    """Küre açık ve tam ekran bir program yüzünden gizlenmemiş."""
    return bool(_proc and _proc.poll() is None) and not _gizli


def _yolla(**k) -> None:
    p = _proc
    if p and p.poll() is None:
        try:
            p.stdin.write(json.dumps(k) + "\n")  # type: ignore[union-attr]
            p.stdin.flush()  # type: ignore[union-attr]
        except (OSError, ValueError):
            pass


def _oku(p: subprocess.Popen) -> None:
    global _gizli
    _gizli = True
    for line in p.stdout:  # type: ignore[union-attr]
        try:
            d = json.loads(line)
        except ValueError:
            continue
        olay = d.get("olay")
        if olay == "konum":
            _kaydet(x=int(d["x"]), y=int(d["y"]))
        elif olay == "gorunum" and d.get("ad") in ("kure", "insansi"):
            _kaydet(gorunum=d["ad"])
        elif olay == "gizli":
            _gizli = bool(d["d"])
        elif olay == "gizle":
            _kaydet(acik=False)
        elif olay == "yer" and d.get("ad") in ("alt", "ust"):
            _kaydet(yer=d["ad"], x=None, y=None)
        elif olay == "tab":
            from jarvis.voice.kulak import kulak

            kulak.tab_bas() if d["d"] == 1 else kulak.tab_birak(d["d"] < 0)
        elif olay == "dinleme":
            from jarvis.voice import kulak

            kulak.acik(bool(d["ac"]))
        elif olay == "hud":
            from jarvis.modules import kisayol

            threading.Thread(target=kisayol.pano, daemon=True).start()


@real_effect(True)
def baslat() -> bool:
    global _proc
    with _kilit:
        if _proc and _proc.poll() is None:
            return True
        from jarvis.config import SERVER_DIR

        exe = sys.executable.replace("python.exe", "pythonw.exe") if sys.executable.endswith("python.exe") else sys.executable
        from jarvis.modules import ultron
        from jarvis.voice import kulak

        a = {**ayar(), "renk": _renk(), "mod": ultron.durum()["mod"], "dinleme": kulak.acik()}
        try:
            _proc = subprocess.Popen([exe, "-m", "jarvis.modules.kure", json.dumps(a)], cwd=str(SERVER_DIR), stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8",
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError as e:
            log.warning("Küre açılamadı: %s", e)
            return False
        threading.Thread(target=_oku, args=(_proc,), daemon=True, name="kure").start()
        return True


def _renk() -> list:
    """[ana, vurgu] (r, g, b): Ultron modunda kırmızı, yoksa Deniz'in seçtiği."""
    from jarvis.modules import ultron

    r = ultron.RENKLER[ultron.renk()]
    if ultron.renk() == "mavi":
        return [[70, 160, 255], [255, 200, 70]]
    return [[int(v) for v in x.split(",")] for x in (r[0], r[2])]


def renk_yolla() -> None:
    from jarvis.modules import ultron

    _yolla(renk=_renk(), mod="ultron" if ultron.aktif() else "jarvis")


def kart(sen: str | None = None, ben: str | None = None, baslik: str = "", sure: float = 8) -> None:
    """Kürenin yanındaki kart. sure=0 kapatır; None olan satır boş kalır."""
    if sure:
        son.update(sen=(sen or "")[:300], ben=(ben or "")[:900], yazi="")
    _yolla(kart={"sen": (sen or "")[:220], "ben": (ben or "")[:600], "baslik": baslik, "sure": sure})


def seviye(v: list[float]) -> None:
    """Ses yüksekliği: tek değer = mikrofon (anlık), uzun liste = okunan sesin 30 fps zarfı, boş = bitti."""
    v = [round(float(x), 2) for x in v[:9000]]
    son.update(seviye=v, t=time.monotonic())
    _yolla(seviye=v)


def yer(ad: str) -> bool:
    _kaydet(acik=True, yer=ad, x=None, y=None)
    ok = baslat()
    _yolla(yer=ad)
    return ok


def kapat() -> None:
    _yolla(kapat=True)


def goster(acik: bool, gorunum: str | None = None) -> bool:
    a = _kaydet(acik=acik, **({"gorunum": gorunum} if gorunum else {}))
    if not acik:
        kapat()
        return True
    ok = baslat()
    _yolla(gorunum=a["gorunum"])
    return ok


def acilis() -> None:
    if ayar()["acik"]:
        baslat()


def durum(d: str) -> None:
    from jarvis.agent import core

    if d == "idle" and core.running():
        d = "working"  # HUD sustu ama bilgisayar ajanı iş başında
    if d in DURUMLAR:
        son["durum"] = d
        _yolla(durum=d)


# ── Çizim (saf numpy, test edilebilir) ──
class Cizer:
    TANE = 2600

    @staticmethod
    def renkler(ana=(70, 160, 255), vurgu=(255, 200, 70)) -> dict:
        def ak(c, k):
            return tuple(int(v + (255 - v) * k) for v in c)

        return {"idle": tuple(ana), "listening": ak(ana, 0.35), "thinking": tuple(vurgu), "speaking": ak(ana, 0.2),
                "working": ak(vurgu, 0.1), "error": (255, 90, 60)}

    def __init__(self, boy: int = 180, gorunum: str = "kure", renk: list | None = None):
        import numpy as np

        self.np, self.n = np, boy
        self.RENK = self.renkler(*(renk or ()))
        rg = np.random.default_rng(7)
        N = self.TANE
        i = np.arange(N) + 0.5
        fi, th = np.arccos(1 - 2 * i / N), np.pi * (1 + 5**0.5) * i
        kab = 1 - 0.55 * rg.random(N) ** 3  # çoğu kabukta, bir kısmı içeride
        self.kure = np.stack([np.cos(th) * np.sin(fi), np.cos(fi), np.sin(th) * np.sin(fi)], 1) * kab[:, None]
        self.faz = rg.random(N) * 2 * np.pi
        self.gec = rg.random(N) * 0.45  # tane tane biçim değiştirsin, hepsi bir anda değil
        a = rg.random(N) * 2 * np.pi
        self.aci, self.kalin = a, rg.normal(0, 1, (N, 3))
        q = np.stack([np.sin(a) + 2 * np.sin(2 * a), np.cos(a) - 2 * np.cos(2 * a), -np.sin(3 * a)], 1) / 3  # yonca düğümü
        self.dugum = q + self.kalin * 0.055
        self.kol = np.arange(N) % 2  # iş yaparken iki halka
        self.yuz, self.yuz_g = self._yuz(rg)
        # Işıma: geniş + dar bulanıklık, FFT ile tek çarpma
        fx = np.fft.rfftfreq(boy)[None, :]
        fy = np.fft.fftfreq(boy)[:, None]
        f2 = fx * fx + fy * fy
        self.G = sum(k * np.exp(-2 * np.pi**2 * (s * boy / 225) ** 2 * f2) for s, k in ((0.8, 3.2), (3.0, 11.0), (9.0, 22.0)))
        y, x = np.mgrid[0:boy, 0:boy] - (boy - 1) / 2
        self.kenar = np.clip((boy / 2 - np.hypot(x, y)) / (boy * 0.10), 0, 1)
        self.gorunum = gorunum
        self.karisim = {k: float(k == "idle") for k in DURUMLAR}
        self.t = self.don = self.sev = 0.0
        self.gercek: float | None = None  # gerçek ses yüksekliği (varsa salınım yerine bu)

    def _yuz(self, rg):
        """Baş, boyun, omuz nokta bulutu: x sağ, y aşağı, z öne. (noktalar, parlaklık)"""
        np = self.np
        p, g = [], []

        def ekle(q, b):
            p.append(np.asarray(q, float))
            g.append(np.full(len(q), b))

        for y in np.linspace(-0.78, 0.42, 21):  # başın yatay kesitleri
            u = (y + 0.18) / 0.62
            r = 0.47 * np.sqrt(max(0.0, 1 - min(1, abs(u)) ** 2.3)) * (1 - 0.20 * max(0, u))
            a = np.linspace(0, 2 * np.pi, 34, endpoint=False) + rg.random() * 0.2
            x, z = r * np.cos(a), 1.12 * r * np.sin(a)
            z = z + np.where(z > 0, 0.16 * np.exp(-(x / 0.055) ** 2) * np.exp(-((y + 0.04) / 0.11) ** 2), 0)  # burun
            ekle(np.stack([x, np.full_like(x, y), z], 1), 0.33)
        for s in (-1, 1):  # gözler, kaşlar
            a = np.linspace(0, 2 * np.pi, 22, endpoint=False)
            ekle(np.stack([s * 0.175 + 0.075 * np.cos(a), -0.20 + 0.028 * np.sin(a), np.full_like(a, 0.44)], 1), 1.5)
            x = np.linspace(0.08, 0.28, 12)
            ekle(np.stack([s * x, -0.30 - 0.03 * np.sin((x - 0.08) / 0.2 * np.pi), np.full_like(x, 0.43)], 1), 0.6)
        self.agiz = sum(len(q) for q in p), 28
        a = np.linspace(0, 2 * np.pi, 28, endpoint=False)
        ekle(np.stack([0.13 * np.cos(a), 0.17 + 0.012 * np.sin(a), np.full_like(a, 0.44)], 1), 1.1)
        for y in np.linspace(0.40, 0.62, 5):
            a = np.linspace(0, 2 * np.pi, 20, endpoint=False)
            ekle(np.stack([0.17 * np.cos(a), np.full_like(a, y), 0.15 * np.sin(a)], 1), 0.25)
        for k in range(5):
            x = np.linspace(-1, 1, 44)
            ekle(np.stack([x * (0.55 + 0.05 * k), 0.62 + 0.055 * k + 0.16 * np.abs(x) ** 2.2, 0.16 * (1 - x * x)], 1), 0.28)
        return np.concatenate(p), np.concatenate(g)

    def _parcacik(self, R):
        """2600 tane: boşta yoğrulan küre, dinlerken nefes alan küre, düşünürken düğüm, iş yaparken ters dönen iki halka,
        konuşurken dalga, hatada dağılma. Biçimler arası geçiş tane tane."""
        np = self.np
        m, t, sev = self.karisim, self.t, self.sev
        k = self.kure
        yog = 0.13 * np.sin(2.1 * k[:, 0] + t * 0.9) * np.cos(1.9 * k[:, 1] - t * 0.7) + 0.08 * np.sin(3.3 * k[:, 2] + t * 1.1)
        dalga = sev * m["speaking"] * 0.34 * np.sin(7 * k[:, 1] - t * 9 + 0.6 * np.sin(self.faz))
        q = k * (1 + yog + dalga - 0.16 * m["listening"] * (1 - sev))[:, None]
        w = [np.clip((m[ad] * 1.45 - self.gec), 0, 1)[:, None] for ad in ("thinking", "working")]
        q = q * (1 - w[0]) + self.dugum * w[0]
        if m["working"] > 0.01:
            yon = np.where(self.kol, 1.0, -1.0)
            a = self.aci + yon * t * 1.7
            r = np.where(self.kol, 1.12, 0.80)
            h = np.stack([r * np.cos(a), 0 * a, r * np.sin(a)], 1) + self.kalin * 0.035
            e = yon * 0.62
            h = np.stack([h[:, 0], h[:, 1] * np.cos(e) - h[:, 2] * np.sin(e), h[:, 1] * np.sin(e) + h[:, 2] * np.cos(e)], 1)
            q = q * (1 - w[1]) + h * w[1]
        q = q * (1 + m["error"] * (0.5 + 0.8 * np.abs(np.sin(self.faz * 3))))[:, None]
        a = self.don * (1 - 0.75 * m["working"])
        x, z = q[:, 0] * np.cos(a) + q[:, 2] * np.sin(a), -q[:, 0] * np.sin(a) + q[:, 2] * np.cos(a)
        y, z = q[:, 1] * 0.94 - z * 0.34, q[:, 1] * 0.34 + z * 0.94
        d = 1 / (1 - 0.22 * z)  # perspektif
        B = 0.34 * np.clip(0.42 + 0.62 * z, 0.05, 1.2) * (1 + 0.7 * sev) * (0.8 + 0.4 * np.sin(self.faz + t * 2))
        return x * R * d, y * R * d, B

    def kare(self, durum: str, dt: float):
        """(n, n, 4) uint8 BGRA, önceden çarpılmış alfa."""
        np = self.np
        self.t += dt
        for k in self.karisim:
            self.karisim[k] += ((k == durum) - self.karisim[k]) * min(1, dt * 6)
        m, t = self.karisim, self.t
        hedef = (0.55 + 0.45 * np.sin(t * 9.0) * np.sin(t * 5.3 + 1)) * m["speaking"] + (0.35 + 0.3 * np.sin(t * 3)) * m["listening"]
        if self.gercek is not None:
            hedef = self.gercek
        self.sev += (max(0.0, float(hedef)) - self.sev) * min(1, dt * 14)
        self.don += dt * (0.35 + 1.3 * m["thinking"] + 0.4 * m["speaking"])
        nefes = 1 + 0.02 * np.sin(t * 1.3)
        n, R = self.n, self.n * 0.33 * nefes
        if self.gorunum == "insansi":
            q = self.yuz.copy()
            i, k = self.agiz
            q[i:i + k, 1] = 0.17 + (q[i:i + k, 1] - 0.17) * (1 + 6.5 * self.sev * m["speaking"])
            b = self.yuz_g.copy()
            if (t % 4.7) < 0.13:  # göz kırpma
                goz = np.abs(q[:, 1] + 0.20) < 0.03
                q[goz & (q[:, 2] > 0.43), 1] = -0.20
            a = 0.30 * np.sin(t * 0.7) + 0.5 * m["thinking"] * np.sin(t * 1.9)
            ca, sa = np.cos(a), np.sin(a)
            x, z = q[:, 0] * ca + q[:, 2] * sa, -q[:, 0] * sa + q[:, 2] * ca
            b = b * np.clip(0.30 + 1.1 * z / 0.5, 0.08, 1.2) * (1 + 0.5 * self.sev)
            tara = np.exp(-(((q[:, 1] - ((t * 0.5) % 2.2 - 1)) / 0.05) ** 2)) * (0.25 + m["thinking"])
            X, Y, B = x * R * 1.35, (q[:, 1] + 0.02) * R * 1.35, b * (1 + tara)
        else:
            X, Y, B = self._parcacik(R)
        u = np.clip(np.rint(X + n / 2).astype(int), 0, n - 1)
        v = np.clip(np.rint(Y + n / 2).astype(int), 0, n - 1)
        img = np.bincount(v * n + u, weights=B, minlength=n * n).reshape(n, n)
        L = np.fft.irfft2(np.fft.rfft2(img) * self.G, s=(n, n)) * self.kenar * (n / 225) ** 2 * 0.55
        L = np.clip(L, 0, None)
        A = 1 - np.exp(-L * 1.5)
        renk = sum(m[k] * np.array(self.RENK[k], float) for k in m) / max(1e-6, sum(m.values()))
        ak = np.clip(L - 0.55, 0, 1)[..., None] * 0.75  # parlak yer beyaza döner
        rgb = (renk * (1 - ak) + 255 * ak) * A[..., None]
        out = np.empty((n, n, 4), np.uint8)
        out[..., :3], out[..., 3] = rgb[..., ::-1], A * 255
        return out


# ── Pencere süreci ──
def _pencere(a: dict) -> None:
    import ctypes
    import queue
    import time
    from ctypes import wintypes as w

    u, g, k32 = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32"), ctypes.WinDLL("kernel32")
    try:
        u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except (AttributeError, OSError):
        pass
    LR, vp = ctypes.c_ssize_t, ctypes.c_void_p
    PROC = ctypes.WINFUNCTYPE(LR, w.HWND, w.UINT, w.WPARAM, w.LPARAM)

    class WNDCLASS(ctypes.Structure):
        _fields_ = [("style", w.UINT), ("proc", PROC), ("a", ctypes.c_int), ("b", ctypes.c_int), ("inst", w.HINSTANCE),
                    ("icon", w.HICON), ("cur", w.HANDLE), ("br", w.HBRUSH), ("menu", w.LPCWSTR), ("name", w.LPCWSTR)]

    class BIH(ctypes.Structure):
        _fields_ = [("s", w.DWORD), ("w", w.LONG), ("h", w.LONG), ("p", w.WORD), ("bit", w.WORD), ("c", w.DWORD),
                    ("z", w.DWORD * 5)]

    class BLEND(ctypes.Structure):
        _fields_ = [("op", ctypes.c_ubyte), ("fl", ctypes.c_ubyte), ("al", ctypes.c_ubyte), ("fmt", ctypes.c_ubyte)]

    class MONINFO(ctypes.Structure):
        _fields_ = [("s", w.DWORD), ("m", w.RECT), ("work", w.RECT), ("f", w.DWORD)]

    for fn, res, arg in ((u.DefWindowProcW, LR, [w.HWND, w.UINT, w.WPARAM, w.LPARAM]), (u.CreatePopupMenu, w.HMENU, []),
                         (u.CreateWindowExW, w.HWND, [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD] + [ctypes.c_int] * 4
                          + [w.HWND, w.HMENU, w.HINSTANCE, vp]),
                         (u.AppendMenuW, w.BOOL, [w.HMENU, w.UINT, ctypes.c_size_t, w.LPCWSTR]),
                         (u.TrackPopupMenu, ctypes.c_int, [w.HMENU, w.UINT] + [ctypes.c_int] * 3 + [w.HWND, vp]),
                         (u.DestroyMenu, w.BOOL, [w.HMENU]), (u.LoadCursorW, w.HANDLE, [w.HINSTANCE, vp]),
                         (u.GetDC, w.HDC, [w.HWND]), (u.ReleaseDC, ctypes.c_int, [w.HWND, w.HDC]),
                         (g.CreateCompatibleDC, w.HDC, [w.HDC]), (g.SelectObject, w.HGDIOBJ, [w.HDC, w.HGDIOBJ]),
                         (g.CreateDIBSection, w.HBITMAP, [w.HDC, vp, w.UINT, vp, w.HANDLE, w.DWORD]),
                         (u.UpdateLayeredWindow, w.BOOL, [w.HWND, w.HDC, vp, vp, w.HDC, vp, w.COLORREF, vp, w.DWORD]),
                         (u.GetForegroundWindow, w.HWND, []), (u.MonitorFromWindow, w.HANDLE, [w.HWND, w.DWORD]),
                         (u.MonitorFromPoint, w.HANDLE, [w.POINT, w.DWORD]), (u.GetMonitorInfoW, w.BOOL, [w.HANDLE, vp]),
                         (u.GetWindowRect, w.BOOL, [w.HWND, vp]), (u.SetWindowPos, w.BOOL, [w.HWND, w.HWND] + [ctypes.c_int] * 4 + [w.UINT]),
                         (u.ShowWindow, w.BOOL, [w.HWND, ctypes.c_int]), (u.SetCapture, w.HWND, [w.HWND]),
                         (u.SetForegroundWindow, w.BOOL, [w.HWND]), (u.GetClassNameW, ctypes.c_int, [w.HWND, w.LPWSTR, ctypes.c_int]),
                         (u.PeekMessageW, w.BOOL, [vp, w.HWND, w.UINT, w.UINT, w.UINT]), (u.DispatchMessageW, LR, [vp]),
                         (u.SetWindowDisplayAffinity, w.BOOL, [w.HWND, w.DWORD]), (k32.GetModuleHandleW, w.HMODULE, [w.LPCWSTR])):
        fn.restype, fn.argtypes = res, arg

    # ÖNCE çizici: başka bir iş parçacığı stdin borusunu beklerken numpy'nin DLL yüklemesi kilitleniyor (pencere hiç açılmıyordu)
    olcek = max(1.0, u.GetDpiForSystem() / 96)
    n = int(132 * olcek)
    c = Cizer(n, a.get("gorunum") or "kure", a.get("renk"))
    c.kare("idle", 0.01)
    gelen: queue.Queue = queue.Queue()

    def stdin_oku() -> None:
        for line in sys.stdin:
            try:
                gelen.put(json.loads(line))
            except ValueError:
                pass
        gelen.put({"kapat": True})  # servis gitti

    threading.Thread(target=stdin_oku, daemon=True).start()

    def soyle(**k) -> None:
        try:
            sys.stdout.write(json.dumps(k) + "\n")
            sys.stdout.flush()
        except (OSError, ValueError, AttributeError):
            pass

    def monitor(h) -> MONINFO:
        m = MONINFO(s=ctypes.sizeof(MONINFO))
        u.GetMonitorInfoW(h, ctypes.byref(m))
        return m

    def yerlestir(ad: str) -> tuple[int, int]:
        r = monitor(u.MonitorFromPoint(w.POINT(0, 0), 1)).work
        if ad == "ust":
            return (r.left + r.right - n) // 2, r.top + int(2 * olcek)
        return r.right - n - int(10 * olcek), r.bottom - n - int(8 * olcek)

    x, y = a.get("x"), a.get("y")
    # Kayıtlı yer artık bir monitörde değilse (yan ekran çıkarıldı) köşesine dön
    if x is None or y is None or not u.MonitorFromPoint(w.POINT(int(x) + n // 2, int(y) + n // 2), 0):
        x, y = yerlestir(a.get("yer") or "alt")
    st = {"x": int(x), "y": int(y), "sur": None, "oynadi": False, "bitti": False, "durum": "idle", "zaman": time.monotonic(),
          "mod": a.get("mod") or "jarvis", "dinleme": bool(a.get("dinleme", True)), "seviye": [], "sev0": 0.0, "gizli": True}
    kr = {"sen": "", "ben": "", "baslik": "", "bitis": 0.0, "alfa": 0.0, "h": 0, "ciz": False, "gorev": None}

    def fare() -> tuple[int, int]:
        p = w.POINT()
        u.GetCursorPos(ctypes.byref(p))
        return p.x, p.y

    def menu(h) -> None:
        m = u.CreatePopupMenu()
        u.AppendMenuW(m, 0, 1, "HUD'u aç")
        u.AppendMenuW(m, 0, 2, "Küre görünümü" if c.gorunum == "insansi" else "İnsansı görünüm")
        u.AppendMenuW(m, 0, 4, "Üst ortaya al")
        u.AppendMenuW(m, 0, 5, "Sağ alta al")
        u.AppendMenuW(m, 8 if st["dinleme"] else 0, 6, "Sürekli dinle (\"Jarvis, …\")")
        u.AppendMenuW(m, 0x800, 0, None)
        u.AppendMenuW(m, 0, 3, "Gizle (\"küreyi göster\" ile geri gelir)")
        u.SetForegroundWindow(h)  # yoksa dışarı tıklayınca menü kapanmaz
        s = u.TrackPopupMenu(m, 0x100 | 0x20, *fare(), 0, h, None)
        u.DestroyMenu(m)
        if s == 1:
            soyle(olay="hud")
        elif s == 2:
            c.gorunum = "kure" if c.gorunum == "insansi" else "insansi"
            soyle(olay="gorunum", ad=c.gorunum)
        elif s == 3:
            soyle(olay="gizle")
            st["bitti"] = True
        elif s in (4, 5):
            ad = "ust" if s == 4 else "alt"
            st["x"], st["y"] = yerlestir(ad)
            soyle(olay="yer", ad=ad)
        elif s == 6:
            st["dinleme"] = not st["dinleme"]
            soyle(olay="dinleme", ac=st["dinleme"])

    def olay(h, msg, wp, lp):
        if msg == 0x201:  # sol tuş
            fx, fy = fare()
            st["sur"], st["oynadi"] = (fx - st["x"], fy - st["y"], fx, fy), False
            u.SetCapture(h)
        elif msg == 0x200 and st["sur"]:
            fx, fy = fare()
            dx, dy, bx, by = st["sur"]
            if st["oynadi"] or abs(fx - bx) + abs(fy - by) > 6:
                st["oynadi"], st["x"], st["y"] = True, fx - dx, fy - dy
        elif msg == 0x202 and st["sur"]:
            st["sur"] = None
            u.ReleaseCapture()
            soyle(olay="konum", x=st["x"], y=st["y"]) if st["oynadi"] else soyle(olay="hud")
        elif msg == 0x215:
            st["sur"] = None
        elif msg == 0x205:
            menu(h)
        elif msg == 0x21:
            return 3  # MA_NOACTIVATE
        else:
            return u.DefWindowProcW(h, msg, wp, lp)
        return 0

    proc = PROC(olay)
    inst = k32.GetModuleHandleW(None)
    wc = WNDCLASS(proc=proc, inst=inst, cur=u.LoadCursorW(None, vp(32649)), name="JarvisKure")
    u.RegisterClassW(ctypes.byref(wc))
    # LAYERED | TOPMOST | TOOLWINDOW | NOACTIVATE
    h = u.CreateWindowExW(0x80000 | 0x8 | 0x80 | 0x08000000, "JarvisKure", "Jarvis küresi", 0x80000000, st["x"], st["y"], n, n,
                          None, None, inst, None)
    try:
        if not a.get("yakala"):  # yalnız deneme için: görüntüye girsin
            u.SetWindowDisplayAffinity(h, 0x11)  # ekran görüntüsüne girmesin (ajan kendi küresini görmesin)
    except (AttributeError, OSError):
        pass
    sdc = u.GetDC(None)
    mdc = g.CreateCompatibleDC(sdc)
    bits = vp()
    bih = BIH(s=40, w=n, h=-n, p=1, bit=32)
    g.SelectObject(mdc, g.CreateDIBSection(mdc, ctypes.byref(bih), 0, ctypes.byref(bits), None, 0))
    # Konuşma kartı: ikinci saydam pencere, tıklama geçirmez
    from jarvis.modules.kart import Kart

    kc = Kart(olcek)
    ken, kboy = kc.en, int(330 * olcek)
    hk = u.CreateWindowExW(0x80000 | 0x8 | 0x80 | 0x08000000 | 0x20, "JarvisKure", "Jarvis kartı", 0x80000000, 0, 0, ken, kboy,
                           None, None, inst, None)
    if not a.get("yakala"):
        u.SetWindowDisplayAffinity(hk, 0x11)
    kdc = g.CreateCompatibleDC(sdc)
    kbits = vp()
    kbih = BIH(s=40, w=ken, h=-kboy, p=1, bit=32)
    g.SelectObject(kdc, g.CreateDIBSection(kdc, ctypes.byref(kbih), 0, ctypes.byref(kbits), None, 0))

    def simdi_kart() -> bool:
        """Görev bitti ama konuşma satırı duruyor: kart adımsız yeniden çizilir (boş kart çizip soldurma)."""
        return bool(kr["sen"] or kr["ben"])

    def kart_bas(simdi: float, dt: float) -> None:
        if kr["gorev"] and simdi >= kr["bitis"] and (kr["sen"] or kr["ben"]):  # konuşma bitti, adımlar kalır
            kr.update(sen="", ben="", baslik="", ciz=True)
        hedef = 1.0 if simdi < kr["bitis"] or kr["gorev"] else 0.0
        if hedef == kr["alfa"] == 0:
            return
        kr["alfa"] += (hedef - kr["alfa"]) * min(1, dt * 12)
        if abs(hedef - kr["alfa"]) < 0.01:
            kr["alfa"] = hedef
        if kr["ciz"]:
            kr["ciz"] = False
            ad = "Ultron" if st["mod"] == "ultron" else "Jarvis"
            kr["h"] = kc.ciz(kbits, ken, kboy, kr["baslik"] or ad, kr["sen"], kr["ben"], c.RENK["idle"], st["mod"] == "ultron", kr["gorev"])
        al = monitor(u.MonitorFromWindow(h, 2)).work
        orta_x, orta_y = st["x"] + n // 2, st["y"] + n // 2
        bos = int(4 * olcek)
        if orta_x > (al.left + al.right) * 0.62 and orta_x + n // 2 + ken > al.right:
            kx, ky = st["x"] - ken - bos, orta_y - kr["h"] // 2  # küre sağda: kart solunda
        elif orta_x < al.left + n * 2:
            kx, ky = st["x"] + n + bos, orta_y - kr["h"] // 2
        else:
            kx = orta_x - ken // 2
            ky = st["y"] + n if orta_y < (al.top + al.bottom) // 2 else st["y"] - kr["h"]
        kx = max(al.left + bos, min(kx, al.right - ken - bos))
        ky = max(al.top + bos, min(ky, al.bottom - kr["h"] - 2 * bos)) + int((1 - kr["alfa"]) * 14 * olcek)
        u.UpdateLayeredWindow(hk, None, ctypes.byref(w.POINT(kx, ky)), ctypes.byref(w.SIZE(ken, max(1, kr["h"]))), kdc,
                              ctypes.byref(w.POINT(0, 0)), 0, ctypes.byref(BLEND(0, 0, int(255 * kr["alfa"]), 1)), 2)
        u.ShowWindow(hk, 4 if kr["alfa"] > 0 else 0)

    if a.get("tab", True):
        from jarvis.modules.tus import TabBas

        threading.Thread(target=TabBas(lambda d: soyle(olay="tab", d=d), lambda: st["gizli"]).calis, daemon=True, name="tab").start()
    u.ReleaseDC(None, sdc)
    blend = BLEND(0, 0, 255, 1)

    def tam_ekran() -> bool:
        """Kürenin durduğu monitörde öndeki pencere bütün ekranı kaplıyor mu (oyun, video, sunum)?"""
        f = u.GetForegroundWindow()
        if not f or f == h:
            return False
        ad = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(f, ad, 64)
        if ad.value in ("Progman", "WorkerW", "Shell_TrayWnd"):
            return False
        r = w.RECT()
        u.GetWindowRect(f, ctypes.byref(r))
        mh = u.MonitorFromWindow(f, 2)
        m = monitor(mh).m
        return mh == u.MonitorFromWindow(h, 2) and r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom

    msg = w.MSG()
    son, bak, gizli = time.monotonic(), 0.0, True
    while not st["bitti"]:
        while u.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
            u.DispatchMessageW(ctypes.byref(msg))
        try:
            while True:
                d = gelen.get_nowait()
                if d.get("kapat"):
                    st["bitti"] = True
                if d.get("durum") in DURUMLAR:
                    st["durum"], st["zaman"] = d["durum"], time.monotonic()
                if d.get("gorunum") in ("kure", "insansi"):
                    c.gorunum = d["gorunum"]
                if d.get("renk"):
                    c.RENK = c.renkler(*d["renk"])
                if d.get("mod"):
                    st["mod"], kr["ciz"] = d["mod"], True
                if d.get("yer") in ("alt", "ust"):
                    st["x"], st["y"] = yerlestir(d["yer"])
                if "seviye" in d:
                    st["seviye"], st["sev0"] = d["seviye"], time.monotonic()
                if "gorev" in d:
                    kr["gorev"], kr["ciz"] = d["gorev"], bool(d["gorev"]) or simdi_kart()
                if isinstance(d.get("kart"), dict):
                    k = d["kart"]
                    kr["bitis"] = time.monotonic() + float(k.get("sure") or 0)
                    if k.get("sure"):
                        kr.update(sen=k.get("sen") or "", ben=k.get("ben") or "", baslik=k.get("baslik") or "", ciz=True)
        except queue.Empty:
            pass
        simdi = time.monotonic()
        if st["durum"] == "error" and simdi - st["zaman"] > 2.5:
            st["durum"] = "idle"
        if st["durum"] not in ("idle", "working") and simdi - st["zaman"] > 200:
            st["durum"] = "idle"  # HUD kapandı, "bitti" haberi gelmedi
        if simdi - bak > 1:
            bak = simdi
            g2 = tam_ekran()
            if g2 != gizli:
                gizli = st["gizli"] = g2
                soyle(olay="gizli", d=gizli)
                u.ShowWindow(h, 0 if gizli else 4)
                if gizli:
                    u.ShowWindow(hk, 0)
            if not gizli:
                u.SetWindowPos(h, w.HWND(-1), 0, 0, 0, 0, 0x1 | 0x2 | 0x10)  # üstte kal; taşıma, boyutlama, etkinleştirme yok
        if not gizli:
            sv = st["seviye"]
            i = int((simdi - st["sev0"]) * 30)
            c.gercek = None if not sv else sv[0] if len(sv) == 1 else sv[i] if i < len(sv) else 0.0
            kart_bas(simdi, min(0.1, simdi - son))
            img = c.kare(st["durum"], min(0.1, simdi - son))
            ctypes.memmove(bits, img.ctypes.data, n * n * 4)
            u.UpdateLayeredWindow(h, None, ctypes.byref(w.POINT(st["x"], st["y"])), ctypes.byref(w.SIZE(n, n)), mdc,
                                  ctypes.byref(w.POINT(0, 0)), 0, ctypes.byref(blend), 2)
        son = simdi
        hizli = st["durum"] != "idle" or st["sur"] or (0 < kr["alfa"] < 1) or (simdi < kr["bitis"] or kr["gorev"]) and kr["alfa"] < 1
        time.sleep(max(0.004, (0.3 if gizli else 1 / 40 if hizli else 1 / 20) - (time.monotonic() - simdi)))


if __name__ == "__main__":
    for s in (sys.stdin, sys.stdout):
        if s is not None:
            s.reconfigure(encoding="utf-8")
    sys.setswitchinterval(0.001)  # klavye kancası çizimi beklemesin
    _pencere(json.loads(sys.argv[1]) if len(sys.argv) > 1 else {})
