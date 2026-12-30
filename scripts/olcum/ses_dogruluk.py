"""Ses → yazı → komut doğruluğu. `server/` içinden:  .venv/Scripts/python -X utf8 ../scripts/olcum/ses_dogruluk.py [deniz] [sentez]
deniz: `data/deneme` kayıtları. Doğruları `data/deneme/dogru.json`da ({"dosya": "denen söz"}, git'e girmez); eksikse listeler. Yalnız Deniz isteyince.
sentez: (~2 dk) komutlar edge-tts ile okunur, bozulur (gürültü, boğuk, hızlı), Whisper'dan geçer. Eski (yalnız kalıp) ve yeni (+ benzer.py) yan yana. Hiçbir şey çalınmaz."""
import asyncio, io, json, os, pathlib, sys, tempfile, time
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import socket; _baglan = socket.socket.connect, socket.socket.connect_ex  # noqa: E401,E702
import harness as H  # noqa: E402,F401
from jarvis.router import benzer as B, intents as I  # noqa: E402
from jarvis.voice import stt  # noqa: E402

KOK = pathlib.Path(__file__).resolve().parents[2] / "server" / "data" / "deneme"
OLUMSUZ = ["bu kız çok güzel", "kız kardeşim aradı", "ışığı kapattım zaten", "kapıyı kapat", "fırını kapat", "çayı koydun mu", "yarın sınavım var", "saat kaçta geleceksin", "ekmek aldın mı",
           "sonraki hafta geliyorum", "sesin çok güzel", "müziği çok sevdim", "videoyu izledin mi", "yukarı çık biraz", "bir tane çay ver", "ne çalışıyorsun", "şarkıyı kim söylüyor",
           "suyu kapatır mısın anne", "televizyonu kapat", "perdeyi aç", "hava attı bana", "geri dönecek misin", "ışığı kapatma", "ekmeği kes"]


def kelime_hatasi(a: str, b: str) -> tuple[int, int]:
    a, b = I.normalize(a).split(), I.normalize(b).split()
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        o, d[0] = d[0], i
        for j, y in enumerate(b, 1):
            o, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, o + (x != y))
    return d[-1], len(b)


def is_(m: str):
    m = B._temiz(m)
    ad = I._plan(m, lambda a: a not in ("ajan", "ajan_ek", "zamanli_iptal"))
    return ad and (ad, *B._is(m)[1:])


def deniz() -> None:
    f = KOK / "dogru.json"
    dogru = json.loads(f.read_text("utf-8")) if f.exists() else {}
    h = n = tam = 0
    for w in sorted(KOK.glob("*.wav")):
        t = stt.transcribe(w.read_bytes(), False).text
        if w.name not in dogru:
            print("ETİKETSİZ", w.name, "|", t); continue
        a, b = kelime_hatasi(t, dogru[w.name]); h += a; n += b; tam += not a
        if a:
            r = B.bul(t)
            print(f"  {w.name[16:19]} | {t} | {dogru[w.name]} | iş: eski {'doğru' if is_(t) and is_(t) == is_(dogru[w.name]) else '-'} / yeni {r}")
    print(f"Deniz'in sesi: {tam}/{len(dogru)} söz kusursuz, kelime hatası %{100 * h / max(1, n):.1f} ({h}/{n})")


async def _oku(soz: str, ses: str) -> bytes:
    import edge_tts

    b = io.BytesIO()
    async for p in edge_tts.Communicate(soz, ses).stream():
        if p["type"] == "audio":
            b.write(p["data"])
    return b.getvalue()


def _sesler(sozler: list[str], kay: int = 0) -> dict:
    """Okunanlar geçici klasörde durur, ikinci çalıştırma beklemez."""
    import hashlib

    socket.socket.connect, socket.socket.connect_ex = _baglan
    d = pathlib.Path(tempfile.gettempdir()) / "jarvis-olcum-ses"; d.mkdir(exist_ok=True)

    async def hep():
        s = asyncio.Semaphore(8)

        async def bir(soz, ses):
            p = d / (hashlib.md5(f"{ses}{soz}".encode()).hexdigest() + ".mp3")
            async with s:
                if not p.exists():
                    p.write_bytes(await _oku(soz, ses))
            return (soz, ses), p
        return dict(await asyncio.gather(*(bir(a, b) for i, a in enumerate(sozler) for b in ("tr-TR-AhmetNeural", "tr-TR-EmelNeural")[(i + kay) % 2:][:1])))
    return asyncio.run(hep())


def _boz(x, tur: str, rng):
    import numpy as np

    r = float(np.sqrt((x ** 2).mean()))
    if tur == "hızlı":
        x = np.interp(np.arange(0, len(x), 1.3), np.arange(len(x)), x)
        return x + rng.standard_normal(len(x)) * r * 0.25
    return np.convolve(x, np.ones(5) / 5, "same") + rng.standard_normal(len(x)) * r * 0.4  # boğuk ve gürültülü


def sentez() -> None:
    import numpy as np
    from faster_whisper.audio import decode_audio
    from jarvis.voice.kulak import _wav

    komut = [c.replace("{n}", "yirmi") for c in B._hazir()]
    ses, rng = _sesler(komut + OLUMSUZ), np.random.default_rng(7)
    say = {k: dict(tam=0, eski=0, yeni=0, soru=0, yanlis=0, eski_yanlis=0, n=0) for k in ("komut", "olumsuz")}
    for (soz, s), p in ses.items():
        x = decode_audio(str(p), sampling_rate=16000)
        for tur in ("gürültülü", "hızlı"):
            y = _boz(x, tur, rng).astype("float32"); y /= max(1.0, float(np.abs(y).max()))
            t = stt.transcribe(_wav(y), False)
            k = say["komut" if soz in komut else "olumsuz"]; k["n"] += 1
            k["tam"] += not kelime_hatasi(t.text, soz)[0]
            if t.unsure or not t.text:
                continue
            e, r, d = is_(t.text), B.bul(t.text), is_(soz)
            yeni = e or r and r[1] and is_(r[0])
            if soz in komut:
                k["eski"] += e == d; k["yeni"] += yeni == d; k["soru"] += bool(not e and r and not r[1] and is_(r[0]) == d)
                k["eski_yanlis"] += bool(e and e != d); k["yanlis"] += bool(yeni and yeni != d)
            else:
                k["eski_yanlis"] += bool(e); k["yanlis"] += bool(yeni); k["soru"] += bool(not e and r and not r[1])
            if not e and r or yeni and yeni != d:
                print(f"  {'+' if yeni == d and d else 'X' if yeni else '?'} {soz} | {t.text} | {r} | kalıp {e}")
    for a, k in say.items():
        print(a, k)


if __name__ == "__main__":
    if ct := os.environ.get("OLC_CT"):  # hesap türünü karşılaştırmak için: float16 | int8_float16
        ayar = stt.load_config()
        ayar.voice.stt_compute = ct
        stt.load_config = lambda: ayar
    t0 = time.time()
    for ad in sys.argv[1:] or ["deniz"]:
        {"deniz": deniz, "sentez": sentez}[ad]()
    print(f"{time.time() - t0:.0f} sn")
