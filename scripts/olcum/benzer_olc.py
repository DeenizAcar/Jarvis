"""Sesi benzeyen komut tanımanın doğruluğu (router/benzer.py), yan etkisiz, birkaç sn. `server/` içinden:  .venv/Scripts/python -X utf8 ../scripts/olcum/benzer_olc.py"""
import pathlib, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import harness as H  # noqa: E402,F401
from jarvis.router import benzer as B, intents as I  # noqa: E402

D = pathlib.Path(__file__).parent
say, sure = {}, []


def yerelde(m):
    return I._plan(m, lambda ad: True)


for s in (D / "benzer_set.txt").read_text("utf-8").splitlines():
    if not s.strip() or s[0] == "#":
        continue
    k, m, d = s.split("|")
    t = time.perf_counter(); r = B.bul(m); sure.append((time.perf_counter() - t) * 1000)
    zaten = yerelde(m)
    if d == "-":
        son = "zaten kalıpta" if zaten else "YANLIŞ" if r and r[1] else "soru" if r else "ok"
    elif d == "?":
        son = "belirsiz"
    else:
        ayni = r and B._is(r[0]) == B._is(I._simplify(I.normalize(d))[0])
        son = "zaten kalıpta" if zaten else "yapar" if ayni and r[1] else "sorar" if ayni else "BAŞKA İŞ" if r and r[1] else "yanlış soru" if r else "Claude'a"
    say.setdefault("olumsuz" if d == "-" else "gerçek" if k == "G" else "uydurma", {}).setdefault(son, []).append(m)
    if "-a" in sys.argv or son in ("YANLIŞ", "BAŞKA İŞ", "yanlış soru", "soru"):
        print(f"{son:14}| {m} | {d} | {r} | {zaten}")
# Uzun derlemdeki komut olmayanlar da aday olmamalı
n = y = q = 0
for s in (D / "corpus.txt").read_text("utf-8").splitlines() + (D / "yaris/set.txt").read_text("utf-8").splitlines():
    if s.startswith("-|"):
        m = s.split("|")[1]; r = B.bul(m)
        if not yerelde(m):
            n += 1; y += bool(r and r[1]); q += bool(r and not r[1])
            if r: print("derlem", "YANLIŞ" if r[1] else "soru", "|", m, "|", r)
for k, v in say.items():
    print(k, {a: len(b) for a, b in v.items()})
print(f"derlem olumsuz: {n}, yanlış iş {y}, soru {q}   süre ortanca {sorted(sure)[len(sure)//2]:.0f} ms, en çok {max(sure):.0f} ms   aday {len(B._hazir())}")
