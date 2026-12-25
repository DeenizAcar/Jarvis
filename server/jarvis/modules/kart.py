"""Kürenin yanındaki konuşma kartı: koyu cam, ince ışıklı kenar, "sen" ve "Jarvis" satırları. GDI+ ile çizilir (ek paket yok).

Kendi başına pencere açmaz; `modules/kure.py` süreci hazır belleğe çizdirip saydam pencereye basar.
"""

from __future__ import annotations

import ctypes
from ctypes import byref, c_float as F, c_int, c_uint, c_void_p as P


class _Giris(ctypes.Structure):
    _fields_ = [("v", c_uint), ("cb", P), ("a", c_int), ("b", c_int)]


class _RF(ctypes.Structure):
    _fields_ = [("x", F), ("y", F), ("w", F), ("h", F)]


class Kart:
    def __init__(self, olcek: float):
        self.g = ctypes.WinDLL("gdiplus")
        self.k = olcek
        t = ctypes.c_size_t()
        self.g.GdiplusStartup(byref(t), byref(_Giris(1)), None)
        self.fmt = P()
        self.g.GdipCreateStringFormat(0, 0, byref(self.fmt))
        self.g.GdipSetStringFormatTrimming(self.fmt, 3)  # sözcükte üç nokta
        self.en, self.ek = int(372 * olcek), int(18 * olcek)
        self.yazi = {ad: self._font(ad, px, st) for ad, px, st in (("ust", 12, 1), ("sen", 13, 0), ("ben", 15.5, 0), ("alt", 10.5, 0))}

    def _font(self, ad, px, stil):
        for aile in ("Segoe UI Variable Display" if ad == "ben" else "Segoe UI Variable Text", "Segoe UI"):
            a, f = P(), P()
            if self.g.GdipCreateFontFamilyFromName(ctypes.c_wchar_p(aile), None, byref(a)) == 0:
                self.g.GdipCreateFont(a, F(px * self.k), stil, 2, byref(f))
                return f
        return None

    def _olc(self, gr, s: str, ad: str, en: float, enk: float) -> float:
        r = _RF()
        self.g.GdipMeasureString(gr, ctypes.c_wchar_p(s), -1, self.yazi[ad], byref(_RF(0, 0, en, enk)), self.fmt, byref(r), None, None)
        return min(r.h, enk)

    def _yaz(self, gr, s: str, ad: str, x, y, en, boy, argb: int) -> None:
        b = P()
        self.g.GdipCreateSolidFill(c_uint(argb), byref(b))
        self.g.GdipDrawString(gr, ctypes.c_wchar_p(s), -1, self.yazi[ad], byref(_RF(x, y, en, boy)), self.fmt, b)
        self.g.GdipDeleteBrush(b)

    def _yol(self, x, y, en, boy, r):
        p = P()
        self.g.GdipCreatePath(0, byref(p))
        d = 2 * r
        for ax, ay, a in ((x, y, 180), (x + en - d, y, 270), (x + en - d, y + boy - d, 0), (x, y + boy - d, 90)):
            self.g.GdipAddPathArc(p, F(ax), F(ay), F(d), F(d), F(a), F(90))
        self.g.GdipClosePathFigure(p)
        return p

    def ciz(self, bits, en: int, boy: int, baslik: str, sen: str, ben: str, renk: tuple, kirmizi: bool = False, gorev: dict | None = None) -> int:
        """`bits`: en×boy 32 bit PARGB bellek. Kartın gerçek yüksekliği döner (üstten başlar). gorev: {"adimlar", "simdi"} altta liste olur."""
        ctypes.memset(bits, 0, en * boy * 4)
        bm, gr = P(), P()
        self.g.GdipCreateBitmapFromScan0(en, boy, en * 4, 0xE200B, bits, byref(bm))
        self.g.GdipGetImageGraphicsContext(bm, byref(gr))
        self.g.GdipSetSmoothingMode(gr, 4)
        self.g.GdipSetTextRenderingHint(gr, 4)
        k, e = self.k, self.ek
        ic = en - 2 * e
        h0 = 16 * k
        h1 = self._olc(gr, sen, "sen", ic, 44 * k) + 5 * k if sen else 0
        # Görev satırları önce ölçülür: yer onlarındır, uzun konuşma kısalır
        satir = [(a, "sen", 0xFF8FA3B8 if not kirmizi else 0xFFB89A98, 18 * k) for a in (gorev or {}).get("adimlar") or []]
        if (gorev or {}).get("simdi"):
            satir.append((gorev["simdi"], "ben", 0xFFF1F6FC, 42 * k))
        if gorev:
            satir.append(("Örnek görev" if gorev.get("ornek") else "Ekran görüntüsü Gemini'ye gider", "alt", 0xFF66788C if not kirmizi else 0xFF8A6E6C, 15 * k))
        boylar = [self._olc(gr, s, ad, ic - 14 * k, enk) + 3 * k for s, ad, _, enk in satir]
        h3 = sum(boylar) + (4 * k if satir and (sen or ben) else 0)
        h2 = self._olc(gr, ben, "ben", ic, boy - e * 1.7 - h0 - h1 - h3 - 8 * k) if ben else 0
        H = int(min(boy, e * 0.8 + h0 + 4 * k + h1 + h2 + h3 + e * 0.85))
        rgb = (renk[0] << 16) | (renk[1] << 8) | renk[2]
        zem = 0x1A0A0C if kirmizi else 0x0A1220
        p = self._yol(1, 1, en - 3, H - 3, 18 * k)
        b = P()
        self.g.GdipCreateLineBrush(byref((F * 2)(0, 0)), byref((F * 2)(en, H)), c_uint(0xF0000000 | (zem + 0x070A0E)), c_uint(0xEA000000 | zem), 0, byref(b))
        self.g.GdipFillPath(gr, b, p)
        self.g.GdipDeleteBrush(b)
        self.g.GdipCreateLineBrush(byref((F * 2)(0, 0)), byref((F * 2)(en, H)), c_uint(0xC8000000 | rgb), c_uint(0x22000000 | rgb), 0, byref(b))
        kal = P()
        self.g.GdipCreatePen2(b, F(1.3 * k), 2, byref(kal))
        self.g.GdipDrawPath(gr, kal, p)
        self.g.GdipDeletePen(kal)
        self.g.GdipDeleteBrush(b)
        self.g.GdipDeletePath(p)
        self.g.GdipCreateSolidFill(c_uint(0xFF000000 | rgb), byref(b))
        y = e * 0.8
        self.g.GdipFillEllipse(gr, b, F(e + 2 * k), F(y + 5 * k), F(6 * k), F(6 * k))
        self.g.GdipDeleteBrush(b)
        self._yaz(gr, baslik, "ust", e + 12 * k, y, ic, h0 + 4 * k, 0xFF000000 | rgb)
        y += h0 + 4 * k
        if sen:
            self._yaz(gr, sen, "sen", e, y, ic, h1, 0xFF8FA3B8 if not kirmizi else 0xFFB89A98)
            y += h1
        if ben:
            self._yaz(gr, ben, "ben", e, y, ic, h2 + 2 * k, 0xFFF1F6FC)
            y += h2
        y += h3 - sum(boylar)
        for (s, ad, argb, _), b1 in zip(satir, boylar):
            if ad == "sen":  # yapılan adım: dolu nokta
                b = P()
                self.g.GdipCreateSolidFill(c_uint(0x90000000 | rgb), byref(b))
                self.g.GdipFillEllipse(gr, b, F(e + 2 * k), F(y + 6 * k), F(5 * k), F(5 * k))
                self.g.GdipDeleteBrush(b)
            self._yaz(gr, s, ad, e + (14 * k if ad == "sen" else 0), y, ic - 14 * k, b1 + 2 * k, argb)
            y += b1
        self.g.GdipDeleteGraphics(gr)
        self.g.GdipDisposeImage(bm)
        return H
