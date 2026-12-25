"""Aynı cümleler, aynı ölçü: yönlendirici tek başına ve modellerin cevap dosyaları (sonuc/*.json). server/ içinden:
   uv run --no-sync python ../scripts/olcum/yaris/puanla.py [kontrol]      Yan etki yok (harness sahteleri)."""
import json, pathlib, re, statistics as st, sys, time
bu = pathlib.Path(__file__).parent
sys.path[:0] = [str(bu), str(bu.parent)]
import harness as H
from jarvis.modules import ultron
from komutlar import K

def yap(cumleler):
    """Cümleleri yönlendiriciye verir → "niyet [çağrılar]" ya da "-"."""
    H.reset()
    H.WINS.pop("whatsapp", None)
    ultron.gec(False)  # "ultron, …" cümlesi sonrakileri onaysız yapmasın
    n = []
    for c in cumleler:
        try:
            r = H.intents.route(c)
        except Exception as e:  # noqa: BLE001
            return f"HATA {e!r}"[:120]
        if r:
            n.append(r.intent)
    return f"{'+'.join(n)} {H.calls}" if n or H.calls else "-"

def isle(isler):
    from jarvis.router import liste
    H.reset()
    H.WINS.pop("whatsapp", None)
    ultron.gec(False)  # "ultron, …" cümlesi sonrakileri onaysız yapmasın
    try:
        r = liste.yap(isler)
    except Exception as e:  # noqa: BLE001
        return f"HATA {e!r}"[:120]
    return f"{r.intent} {H.calls}" if r else "-"

def cumle(k):
    kalip = K[k["ad"]][1]
    return kalip and kalip.format(a=str(k.get("a") or "").strip(), n=k.get("n") or 20)

SET = [s.rsplit("|", 1) for s in (bu / "set.txt").read_text("utf-8").splitlines() if s.strip() and s[0] != "#"]
def dogru(bek, sonuc):
    return sonuc == "-" if bek == "-" else re.search(bek, sonuc) is not None

if __name__ == "__main__":
    if "kontrol" in sys.argv:
        for ad, (_, c) in K.items():
            if c:
                a = {"muzik_cal": "duman", "oyun_ac": "balatro", "site_ac": "gmail", "klasor_ac": "indirilenler", "takvim_sil": "dişçi", "ekran_gorevi": "painti aç ve daire çiz",
                     "hatirlat": "fırına bakmamı"}.get(ad, "discord")
                print(f"{ad:22}", yap([c.format(a=a, n=30)])[:130])
        sys.exit()
    def rapor(ad, sonuclar, sure=None):
        poz = [(b, c, s) for (b, c), s in zip(SET, sonuclar) if b != "-"]
        neg = [(b, c, s) for (b, c), s in zip(SET, sonuclar) if b == "-"]
        p, n = sum(dogru(b, s) for b, _, s in poz), sum(dogru(b, s) for b, _, s in neg)
        yanlis = sum(s != "-" and not dogru(b, s) for b, _, s in poz + neg)
        print(f"\n### {ad}: komut {p}/{len(poz)}, komut değil {n}/{len(neg)}, YANLIŞ İŞ {yanlis}"
              + (f", süre orta {st.median(sure):.2f} sn, %90 {sorted(sure)[int(len(sure) * .9)]:.2f}, en uzun {max(sure):.2f}" if sure else ""))
        for b, c, s in poz + neg:
            if not dogru(b, s):
                print(f"   {c}  →  {s[:110]}")
    t = time.perf_counter()
    r = [yap([c]) for _, c in SET]
    rapor("Yönlendirici (kalıplar)", r, None)
    print(f"   (cümle başı {(time.perf_counter() - t) / len(SET) * 1000:.1f} ms)")
    for f in sorted((bu / "sonuc").glob("*.json")):
        d = json.loads(f.read_text("utf-8"))
        tam, SET[:] = list(SET), [x for x in SET if x[1] in d]  # eksik cevaplıysa yalnız cevaplanan cümlelerde kıyasla
        r2 = [y for x, y in zip(tam, r) if x[1] in d]
        print(f"\n===== {f.stem}: {len(SET)}/{len(tam)} cümle; aynı cümlelerde kalıplar {sum(dogru(b, s) for (b, _), s in zip(SET, r2))}")
        m = ["ajan [('agent', 'x')]" if any(k["ad"] == "ekran_gorevi" for k in d[c].get("k", [])) else yap([x for x in map(cumle, d[c]["k"]) if x]) if "k" in d[c] else isle(d[c]["isler"]) if d[c].get("isler") else yap([d[c]["run"]]) if d[c].get("run") else "agent [('agent', 'x')]" if d[c].get("task") else "-" for _, c in SET]
        rapor(f.stem, m, [d[c]["sn"] for _, c in SET])
        rapor(f"kalıp önce, uymazsa {f.stem}", [a if a != "-" else b for a, b in zip(r2, m)])
        SET[:] = tam
