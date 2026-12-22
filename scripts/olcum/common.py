import os, sys, time, statistics, tempfile, shutil, sqlite3
from pathlib import Path
SERVER = Path(r"C:\GitHub\Jarvis\server")
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.dont_write_bytecode = True
TMP = Path(tempfile.mkdtemp(prefix="jperf-"))
os.environ["JARVIS_DATA_DIR"] = str(TMP)
_src = SERVER / "data" / "jarvis.db"
if _src.exists():
    a = sqlite3.connect(f"file:{_src.as_posix()}?mode=ro", uri=True); b = sqlite3.connect(TMP / "jarvis.db")
    a.backup(b); a.close(); b.close()
sys.path.insert(0, str(SERVER))
sys.stdout.reconfigure(encoding="utf-8")

def bench(name, fn, n=200, warm=1, setup=None):
    for _ in range(warm):
        setup and setup(); fn()
    xs = []
    for _ in range(n):
        setup and setup()
        t = time.perf_counter(); fn(); xs.append((time.perf_counter() - t) * 1000)
    xs.sort()
    med = statistics.median(xs); p95 = xs[min(len(xs) - 1, int(len(xs) * .95))]
    print(f"{name:58} med {med:9.3f} ms  p95 {p95:9.3f} ms  n={n}")
    return med

import atexit
atexit.register(lambda: shutil.rmtree(TMP, ignore_errors=True))
