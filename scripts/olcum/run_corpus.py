"""Router corpus runner. Usage (from C:/GitHub/Jarvis/server):
   PYTHONIOENCODING=utf-8 uv run --no-sync python <this file>
Mocks come from harness.py; no real side effects."""
import sys, time, pathlib, collections
here = pathlib.Path(__file__).parent
sys.path.insert(0, str(here))
import harness as H

res = collections.defaultdict(list)
slow = []
n = neg = 0
for line in (here / "corpus.txt").read_text("utf-8").splitlines():
    if not line.strip() or line.startswith("#"):
        continue
    parts = line.split("|")
    exp, text = parts[0], parts[1]
    want = parts[2] if len(parts) > 2 else ""
    n += 1
    neg += exp == "-"
    H.reset()
    t0 = time.perf_counter()
    try:
        r = H.intents.route(text)
    except Exception as e:
        res["EXC"].append((text, repr(e)))
        continue
    ms = (time.perf_counter() - t0) * 1000
    if ms > 20:
        slow.append((round(ms), text))
    got = r.intent if r else "-"
    c = repr(H.calls)
    if exp == "-":
        kind = "ok" if r is None and not H.calls else "WRONG"
    elif r is None:
        kind = "MISSED"
    elif (got in exp.split(",") or got.replace("_onay", "") == exp) and (not want or want in c):
        kind = "ok"
    else:
        kind = "WRONG"
    res[kind].append((text, exp, got, c, (r.speak[:70] if r else "")))
print(f"total {n} negatives {neg}")
for k in ("ok", "WRONG", "MISSED", "EXC"):
    print(k, len(res[k]))
pos_ok = sum(1 for x in res["ok"] if x[1] != "-")
print(f"positive ok {pos_ok}/{n-neg}; negative ok {len(res['ok'])-pos_ok}/{neg}")
for k in ("WRONG", "MISSED", "EXC"):
    print(f"\n== {k}")
    for x in res[k]:
        print(" | ".join(str(v) for v in x))
print("\nslow(>20ms):", slow)
