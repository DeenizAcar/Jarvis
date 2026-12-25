"""Set cümlelerini bir modele sorar, sonuc/<ad>.json yazar (kaldığı yerden sürer). server/ içinden:
   uv run --no-sync python ../scripts/olcum/yaris/sor.py gemini-3.5-flash-lite | claude
Gemini: komut listesinden seçer. claude[-parça]: gerçek sohbet yolu (talimat + `isler`), sırayla; "claude-1 2 1" = her 2 cümleden 1.si."""
import json, os, pathlib, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
os.environ["JARVIS_DATA_DIR"], os.environ["JARVIS_NO_SCHEDULER"] = tempfile.mkdtemp(), "1"
bu = pathlib.Path(__file__).parent
sys.path[:0] = [os.getcwd(), str(bu)]
sys.stdout.reconfigure(encoding="utf-8")
from komutlar import K
ad = sys.argv[1]
(bu / "sonuc").mkdir(exist_ok=True)
dosya = bu / "sonuc" / f"{ad}.json"
d = json.loads(dosya.read_text("utf-8")) if dosya.exists() else {}
SET = [s.rsplit("|", 1)[1] for s in (bu / "set.txt").read_text("utf-8").splitlines() if s.strip() and s[0] != "#"]
SEMA = {"type": "OBJECT", "properties": {"k": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
    "ad": {"type": "STRING", "enum": list(K)}, "a": {"type": "STRING"}, "n": {"type": "INTEGER"}}, "required": ["ad"]}}}, "required": ["k"]}
SISTEM = ("Türkçe sesli asistanın komut seçicisisin. Söz ses tanımadan gelir, yazım hatası olabilir. İstenen işleri sırayla listeden seç (genelde bir tane). "
          "a: yalnız ad ya da arama metni, ek ve tırnak olmadan. n: sayı. Yalnız ŞİMDİ yapılması istenen iş komuttur; emin değilsen, soru, anlatı ya da 'yapma' ise sohbet seç.\n\n"
          + "\n".join(f"{k}: {v[0]}" for k, v in K.items()))
kilit = threading.Lock()

def yaz(c, v):
    with kilit:
        d[c] = v
        dosya.write_text(json.dumps(d, ensure_ascii=False, indent=0), "utf-8")

def gemini(c):
    from jarvis.agent import gemini as g
    govde = {"systemInstruction": {"parts": [{"text": SISTEM}]}, "contents": [{"role": "user", "parts": [{"text": c}]}],
             "generationConfig": {"responseMimeType": "application/json", "responseSchema": SEMA, "temperature": 0}}
    for i in range(4):
        t = time.perf_counter()
        try:
            r = g._bir(ad, govde, g.api_key(), 15)
            return yaz(c, {"k": r["k"][:3], "sn": round(time.perf_counter() - t, 2)})
        except g.QuotaError as e:
            print("kota", str(e)[:200]); time.sleep(15)
        except Exception as e:  # noqa: BLE001
            print(type(e).__name__, str(e)[:160]); time.sleep(2)

kalan = [c for c in dict.fromkeys(SET) if c not in d]
if len(sys.argv) > 2:  # örnek: her N cümleden biri
    kalan = [c for c in SET[int(sys.argv[3]) if len(sys.argv) > 3 else 0::int(sys.argv[2])] if c not in d]
t0 = time.time()
if ad.startswith("claude"):
    from jarvis.brain.claude_bridge import kopru
    b, sid = kopru(), None
    for i, c in enumerate(kalan):
        t = time.perf_counter()
        r = b.ask_sync(c, sid)
        if not r.ok:
            print("claude", r.error); break
        sid = r.session_id if (i + 1) % 20 else None
        yaz(c, {"isler": r.isler or [], "task": r.computer_task, "speak": r.speak[:80], "sn": round(time.perf_counter() - t, 2)})
else:
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(gemini, kalan))
print(ad, len(d), "/", len(set(SET)), round(time.time() - t0), "sn")
os._exit(0)
