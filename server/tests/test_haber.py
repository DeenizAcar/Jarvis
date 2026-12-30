"""Gerçek ekran, bildirim, ağ ve ses yok. python tests/test_haber.py"""
import base64
from email.utils import formatdate
import os
import tempfile
import time
import unittest
from unittest.mock import patch

os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"

import av
from jarvis.modules import haber as h, kamera
from jarvis.router.intents import route
from jarvis.voice import wake


def rss(url):
    if url == "https://im.haberturk.com/a.jpg":
        return kamera.jpeg(av.VideoFrame(40, 40, "rgb24"))
    host = h.urlsplit(url).hostname
    headlines = ["Galatasaray final maçını kazandı", "İzmir'de üretim %18 arttı",
                 "Kıyıda yağmur", "Orman yürüyüşü", "Yeni vapur hattı", "Altıncı kart"]
    if host == "www.ntv.com.tr":
        headlines = ["Galatasaray final maçını kazandı!"]
    if host == "www.trthaber.com":
        headlines = ["Final maçını Galatasaray kazandı"]
    return ("<rss><channel>" + "".join(
        f'<item><title>{title}</title><description><![CDATA[<b>Örnek</b> haber. İkinci cümle.]]></description>'
        f'<link>https://{host}/{i}</link><pubDate>{formatdate(time.time()-i*60)}</pubDate>'
        '<enclosure url="https://im.haberturk.com/a.jpg"/></item>'
        for i, title in enumerate(headlines)) + "</channel></rss>").encode()


class Haber(unittest.TestCase):
    def setUp(self):
        h.dur()
        h._phone.clear()
        self.fetch = self.enterContext(patch.object(h, "indir", side_effect=rss))

    def test_akisi(self):
        r = route("Jarvis, aydınlat beni!")
        self.assertIn("Galatasaray", r.speak)
        self.assertEqual(r.display.count("https://"), 5)
        first = h.sahne()
        self.assertIn("3 kaynak", first["source"])
        self.assertEqual(first["summary"], "Örnek haber.")
        self.assertTrue(h.kare(first["id"]).startswith(b"\xff\xd8"))
        route("sonraki")
        self.assertEqual(h.sahne()["number"], "%18")
        self.assertIn("Tek kaynak", h.sahne()["source"])
        self.assertFalse(h.kare(first["id"]))
        h.islem("auto", first["id"])
        self.assertEqual(h.sahne()["index"], 1)
        self.assertTrue(wake.addressed("geri")[0])
        route("geri")
        with patch("jarvis.modules.pc.open_url", return_value=True) as op:
            route("bunu aç")
            op.assert_called_once_with("https://www.trthaber.com/0")
        route("dur")
        self.assertIsNone(h.sahne())

    def test_konu(self):
        route("Galatasaray haberleri")
        self.assertFalse(h.sahne()["more"])
        self.assertTrue(any("spor" in c.args[0] for c in self.fetch.call_args_list))
        route("ekonomi haberleri")
        self.assertTrue(any("ekonomi" in c.args[0] for c in self.fetch.call_args_list))

    def test_yayin(self):
        atom = b'<feed xmlns="urn:atom"><entry><title>Test</title><link href="https://www.ntv.com.tr/a"/><updated>2026-12-30T10:00:00Z</updated></entry></feed>'
        ts = h.datetime.fromisoformat("2026-12-30T10:00:00Z").timestamp()
        self.assertEqual(len(h.oku(atom, "NTV", "", ts)), 1)
        self.assertFalse(h.oku(atom, "NTV", "", ts + 200000))
        self.assertFalse(h.oku(atom.replace(b"www.ntv.com.tr", b"127.0.0.1"), "NTV", "", ts))
        self.assertFalse(h.oku(b"<!DOCTYPE test>" + atom, "NTV", "", ts))
        self.assertFalse(h.resim("https://im.haberturk.com@127.0.0.1/a"))
        self.fetch.assert_not_called()
        self.fetch.side_effect = OSError()
        self.assertIn("ulaşamadım", route("gündemde ne var").speak)

    def test_iki_hud(self):
        route("haberler")
        mid = h.sahne()["id"]
        with h.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: h.ilerle("auto", mid), range(2)))
        self.assertEqual(sum(changed for _, _, changed in results), 1)
        self.assertEqual(h.sahne()["index"], 1)

    def test_yuklenirken_dur(self):
        cards = h.topla("")
        def gecikme(_):
            route("dur")
            return cards
        with patch.object(h, "topla", side_effect=gecikme):
            route("haberler")
        self.assertFalse(h.suruyor())

    def test_telefon(self):
        with h.session() as s:
            d = h.Device(name="Sahte", token_hash="test", fcm_token="sahte")
            s.add(d)
            s.commit()
            did = d.id
        with patch.object(h, "bildir", return_value=True) as push, patch.object(h, "yakala", return_value=(b"png", "")) as shot:
            route("gündemde ne var")
            route("bunu telefona gönder")
            mid = push.call_args.args[0]
            self.assertIsNone(h.telefon(mid, did+1))
            card = h.telefon(mid, did)
            self.assertIn("Galatasaray", card["title"])
            self.assertTrue(card["link"].startswith("https://"))
            self.assertIn("Örnek", card["summary"])
            self.assertEqual(base64.b64decode(card["image"]), h.kare(h.sahne()["id"]))
            route(h.EKRAN, from_model=True)
            route(h.EKRAN, phone=True)
            shot.assert_not_called()
            route(h.EKRAN)
            shot.assert_called_once()
            shot.return_value = (None, "Hassas pencere")
            self.assertEqual(route(h.EKRAN).speak, "Hassas pencere")
            self.assertEqual(push.call_count, 2)
            mid = push.call_args.args[0]
            self.assertEqual(base64.b64decode(h.telefon(mid, did)["image"]), b"png")
            with patch.object(h.time, "monotonic", return_value=time.monotonic()+901):
                self.assertIsNone(h.telefon(mid, did))

    def test_acilis(self):
        route("haberler")
        h.kv_set("haber_hava", h.json.dumps([time.time(), "İzmir 14°"]))
        self.fetch.reset_mock()
        from jarvis.modules import calendar
        from types import SimpleNamespace
        event = SimpleNamespace(all_day=True, title="Örnek ders", location="")
        with patch.object(calendar, "snapshot", return_value={"synced_at": h.datetime.now().isoformat()}), \
                patch.object(calendar, "events_on", return_value=[event]):
            h.sabah()
        self.assertIn("Örnek ders", h.sahne()["summary"])
        self.fetch.assert_not_called()
        self.assertEqual(len(h.sahne()["morning"].splitlines()), 3)
        self.assertIn("14°", h.sahne()["summary"])
        with patch.object(h.time, "monotonic", return_value=time.monotonic()+17):
            self.assertIsNone(h.sahne())


if __name__ == "__main__":
    unittest.main()
