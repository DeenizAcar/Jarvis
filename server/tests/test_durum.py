"""Durum penceresinin dosya okuması ve hesapları. Gerçek durum dosyasına bakmaz, pencere açmaz, ağ yok.
python tests/test_durum.py"""
import ctypes
import json
import re
import tempfile
import unittest
from datetime import datetime, timedelta
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
from unittest.mock import patch

BETIK = Path(__file__).resolve().parents[2] / "scripts" / "durum"
_y = SourceFileLoader("durum_pencere", str(BETIK / "pencere.pyw"))
p = module_from_spec(spec_from_loader("durum_pencere", _y))
_y.exec_module(p)

SIMDI = datetime(2026, 12, 31, 11, 20, 5).astimezone()
TR = p.METIN["tr"]


def ms(**fark) -> int:
    return int((SIMDI + timedelta(**fark)).timestamp() * 1000)


def ornek() -> dict:
    return {
        "at": ms(minutes=-4),
        "bekleyen": [{"is": "İlk iş", "not": "Ayrıntısı"}, {"is": "İkinci"}],
        "calisan": [{"ad": "Oyun", "kim": "claude", "is": "Ses işi", "bas": ms(minutes=-80)}],
        "duran": [{"ad": "Site", "neden": "limit"}, {"ad": "Araç", "neden": "memory"}],
        "limit": {"gemini": {"bes": {"kalan": 26, "yeni": ms(minutes=30)}},
                  "claude": {"hafta": {"kalan": 28, "yeni": ms(days=1)}, "bes": {"kalan": 74, "yeni": ms(hours=2)}},
                  "codex": {"bitti": True}},
        "token": [{"ad": "ofis", "pay": 23}, {"ad": "DencoreX", "pay": 17}, {"ad": "HouseNerd", "pay": 16},
                  {"ad": "dördüncü", "pay": 1}],
    }


class Okuma(unittest.TestCase):
    def test_tam_dosya(self):
        v = p.sadelestir(ornek())
        self.assertEqual(v["at"], SIMDI.replace(microsecond=0) - timedelta(minutes=4))
        self.assertEqual(v["bekleyen"], [("İlk iş", "Ayrıntısı"), ("İkinci", "")])
        self.assertEqual([(c["ad"], c["neden"]) for c in v["calisan"]], [("Oyun", ""), ("Site", "limitte"), ("Araç", "bellek")])
        self.assertEqual([(l["ad"], l["pencere"], l["kalan"], l["bitti"]) for l in v["limit"]],
                         [("claude", "bes", 74, False), ("claude", "hafta", 28, False), ("codex", "", None, True),
                          ("gemini", "bes", 26, False)])
        self.assertEqual(v["token"], [("ofis", 23), ("DencoreX", 17), ("HouseNerd", 16)], "en çok yakan üç")

    def test_eksik_alan(self):
        v = p.sadelestir({})
        self.assertEqual(v, {"at": None, "bekleyen": None, "calisan": [], "limit": [], "token": []})
        self.assertTrue(p.eski_mi(v, SIMDI))
        self.assertEqual(p.sadelestir({"bekleyen": []})["bekleyen"], [])

    def test_bozuk_alan(self):
        v = p.sadelestir({"at": "dün", "bekleyen": ["yazı", {"not": "adsız"}, {"is": 5}], "calisan": {"ad": "x"},
                          "duran": [None, {}], "token": [{"ad": "a", "pay": "çok"}, {"pay": 3}],
                          "limit": {"claude": {"bes": {"kalan": float("nan")}, "hafta": [1]}, "codex": "x",
                                    "gemini": {"bes": {"kalan": 250, "yeni": 10 ** 30}}}})
        self.assertEqual((v["at"], v["bekleyen"], v["token"]), (None, [], []))
        self.assertEqual(len(v["calisan"]), 1)
        self.assertEqual([(l["ad"], l["kalan"], l["yeni"]) for l in v["limit"]], [("gemini", 100, None)])
        for tur in ([], "yazı", 3, None):
            self.assertEqual(p.sadelestir({"limit": tur, "bekleyen": tur if tur != [] else 0})["limit"], [])

    def test_dosya(self):
        with tempfile.TemporaryDirectory() as t:
            yol = Path(t) / "durum.json"
            yol.write_bytes(b"\xef\xbb\xbf" + json.dumps(ornek()).encode())
            self.assertEqual(len(p.oku(yol)["bekleyen"]), 2)
            for bozuk in (b"{yarim", b"[]", b"\xff\xfe"):
                yol.write_bytes(bozuk)
                self.assertRaises(ValueError, p.oku, yol)
            self.assertRaises(FileNotFoundError, p.oku, Path(t) / "yok.json")

    def test_varsayilan_yol(self):
        depo = Path(__file__).resolve().parents[2]
        self.assertEqual(p.DOSYA, depo.parent / "ekip-durum" / "durum.json")

    def test_yalniz_okur(self):
        kod = (BETIK / "pencere.pyw").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"^\s*(?:import|from) (?:subprocess|socket|urllib|http)", kod, re.M))
        self.assertEqual(kod.count(".write_text("), 1, "yazdığı tek dosya kendi ayarı")

    def test_ikinci_kopya_kapanir(self):
        with tempfile.TemporaryDirectory() as t:
            ayar = Path(t) / "yer.json"
            kilit = p.tek_kopya("pencere " + str(ayar.resolve()))
            self.assertTrue(kilit)
            try:
                with patch.object(p, "Pencere", side_effect=AssertionError("pencere açılmamalı")):
                    self.assertEqual(p.main(["--ayar", str(ayar)]), 0)
            finally:
                ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(kilit))


class PencereHesabi(unittest.TestCase):
    def test_diller_ayni(self):
        self.assertEqual(p.METIN["en"].keys(), p.METIN["tr"].keys())
        for a, dil in ((0x41F, "tr"), (0x409, "en"), (0x407, "en")):
            with patch.object(ctypes.windll.kernel32, "GetUserDefaultUILanguage", lambda a=a: a):
                self.assertEqual(p.dil_sec(), dil)
        self.assertEqual(p.dil_sec("en"), "en")

    def test_eski(self):
        for dk, eski in ((0, False), (24.9, False), (25.1, True)):
            self.assertEqual(p.eski_mi({"at": SIMDI - timedelta(minutes=dk)}, SIMDI), eski)

    def test_sure(self):
        for dk, yazi in ((0, "0 dk"), (59, "59 dk"), (80, "1 sa 20 dk"), (1500, "1 gün 1 sa"), (-1, "0 dk")):
            self.assertEqual(p.sure(SIMDI - timedelta(minutes=dk), SIMDI, TR), yazi)
        self.assertEqual(p.sure(None, SIMDI, TR), "")

    def test_kucuk_satir(self):
        v = p.sadelestir(ornek())
        self.assertEqual(p.kucuk_satir(v, SIMDI, TR), "2 iş benden  ·  1 çalışıyor  ·  Claude %28")
        self.assertEqual(p.kucuk_satir(None, SIMDI, TR), "Durum dosyası henüz yok")
        self.assertIn("Liste okunamadı", p.kucuk_satir(p.sadelestir({}), SIMDI, TR), "okunamayan liste 'beklenen yok' demek değil")

    def test_limit_notu(self):
        lim = {"kalan": 5, "yeni": SIMDI + timedelta(minutes=50), "bitti": False}
        self.assertEqual(p.limit_notu(lim, SIMDI, TR), "↻ 12:10")
        self.assertEqual(p.limit_notu(lim | {"yeni": SIMDI + timedelta(days=1)}, SIMDI, TR), "↻ 01.01 11:20")
        self.assertEqual(p.limit_notu(lim | {"yeni": None}, SIMDI, TR), "")
        gecmis = lim | {"yeni": SIMDI - timedelta(minutes=1)}
        self.assertEqual((p.kalan(gecmis, SIMDI), p.limit_notu(gecmis, SIMDI, TR)), (None, "bilinmiyor"), "yenilenmiş")
        self.assertEqual(p.limit_notu({"kalan": None, "yeni": None, "bitti": True}, SIMDI, TR), "limitte")

    def test_yerlestir(self):
        alan = (0, 0, 1920, 1040)
        self.assertEqual(p.yerlestir(1908, 1028, 320, 500, alan), (1588, 528))
        self.assertEqual(p.yerlestir(1908, 100, 320, 500, alan), (1588, 0))
        self.assertEqual(p.yerlestir(-200, 5000, 320, 500, (-1920, 0, 0, 1040)), (-520, 540))


if __name__ == "__main__":
    unittest.main()
