"""Durum penceresi: ekibin ortak durum dosyasını ekranın sağ altında gösterir (docs/durum.md).
Dosyayı ekip/durum.py yazar (telefondaki de aynı veri); pencere yalnız okur.

    pythonw scripts/durum/pencere.pyw [--dosya durum.json] [--dil tr|en] [--ayar yer.json]

Tık: tek satıra küçült / aç. Sürükle: taşı (yeri hatırlanır). Sağ tık: menü. Yalnız standart kütüphane.
Üstte durur ama odağı hiç almaz; tam ekran uygulama varken gizlenir.
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import math
import os
import tkinter as tk
from ctypes import wintypes
from datetime import datetime, timedelta
from pathlib import Path
from tkinter import font as tkfont
from tkinter import messagebox

# Depoların durduğu klasörde, bu deponun yanında
DOSYA = Path(__file__).resolve().parents[3] / "ekip-durum" / "durum.json"
ZEMIN, CIZGI, YAZI, SOLUK = "#0a1220", "#1b2a3d", "#e8f1fa", "#8fa3b8"
ANA, VURGU, TURUNCU, KOYU = "#6fd0ff", "#ffd64a", "#ff9b54", "#060b14"
GENISLIK, KENAR, DIS = 320, 16, 12              # piksel, %100 ölçekte
ESKI = timedelta(minutes=25)                    # veri 10 dakikada bir yenilenir
AZ_LIMIT = 15
SAGLAYICI = ("claude", "codex", "gemini")
PENCERELER = ("bes", "hafta")

METIN = {
    "en": {
        "baslik": "Waiting on me", "yok": "Nothing is expected from you", "liste_yok": "The list could not be read",
        "calisan": "Working now", "calisan_yok": "Nobody is working right now",
        "limit": "Limits · resets", "limitte": "at limit", "bellek": "low memory", "bilinmiyor": "unknown",
        "bes": "5 h", "hafta": "week", "yakan": "Top burners this week · Claude",
        "son": "Last update {}", "eski": "old", "dosya_yok": "No status file yet", "dosya_bozuk": "Status file is unreadable",
        "dk": "{} min", "sa": "{} h {} min", "gun": "{} d {} h", "daha": "+{} more", "yuzde": "{}%",
        "kucuk": "{} on me", "kucuk_yok": "Nothing on me", "kucuk_is": "{} working",
        "kucult": "Collapse", "ac": "Expand", "kapat": "Close", "ad": "Status", "sor": "Do you want to exit the program?",
    },
    "tr": {
        "baslik": "Benden beklenen", "yok": "Senden bir şey beklenmiyor", "liste_yok": "Liste okunamadı",
        "calisan": "Çalışanlar", "calisan_yok": "Şu an çalışan yok",
        "limit": "Limitler · yenilenme", "limitte": "limitte", "bellek": "bellek az", "bilinmiyor": "bilinmiyor",
        "bes": "5 sa", "hafta": "hafta", "yakan": "Bu hafta en çok yakan · Claude",
        "son": "Son güncelleme {}", "eski": "eski", "dosya_yok": "Durum dosyası henüz yok", "dosya_bozuk": "Durum dosyası okunamıyor",
        "dk": "{} dk", "sa": "{} sa {} dk", "gun": "{} gün {} sa", "daha": "+{} tane daha", "yuzde": "%{}",
        "kucuk": "{} iş benden", "kucuk_yok": "Benden beklenen yok", "kucuk_is": "{} çalışıyor",
        "kucult": "Küçült", "ac": "Genişlet", "kapat": "Kapat", "ad": "Durum", "sor": "Programdan çıkmak istiyor musunuz?",
    },
}


# --- hesap (pencere açmadan denenir) ----------------------------------------------------------------------

def dil_sec(istek: str | None = None) -> str:
    if istek in METIN:
        return istek
    return "tr" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x1F else "en"


def _sayi(x) -> float | None:
    return x if type(x) in (int, float) and math.isfinite(x) else None


def zaman(ms) -> datetime | None:
    """Dosyadaki zamanlar milisaniye."""
    if _sayi(ms) is None:
        return None
    try:
        return datetime.fromtimestamp(ms / 1000).astimezone()
    except (OverflowError, OSError, ValueError):
        return None


def _liste(x) -> list[dict]:
    return [e for e in x if isinstance(e, dict)] if isinstance(x, list) else []


def _sozluk(x) -> dict:
    return x if isinstance(x, dict) else {}


def _yazi(x) -> str:
    return " ".join(x.split()) if isinstance(x, str) else ""


def sadelestir(ham: dict) -> dict:
    """Dosyayı çizimin beklediği biçime sokar: eksik ya da bozuk alan pencereyi bozmaz, o parça boş kalır."""
    bekleyen = ham.get("bekleyen")
    calisan = [{"ad": _yazi(c.get("ad")), "kim": _yazi(c.get("kim")), "is": _yazi(c.get("is")),
                "bas": zaman(c.get("bas")), "neden": ""} for c in _liste(ham.get("calisan"))]
    calisan += [{"ad": _yazi(c.get("ad")), "kim": "", "is": "", "bas": None,
                 "neden": "bellek" if c.get("neden") == "memory" else "limitte"} for c in _liste(ham.get("duran"))]
    limit = []
    for ad in SAGLAYICI:
        l = _sozluk(_sozluk(ham.get("limit")).get(ad))
        if l.get("bitti") is True:
            limit.append({"ad": ad, "pencere": "", "kalan": None, "yeni": None, "bitti": True})
            continue
        for pencere in PENCERELER:
            o = _sozluk(l.get(pencere))
            kalan = _sayi(o.get("kalan"))
            if kalan is not None:
                limit.append({"ad": ad, "pencere": pencere, "kalan": max(0, min(100, round(kalan))),
                              "yeni": zaman(o.get("yeni")), "bitti": False})
    token = [(_yazi(t.get("ad")), round(t["pay"])) for t in _liste(ham.get("token"))
             if _yazi(t.get("ad")) and _sayi(t.get("pay")) is not None]
    return {
        "at": zaman(ham.get("at")),
        # None: liste hiç yok demek, "senden bir şey beklenmiyor" demek değil
        "bekleyen": [(_yazi(b.get("is")), _yazi(b.get("not"))) for b in _liste(bekleyen) if _yazi(b.get("is"))]
                    if isinstance(bekleyen, list) else None,
        "calisan": calisan,
        "limit": limit,
        "token": token[:3],
    }


def oku(yol: Path) -> dict:
    veri = json.loads(yol.read_text(encoding="utf-8-sig"))
    if not isinstance(veri, dict):
        raise ValueError("sözlük değil")
    return sadelestir(veri)


def eski_mi(veri: dict, simdi: datetime) -> bool:
    return veri["at"] is None or simdi - veri["at"] > ESKI


def sure(bas: datetime | None, simdi: datetime, m: dict) -> str:
    if bas is None:
        return ""
    dk = max(0, int((simdi - bas).total_seconds() // 60))
    if dk < 60:
        return m["dk"].format(dk)
    if dk < 1440:
        return m["sa"].format(dk // 60, dk % 60)
    return m["gun"].format(dk // 1440, dk % 1440 // 60)


def saat(an: datetime, simdi: datetime) -> str:
    return an.strftime("%H:%M" if an.date() == simdi.date() else "%d.%m %H:%M")


def kalan(lim: dict, simdi: datetime) -> int | None:
    """Yenilenme saati geçtiyse eldeki yüzde artık doğru değil."""
    return None if lim["yeni"] and lim["yeni"] <= simdi else lim["kalan"]


def limit_notu(lim: dict, simdi: datetime, m: dict) -> str:
    """Sağ uçtaki yazı: yenilenme saati, yüzde yoksa nedeni."""
    if lim["bitti"]:
        return m["limitte"]
    if kalan(lim, simdi) is None:
        return m["bilinmiyor"]
    return "↻ " + saat(lim["yeni"], simdi) if lim["yeni"] else ""


def kucuk_satir(veri: dict | None, simdi: datetime, m: dict) -> str:
    if veri is None:
        return m["dosya_yok"]
    b = veri["bekleyen"]
    ilk = m["liste_yok"] if b is None else m["kucuk"].format(len(b)) if b else m["kucuk_yok"]
    parca = [ilk, m["kucuk_is"].format(sum(not c["neden"] for c in veri["calisan"]))]
    # Claude'un iki sınırından dar olanı
    claude = [n for l in veri["limit"] if l["ad"] == "claude" and (n := kalan(l, simdi)) is not None]
    if claude:
        parca.append("Claude " + m["yuzde"].format(min(claude)))
    return "  ·  ".join(parca)


def yerlestir(sag: int, alt: int, w: int, h: int, alan: tuple[int, int, int, int]) -> tuple[int, int]:
    """Sağ alt köşe sabit; pencere çalışma alanının dışına taşmasın."""
    x0, y0, x1, y1 = alan
    return max(x0, min(sag - w, x1 - w)), max(y0, min(alt - h, y1 - h))


def _rgb(renk: str) -> tuple[int, ...]:
    return tuple(int(renk[i:i + 2], 16) for i in (1, 3, 5))


def tek_kopya(ad: str):
    """Aynı adla ikinci kopya varsa None. Dönen tutamaç süreç boyunca saklanmalı."""
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype = wintypes.HANDLE
    k.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    h = k.CreateMutexW(None, False, "Local\\Jarvis-durum-" + hashlib.sha1(ad.lower().encode()).hexdigest()[:16])
    if h and ctypes.get_last_error() == 183:    # ERROR_ALREADY_EXISTS
        k.CloseHandle(h)
        return None
    return h


def daire(root, cap: int, renk: str, halka: float = 0) -> tk.PhotoImage:
    """Kenarı yumuşak daire (halka > 0: yalnız çizgisi)."""
    on, zemin, r = _rgb(renk), _rgb(ZEMIN), cap / 2
    satirlar = []
    for y in range(cap):
        satir = []
        for x in range(cap):
            uzak = ((x + .5 - r) ** 2 + (y + .5 - r) ** 2) ** .5
            a = max(0.0, min(1.0, r - uzak + .5))
            if halka:
                a -= max(0.0, min(1.0, r - halka - uzak + .5))
            satir.append("#%02x%02x%02x" % tuple(round(z + (o - z) * a) for o, z in zip(on, zemin)))
        satirlar.append("{" + " ".join(satir) + "}")
    resim = tk.PhotoImage(master=root, width=cap, height=cap)
    resim.put(" ".join(satirlar))
    return resim


# --- Windows ----------------------------------------------------------------------------------------------

u32 = ctypes.WinDLL("user32")
for _ad, _tur in (("GetForegroundWindow", []), ("GetParent", [wintypes.HWND]),
                  ("MonitorFromWindow", [wintypes.HWND, wintypes.DWORD]),
                  ("MonitorFromPoint", [wintypes.POINT, wintypes.DWORD])):
    getattr(u32, _ad).restype = wintypes.HANDLE
    getattr(u32, _ad).argtypes = _tur
u32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
u32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
u32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
u32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [ctypes.c_int] * 4 + [wintypes.UINT]
u32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
u32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
for _ad in ("IsWindowVisible", "IsIconic", "IsZoomed", "SetForegroundWindow", "GetDpiForWindow"):
    getattr(u32, _ad).argtypes = [wintypes.HWND]
u32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
u32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
u32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]

# Masaüstü, görev çubuğu, Alt+Tab ve görev görünümü de ekranı kaplar ama uygulama değildir
_KABUK = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "XamlExplorerHostIslandWindow",
          "MultitaskingViewFrame", "ForegroundStaging", "Windows.UI.Core.CoreWindow"}


class _Monitor(ctypes.Structure):
    _fields_ = [("boy", wintypes.DWORD), ("tam", wintypes.RECT), ("is_alani", wintypes.RECT), ("bayrak", wintypes.DWORD)]


u32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Monitor)]


def _monitor(tutamac) -> _Monitor:
    b = _Monitor()
    b.boy = ctypes.sizeof(b)
    u32.GetMonitorInfoW(tutamac, ctypes.byref(b))
    return b


def is_alani(x: int, y: int) -> tuple[int, int, int, int]:
    r = _monitor(u32.MonitorFromPoint(wintypes.POINT(x, y), 2)).is_alani
    return r.left, r.top, r.right, r.bottom


def tam_ekran_mi(hwnd) -> bool:
    if not hwnd or not u32.IsWindowVisible(hwnd) or u32.IsIconic(hwnd):
        return False
    ad = ctypes.create_unicode_buffer(128)
    u32.GetClassNameW(hwnd, ad, 128)
    if ad.value in _KABUK:
        return False
    r = wintypes.RECT()
    u32.GetWindowRect(hwnd, ctypes.byref(r))
    t = _monitor(u32.MonitorFromWindow(hwnd, 2)).tam
    if r.left > t.left or r.top > t.top or r.right < t.right or r.bottom < t.bottom:
        return False
    # Görev çubuğu gizlenirken ekranı kaplatılmış normal pencere tam ekran sayılmaz
    baslikli = u32.GetWindowLongPtrW(hwnd, -16) & 0x00C00000 == 0x00C00000
    return not (u32.IsZoomed(hwnd) and baslikli)


class OdakKapisi:
    """İçerideyken bu iş parçacığının hiçbir penceresi etkin olamaz. Tk pencereyi kurarken bir an öne
    atlıyor; Deniz yazı yazıyorsa o anki tuş bize düşerdi. Öndeki pencerenin girdisine bağlanmak şart:
    bağlanmadan yalnız engellemek odağı kimseye bırakmıyor."""

    _TUR = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

    def __enter__(self):
        u32.CallNextHookEx.restype = ctypes.c_ssize_t
        u32.CallNextHookEx.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        u32.SetWindowsHookExW.restype = wintypes.HANDLE
        u32.SetWindowsHookExW.argtypes = [ctypes.c_int, self._TUR, wintypes.HANDLE, wintypes.DWORD]
        u32.UnhookWindowsHookEx.argtypes = [wintypes.HANDLE]
        # WH_CBT (5), HCBT_ACTIVATE (5): 1 dönerse etkinleşme olmaz
        self.is_ = self._TUR(lambda kod, w, l: 1 if kod == 5 else u32.CallNextHookEx(None, kod, w, l))
        self.ben = ctypes.windll.kernel32.GetCurrentThreadId()
        self.on = u32.GetForegroundWindow()
        onun = u32.GetWindowThreadProcessId(self.on, None) if self.on else 0
        self.bagli = onun if onun and u32.AttachThreadInput(self.ben, onun, True) else 0
        self.kanca = u32.SetWindowsHookExW(5, self.is_, None, self.ben)
        return self

    def __exit__(self, *_):
        if self.kanca:
            u32.UnhookWindowsHookEx(self.kanca)
        if self.bagli:
            u32.AttachThreadInput(self.ben, self.bagli, False)
        if self.on and not u32.GetForegroundWindow():       # bağlanılamadı (ör. yönetici penceresi): geri ver
            u32.SetForegroundWindow(self.on)


# --- pencere ----------------------------------------------------------------------------------------------

class Pencere:
    def __init__(self, dosya: Path, ayar: Path, dil: str):
        self.dosya, self.ayar_yolu, self.m = dosya, ayar, METIN[dil]
        self.veri: dict | None = None
        self.hata = "dosya_yok"
        self.damga = None
        self.cizilen = None
        self.gizli = True
        self.tam_hwnd = None
        self.tut = None
        self.noktalar: dict = {}
        self.mesgul = False                     # menü ya da soru açık
        self.ayar = {"kucuk": False}
        try:
            kayit = json.loads(ayar.read_text(encoding="utf-8"))
            self.ayar.update({k: kayit[k] for k in ("sag", "alt") if isinstance(kayit.get(k), int)})
            self.ayar["kucuk"] = kayit.get("kucuk") is True
        except (OSError, ValueError, AttributeError):
            pass

        with OdakKapisi():
            self.root = r = tk.Tk()
            r.withdraw()
            r.title(self.m["ad"])
            r.overrideredirect(True)
            r.configure(bg=ZEMIN)
            self.c = tk.Canvas(r, bg=ZEMIN, highlightthickness=0, bd=0)
            self.c.pack(fill="both", expand=True)
            r.update_idletasks()
            self.hwnd = u32.GetParent(r.winfo_id()) or r.winfo_id()
        # Üstte, görev çubuğunda yok, tıklanınca da öne geçmez
        stil = u32.GetWindowLongPtrW(self.hwnd, -20) | 0x8 | 0x80 | 0x08000000
        u32.SetWindowLongPtrW(self.hwnd, -20, stil)
        kose = ctypes.c_int(2)                  # Windows 11 yuvarlak köşe
        ctypes.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(self.hwnd), 33, ctypes.byref(kose), 4)

        if "sag" not in self.ayar or "alt" not in self.ayar:
            x0, y0, x1, y1 = is_alani(0, 0)
            pay = round(DIS * self._olcek_nokta(x1 - 1, y1 - 1))
            self.ayar.update(sag=x1 - pay, alt=y1 - pay)
        self.olcek = 0.0
        self.c.bind("<ButtonPress-1>", self._bas)
        self.c.bind("<B1-Motion>", self._surukle)
        self.c.bind("<ButtonRelease-1>", self._birak)
        self.c.bind("<ButtonRelease-3>", self._menu)
        r.protocol("WM_DELETE_WINDOW", self._cik)
        self._dosya_tik()
        self._ekran_tik()

    # --- ölçek ve yazı

    @staticmethod
    def _olcek_nokta(x: int, y: int) -> float:
        dx, dy = wintypes.UINT(96), wintypes.UINT(96)
        mon = u32.MonitorFromPoint(wintypes.POINT(x, y), 2)
        ctypes.windll.shcore.GetDpiForMonitor(wintypes.HANDLE(mon), 0, ctypes.byref(dx), ctypes.byref(dy))
        return dx.value / 96

    def _yazilar(self, olcek: float) -> None:
        self.olcek = olcek
        metin, sayi = "Segoe UI Variable Text", "Bahnschrift"

        def f(aile, boy, kalin=False):          # eksi boy = piksel: Tk'nin kendi ölçeği karışmasın
            return tkfont.Font(self.root, family=aile, size=-round(boy * olcek), weight="bold" if kalin else "normal")

        self.f = {"baslik": f(metin, 19, True), "is": f(metin, 15, True), "orta": f(metin, 13, True),
                  "yazi": f(metin, 12), "rozet": f(sayi, 15, True), "sayi": f(sayi, 12.5)}

    def p(self, n: float) -> int:
        return round(n * self.olcek)

    # --- çizim

    def _yaz(self, x, y, metin, yazi, renk, anchor="nw", width=0) -> int:
        """Yazının altındaki y."""
        no = self.c.create_text(x, y, text=metin, font=self.f[yazi], fill=renk, anchor=anchor, width=width)
        return self.c.bbox(no)[3]

    def _nokta(self, x, y, cap: float, renk, dolu=True) -> None:
        """Daire, resim olarak: Tk'nin kendi dairesi kenar yumuşatmıyor. PhotoImage saydam piksel tutamaz,
        kenar zemine karıştırılır."""
        ad = (cap, renk, dolu, self.olcek)
        if ad not in self.noktalar:
            self.noktalar[ad] = daire(self.root, self.p(cap), renk, max(1.0, 1.4 * self.olcek) if not dolu else 0)
        self.c.create_image(x, y, image=self.noktalar[ad])

    def _sigdir(self, metin: str, yazi: str, en: int) -> str:
        f = self.f[yazi]
        if f.measure(metin) <= en:
            return metin
        while metin and f.measure(metin + "…") > en:
            metin = metin[:-1]
        return metin.rstrip() + "…"

    def _bolum(self, y: int, ad: str) -> int:
        p, sag = self.p, self.p(GENISLIK - KENAR)
        self.c.create_line(p(KENAR), y + p(12), sag, y + p(12), fill=CIZGI, width=max(1, p(1)))
        return self._yaz(p(KENAR), y + p(20), ad, "orta", SOLUK) + p(4)

    def _alt_yazi(self, y: int, simdi: datetime, eski: bool) -> int:
        p, an = self.p, self.veri["at"]
        metin = self.m["son"].format(saat(an, simdi) if an else "?") + (f"  ·  {self.m['eski']}" if eski else "")
        if self.hata:
            metin, eski = self.m[self.hata], True
        return self._yaz(p(KENAR), y, metin, "yazi", TURUNCU if eski else SOLUK) + p(KENAR - 4)

    def _buyuk(self, simdi: datetime, is_sayisi: int, ayrinti_sayisi: int) -> int:
        p, m, v, c = self.p, self.m, self.veri, self.c
        sol, sag = p(KENAR), p(GENISLIK - KENAR)
        en = sag - sol
        if v is None:
            y = self._yaz(sol, p(KENAR), m[self.hata], "is", TURUNCU, width=en)
            return self._yaz(sol, y + p(2), str(self.dosya), "yazi", SOLUK, width=en) + p(KENAR)

        eski = eski_mi(v, simdi)
        isler = v["bekleyen"] or []
        if isler:
            y = self._yaz(sol, p(KENAR - 4), m["baslik"], "baslik", YAZI)
            orta, n = (p(KENAR - 4) + y) / 2, str(len(isler))
            self._nokta(sag - p(12), orta, 24, VURGU)
            c.create_text(sag - p(12), orta, text=n, font=self.f["rozet"], fill=KOYU)
        else:
            okunmadi = v["bekleyen"] is None
            y = self._yaz(sol, p(KENAR - 4), m["liste_yok" if okunmadi else "yok"], "is",
                          TURUNCU if okunmadi else YAZI, width=en)
        for i, (baslik, ayrinti) in enumerate(isler[:is_sayisi]):
            y = self._yaz(sol, y + p(8), baslik, "is", VURGU, width=en)
            if ayrinti and i < ayrinti_sayisi:
                y = self._yaz(sol, y, ayrinti, "yazi", SOLUK, width=en)
        if len(isler) > is_sayisi:
            y = self._yaz(sol, y + p(8), m["daha"].format(len(isler) - is_sayisi), "orta", VURGU)

        y = self._bolum(y, m["calisan"])
        calisan = v["calisan"]
        if not calisan:
            y = self._yaz(sol, y, m["calisan_yok"], "yazi", SOLUK)
        for s in calisan:
            aktif = not s["neden"]
            sag_metin = "  ·  ".join(x for x in (
                s["kim"].capitalize(), "" if aktif else m[s["neden"]], sure(s["bas"], simdi, m)) if x)
            ic = sol + p(14)
            alt = self._yaz(sag, y + p(1), sag_metin, "sayi", ANA if aktif else SOLUK, anchor="ne")
            yer = sag - ic - self.f["sayi"].measure(sag_metin) - p(10)
            alt = max(alt, self._yaz(ic, y, self._sigdir(s["ad"], "orta", yer), "orta", YAZI))
            self._nokta(sol + p(4), (y + alt) / 2, 8, ANA if aktif else SOLUK, dolu=aktif)
            y = alt
            if s["is"]:
                y = self._yaz(ic, y, self._sigdir(s["is"], "yazi", sag - ic), "yazi", SOLUK)
            y += p(6)

        y = self._bolum(y - (p(6) if calisan else 0), m["limit"])
        if not v["limit"]:
            y = self._yaz(sol, y, m["bilinmiyor"], "yazi", SOLUK)
        onceki = ""
        for lim in v["limit"]:
            n = kalan(lim, simdi)
            ilk, onceki = lim["ad"] != onceki, lim["ad"]
            alt = self._yaz(sol, y, lim["ad"].capitalize() if ilk else " ", "orta", YAZI)
            my = (y + alt) / 2
            c.create_text(sag, my, text=limit_notu(lim, simdi, m), font=self.f["sayi"], fill=SOLUK, anchor="e")
            if lim["pencere"]:
                c.create_text(sol + p(60), my, text=m[lim["pencere"]], font=self.f["yazi"], fill=SOLUK, anchor="w")
            if n is not None:
                renk = SOLUK if eski or self.hata else TURUNCU if n <= AZ_LIMIT else ANA
                x0, x1, kal = sol + p(142), sol + p(190), max(2, p(4))
                c.create_text(x0 - p(8), my, text=m["yuzde"].format(n), font=self.f["sayi"], fill=YAZI, anchor="e")
                c.create_rectangle(x0, my - kal / 2, x1, my + kal / 2, fill=CIZGI, width=0)
                c.create_rectangle(x0, my - kal / 2, x0 + (x1 - x0) * n / 100, my + kal / 2, fill=renk, width=0)
            y = alt + p(3)

        if v["token"]:
            y = self._bolum(y, m["yakan"])
            for ad, pay in v["token"]:
                alt = self._yaz(sag, y, m["yuzde"].format(pay), "sayi", YAZI, anchor="ne")
                yer = en - self.f["sayi"].measure(m["yuzde"].format(pay)) - p(10)
                y = max(alt, self._yaz(sol, y, self._sigdir(ad, "yazi", yer), "yazi", YAZI)) + p(2)
        return self._alt_yazi(y + p(8), simdi, eski)

    def _kucuk(self, simdi: datetime) -> tuple[int, int]:
        p = self.p
        kotu = self.veri is None or bool(self.hata) or eski_mi(self.veri, simdi)
        var = bool(self.veri and self.veri["bekleyen"])
        orta = p(18)
        self._nokta(p(18), orta, 8, TURUNCU if kotu else VURGU if var else ANA)
        metin = kucuk_satir(self.veri, simdi, self.m)
        if kotu and self.veri is not None:
            metin += f"  ·  {self.m['eski']}"
        no = self.c.create_text(p(30), orta, text=metin, font=self.f["orta"], fill=TURUNCU if kotu else YAZI, anchor="w")
        return self.c.bbox(no)[2] + p(14), 2 * orta

    def ciz(self) -> None:
        simdi = datetime.now().astimezone()
        alan = is_alani(self.ayar["sag"] - 1, self.ayar["alt"] - 1)
        olcek = self._olcek_nokta(self.ayar["sag"] - 1, self.ayar["alt"] - 1)
        imza = (self.damga, self.hata, self.ayar["kucuk"], simdi.strftime("%d %H:%M"), alan, olcek,
                self.veri is not None and eski_mi(self.veri, simdi), self.ayar["sag"], self.ayar["alt"])
        if imza == self.cizilen:
            return
        self.cizilen = imza
        if olcek != self.olcek:
            self._yazilar(olcek)
        self.c.delete("all")
        if self.ayar["kucuk"]:
            w, h = self._kucuk(simdi)
        else:
            w = self.p(GENISLIK)
            n = len(self.veri["bekleyen"] or []) if self.veri else 0
            # Ekrana sığmıyorsa önce sondaki ayrıntılar, sonra sondaki işler düşer
            for k in range(2 * n + 1):
                self.c.delete("all")
                h = self._buyuk(simdi, n - max(0, k - n), max(0, n - k))
                if h <= alan[3] - alan[1] - 2 * self.p(DIS):
                    break
        x, y = yerlestir(self.ayar["sag"], self.ayar["alt"], w, h, alan)
        self.root.geometry(f"{w}x{h}+{x}+{y}")
        self.root.update_idletasks()
        if not self.gizli:
            self._goster()

    # --- görünürlük

    def _goster(self) -> None:
        self.gizli = False
        u32.ShowWindow(self.hwnd, 4)            # SW_SHOWNOACTIVATE (Tk'nin deiconify'ı odağı çalıyor)
        u32.SetWindowPos(self.hwnd, -1, 0, 0, 0, 0, 0x1 | 0x2 | 0x10 | 0x40)    # en üstte, yer/boy/odak değişmeden

    def _ekran_tik(self) -> None:
        on = u32.GetForegroundWindow()
        if tam_ekran_mi(on):
            self.tam_hwnd = on
        elif self.tam_hwnd and not (tam_ekran_mi(self.tam_hwnd) and u32.MonitorFromWindow(self.tam_hwnd, 2)
                                    == u32.MonitorFromWindow(self.hwnd, 2)):
            # Öbür monitöre tıklayınca oyunun üstüne çıkmasın: oyun hâlâ bu ekranı kaplıyorsa gizli kal
            self.tam_hwnd = None
        if self.tam_hwnd and not self.gizli:
            self.gizli = True
            u32.ShowWindow(self.hwnd, 0)
        elif not self.tam_hwnd:
            if self.tut is None and not self.mesgul:
                self.ciz()                      # dakika, monitör ya da ölçek değişmiş olabilir
            if self.gizli:
                self._goster()
        self.root.after(1000, self._ekran_tik)

    def _dosya_tik(self) -> None:
        try:
            st = self.dosya.stat()
            damga = (st.st_mtime_ns, st.st_size)
            if damga != self.damga or self.hata:
                self.veri, self.hata, self.damga = oku(self.dosya), "", damga
        except FileNotFoundError:
            self.hata = "dosya_yok"             # eldeki son bilgi kalır, altta söylenir
        except (OSError, ValueError):
            self.hata = "dosya_bozuk"
        self.root.after(5000, self._dosya_tik)

    # --- fare

    def _bas(self, e) -> None:
        self.tut = (e.x_root, e.y_root, self.root.winfo_x(), self.root.winfo_y(), False)

    def _surukle(self, e) -> None:
        if not self.tut:
            return
        x, y, px, py, tasindi = self.tut
        if tasindi or abs(e.x_root - x) + abs(e.y_root - y) > self.p(5):
            self.tut = (x, y, px, py, True)
            self.root.geometry(f"+{px + e.x_root - x}+{py + e.y_root - y}")

    def _birak(self, e) -> None:
        if not self.tut:
            return
        x, y, px, py, tasindi = self.tut
        self.tut = None
        if tasindi:
            self.ayar["sag"] = px + e.x_root - x + self.root.winfo_width()
            self.ayar["alt"] = py + e.y_root - y + self.root.winfo_height()
            self.cizilen = None
            self._kaydet()
            self.ciz()
        else:
            self._degistir()

    def _degistir(self) -> None:
        self.ayar["kucuk"] = not self.ayar["kucuk"]
        self._kaydet()
        self.ciz()

    def _menu(self, e) -> None:
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label=self.m["ac" if self.ayar["kucuk"] else "kucult"], command=self._degistir)
        menu.add_command(label=self.m["kapat"], command=self._cik)
        self.mesgul = True
        try:
            menu.tk_popup(e.x_root, e.y_root)
        finally:
            menu.grab_release()
            self.mesgul = False

    def _cik(self) -> None:
        self.mesgul = True
        if messagebox.askyesno(self.m["ad"], self.m["sor"], parent=self.root):
            self.root.destroy()
        self.mesgul = False

    def _kaydet(self) -> None:
        try:
            self.ayar_yolu.parent.mkdir(parents=True, exist_ok=True)
            self.ayar_yolu.write_text(json.dumps(self.ayar), encoding="utf-8")
        except OSError:
            pass                                # yer hatırlanmaz, pencere çalışır


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description="Durum penceresi")
    a.add_argument("--dosya", type=Path, default=DOSYA)
    a.add_argument("--ayar", type=Path, default=Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Jarvis" / "durum-pencere.json")
    a.add_argument("--dil", choices=sorted(METIN))
    s = a.parse_args(argv)
    kilit = tek_kopya("pencere " + str(s.ayar.resolve()))
    if not kilit:
        return 0
    u32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))      # monitör başına: %125 ve %150'de net
    Pencere(s.dosya, s.ayar, dil_sec(s.dil)).root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
