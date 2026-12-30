"""Sahte kurul. Ağ, hesap, gerçek CLI ve cihaz kullanmaz."""
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ["JARVIS_NO_SCHEDULER"] = "1"
os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()

from jarvis.brain import claude_bridge
from jarvis.modules import kurul as k
from jarvis.router import intents
from jarvis.voice import wake


class Kurul(unittest.TestCase):
    def setUp(self):
        self.log = []
        self.oy = dict.fromkeys(k.UYELER, "Codex")
        self.ilk = {"Claude": "Sesli çalış.", "Codex": "Yazarak çalış.", "Gemini": "Dinleyerek çalış."}

    def sahte(self, ad, istem, iptal, son):
        self.log.append((ad, istem))
        if '"görüşler"' in istem:
            return self.oy[ad] + " | Maliyet yüksek.", ""
        return self.ilk[ad], ""

    def test_iki_tur(self):
        with patch.object(k, "_iste", self.sahte), patch("jarvis.modules.kisisel.misafir", return_value=False):
            r = intents.route("Jarvis, kurula sor: Nasıl çalışmalı?")
            self.assertIn("Yazarak çalış.", r.speak)
            self.assertEqual(3, len(k.kart()["uyeler"]))
            self.assertEqual("Nasıl çalışmalı?", k.kart()["soru"])
        self.assertEqual(6, len(self.log))
        self.assertEqual(1, len({p for _, p in self.log[:3]}))
        for i, (_, istem) in enumerate(self.log):
            for metin in self.ilk.values():
                self.assertEqual(i >= 3, metin in istem)
            self.assertNotIn("Maliyet yüksek", istem)
        with patch("jarvis.modules.kisisel.misafir", return_value=True):
            self.assertIsNone(k.kart())

    def test_ayrilik(self):
        self.oy["Claude"] = "Hiçbiri"
        with patch.object(k, "_iste", self.sahte):
            r = intents.route("Üçünüz ne dersiniz: Nasıl çalışmalı?", phone=True)
            self.assertIn("Uzlaşamadılar", r.speak)
            self.assertIsNone(k.kart())

    def test_gizlilik(self):
        with patch.object(k, "_iste") as fn:
            for s in ("ŞİFREM", "SIFRE", "1234 5678 9012 3456", "sk-abcd", "API_KEY", "anahtarım",
                      "gelen mailler", "okul notlarım", "x@example.invalid", "ödevim", "hafızam", "CVV 123",
                      "parolam", "Bearer abc", "şif\u200bre", "Abcd1!xyz", "kart no", "token"):
                self.assertIn("göndermedim", intents.route("Kurula sor: " + s, phone=True).speak, s)
            intents.route("kurula sor: test", from_model=True)
            fn.assert_not_called()
        self.assertIsNone(k.soru("kurula sorulacak bir şey yok"))
        self.assertTrue(wake.istek_gibi("üçünüz ne dersiniz: test"))
        self.assertEqual(("", "Test modu"), k._iste("Codex", "", None, 0))

    def test_limit(self):
        def yanit(ad, *args):
            if ad == "Gemini":
                self.log.append((ad, ""))
                return "", "Limit doldu"
            return self.sahte(ad, *args)
        with patch.object(k, "_iste", yanit):
            ses, kart = k.sor("Test")
            self.assertIn("Limit doldu", kart)
            self.assertIn("uzlaştı", ses)
            self.assertEqual(5, len(self.log))

    def test_yanit_da_suzulur(self):
        self.ilk["Claude"] = "şifre"
        self.ilk["Gemini"] = ""
        with patch.object(k, "_iste", self.sahte):
            ses, kart = k.sor("Test")
            self.assertIn("Yalnız Codex", ses)
            self.assertNotIn("şifre", kart)
            self.assertEqual(3, len(self.log))

    def test_dur(self):
        basladi = threading.Event()
        def bekle(ad, istem, iptal, son):
            basladi.set()
            iptal.wait(2)
            return "yanıt", ""
        with patch.object(k, "_iste", bekle):
            t = threading.Thread(target=k.sor, args=("Test",))
            t.start()
            self.assertTrue(basladi.wait(1))
            self.assertTrue(wake.durdurulacak())
            self.assertIn("hâlâ", k.sor("Başka")[0])
            self.assertEqual("kurul", intents.route("dur", phone=True).intent)
            t.join(1)
            self.assertFalse(t.is_alive())
            self.assertIsNone(k.kart())

    def test_sure(self):
        def yavas(*args):
            time.sleep(.3)
            return "Geç", ""
        with patch.object(k, "_iste", yavas), patch.object(k, "SURE", .1):
            bas = time.monotonic()
            ses, kart = k.sor("Test")
            self.assertLess(time.monotonic() - bas, .25)
            self.assertIn("Süre doldu", kart)
            self.assertNotIn("Geç", ses)

    def test_araclar(self):
        with tempfile.TemporaryDirectory() as d, patch("shutil.which", return_value="codex.exe"):
            args = k._komut("Codex", d)
            self.assertEqual("read-only", args[args.index("--sandbox") + 1])
            self.assertIn("--no-read-memories", args)
            self.assertIn("--agent", k._komut("Gemini", d))
            self.assertIn("tools: []", (Path(d) / ".agents/agents/jarvis-kurul.md").read_text("utf8"))
        b = claude_bridge.ClaudeBridge.__new__(claude_bridge.ClaudeBridge)
        b.exe, b.cfg, b.workdir = "fake", Mock(model=""), "."
        run = Mock(return_value=subprocess.CompletedProcess([], 1, b"", b"rate limit"))
        with patch.object(claude_bridge, "_token_order", return_value=[("a", "a"), ("b", "b")]):
            b.tek("test", "test", tek_cagri=run)
            run.assert_called_once()

    def test_cli(self):
        with patch.object(k, "_calistir") as run:
            run.return_value = subprocess.CompletedProcess([], 0,
                b'{"event":"init"}\n{"event":"result","result":{"status":"SUCCESS","response":"Yanittir"}}\n', b"")
            gercek_adaptor = k._iste.__wrapped__  # yalnız sahte süreçle
            self.assertEqual(("Yanittir", ""), gercek_adaptor("Gemini", "soru", None, 1))
            args, girdi = run.call_args.args[-2:]
            self.assertNotIn("soru", args)
            self.assertIn(b'"content": "soru"', girdi)
            run.return_value = subprocess.CompletedProcess([], 1, b"", b"429")
            with patch("shutil.which", return_value="codex.exe"):
                self.assertEqual(("", "Limit doldu"), gercek_adaptor("Codex", "soru", None, 1))

    def test_surec(self):
        p = k._calistir(threading.Event(), time.monotonic() + 4,
                         [sys.executable, "-c", "import time; time.sleep(.35); print(input())"], b"test\n")
        self.assertEqual(b"test", p.stdout.strip())
        iptal = threading.Event()
        threading.Timer(.15, iptal.set).start()
        bas = time.monotonic()
        with self.assertRaises(subprocess.TimeoutExpired):
            k._calistir(iptal, bas + 4, [sys.executable, "-c", "import time; time.sleep(3)"], b"")
        self.assertLess(time.monotonic() - bas, 2)


if __name__ == "__main__":
    unittest.main()
