import os, sys, tempfile, pathlib, subprocess, urllib.request
os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.path.insert(0, os.getcwd())
sys.stdout.reconfigure(encoding="utf-8")
from jarvis.agent import apps, core as agent
# Gerçek Başlat menüsü listesi (salt okuma): test koruması (@real_effect) _scan'i kapattığı için burada doldurulur
import json as _json, subprocess as _sp
from jarvis.router.intents import normalize as _norm
_raw = _sp.run(["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | ConvertTo-Json -Compress"],
               capture_output=True, timeout=40).stdout
apps._cache["apps"] = {_norm(a["Name"]): a["AppID"] for a in _json.loads(_raw.decode("utf-8", "replace"))}
from jarvis.modules import pc, spotify, topics, youtube, school, commands, smartthings, briefing, social, production, publish, selfcheck
from jarvis.router import intents, pending
def _boom(*a, **k): raise RuntimeError("SIDE EFFECT BLOCKED %r" % (a[:1],))
subprocess.run = subprocess.Popen = _boom
os.startfile = _boom
urllib.request.urlopen = _boom
apps._cache["at"] += 10**6
calls = []
pc.power = lambda a: calls.append(("power", a)) or True
pc.open_url = lambda u, monitor=None: calls.append(("url", u)) or True
pc.youtube_search = lambda q: calls.append(("yt", q)) or True
pc.media_key = lambda n, times=1: calls.append(("key", n, times))
muted = [False]
pc.is_muted = lambda: muted[0]
pc.set_mute = lambda on: (muted.__setitem__(0, on), calls.append(("mute", on)))[0] or True
pc.run_mode_async = lambda n: calls.append(("mode", n))
pc.cancel_shutdown = lambda: calls.append(("cancel",)) or False
pc.monitor_off = lambda: calls.append(("monitor_off",)) or True
youtube.connected = lambda: []
social.connected = lambda: False
topics.todays = lambda today=None: ["Süt neden kesilir?", "Deniz neden tuzludur?", "Köpek neden ulur?"]
topics.desktop = lambda: pathlib.Path(tempfile.mkdtemp())
school.open_on_pc = lambda urls, limit=6: calls.append(("open_homework", len(urls))) or len(urls)
briefing.build = lambda kind: ("özet", "özet")
production.on_approved = lambda: "x"
production.run_due = lambda: (calls.append(("produce",)) or True, "üretim")
production.retry_failed = lambda: 0
production.status_text = lambda: ("d", "d")
publish.status_text = lambda: ("d", "d")
publish.cancel = lambda job_id=None: (calls.append(("publish_cancel",)) or (True, "iptal"))
publish.retry_failed = lambda: 0
publish.pending = lambda: []
selfcheck.report = lambda: ("iyi", "iyi")
R = spotify.Result
spotify.configured = lambda: True
spotify.play = lambda q, where=None, playlist_only=False: calls.append(("play", q, where, playlist_only)) or R(True, "çal")
spotify.pause = lambda: calls.append(("pause",)) or R(True, "dur")
spotify.resume = lambda where=None: calls.append(("resume",)) or R(True, "devam")
spotify.skip = lambda previous=False: calls.append(("skip", previous)) or R(True, "geç")
spotify.volume = lambda percent=None, delta=0: calls.append(("vol", percent, delta)) or R(True, "ses")
spotify.shuffle = lambda on: calls.append(("shuffle", on)) or R(True, "kar")
spotify.now_playing = lambda: calls.append(("now",)) or R(True, "np")
spotify.transfer = lambda w: calls.append(("transfer", w)) or R(True, "akt")
WINS = {"google chrome": 3, "spotify": 1, "discord": 1, "not defteri": 1}
def _r(s): return apps.resolve(s)
apps.open_app = lambda s, focus=True: (r := _r(s)) and (calls.append(("app", r[0])) or apps.Acilis(r[0]))
apps.count_windows = lambda s: (r := _r(s)) and r[0] in WINS and (r[0], WINS[r[0]]) or None
apps.close_app = lambda s: (r := _r(s)) and r[0] in WINS and (calls.append(("close", r[0])) or apps.Kapanis(r[0], WINS[r[0]])) or None
running = {"on": False, "confirm": None, "notes": []}
agent.start = lambda task, from_phone=False, teach=False: calls.append(("teach" if teach else "agent", task)) or "Başlıyorum."
agent.running = lambda: running["on"] or None
agent.stop = lambda: bool(running["on"]) and (calls.append(("agent_stop",)) or True)
agent.pending_confirm = lambda: running["confirm"]
def _ans(i, yes):
    calls.append(("agent_confirm", yes)); running["confirm"] = None; return "ok"
agent.answer_confirm = _ans
agent.add_note = lambda t: bool(running["on"]) and (calls.append(("note", t)) or True)
agent.last = lambda: None
light = {"lv": 50}
smartthings.level = lambda: light["lv"]
smartthings.set_level = lambda p: calls.append(("light", p)) or light.update(lv=p) or True
commands.open_shell = lambda t: calls.append(("shell", t)) or True
commands.steam_games = lambda: {"hollow knight silksong": ("Hollow Knight: Silksong", "1030300"),
                                "balatro": ("Balatro", "2379780"), "the alters": ("The Alters", "1601570")}
commands.launch_game = lambda appid: calls.append(("game", appid)) or True
commands.screenshot = lambda: calls.append(("shot",)) or pathlib.Path("x.png")
commands.show_desktop = lambda: calls.append(("desktop",))
import datetime as _dt
commands.add_timer = lambda sec, text, from_phone=False: calls.append(("timer", sec, text)) or _dt.datetime.now()
commands.cancel_timers = lambda: calls.append(("cancel_timers",)) or 1
commands.add_command = lambda at, komut, from_phone=False, onayli=False: calls.append(("ileri", komut))
commands.timers = lambda: []
commands.weather = lambda day=0: calls.append(("weather", day)) or "Hava güzel."
commands.monitor_key = lambda w: ("ana" if w in ("ana", "ön", "birinci", "1", "önümdeki", "öndeki") else
                                  "diğer" if w in ("diğer", "öbür", "öteki") else "yan")
commands.place = lambda a, m: calls.append(("place", a, m)) or (a.capitalize(), m)
commands.bring_existing = lambda s: next((apps.Acilis(r[0]) for r in [_r(s)] if r and r[0] in WINS), None)

def reset():
    calls.clear(); muted[0] = False; light["lv"] = 50
    running.update(on=False, confirm=None, notes=[])
    pending.clear()
    from jarvis.storage.db import kv_set
    for k in (topics.SHOWN_KEY, topics.APPROVED_KEY):
        kv_set(k, None)
# no network at all (first run showed school.learn_snapshot() would really log in to IEULearn on an empty temp DB)
import socket
from jarvis.modules import posta as _posta  # noqa: E402
_posta.get_secret = lambda k: None  # 25 Ara: Gmail bağlanınca testler gerçek hesaba girmeye kalktı
socket.socket.connect = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("NETWORK BLOCKED"))
socket.socket.connect_ex = socket.socket.connect
school.learn_snapshot = lambda max_age_min=30: None
school.calendar_deadlines = lambda: []
pc.cancel_shutdown = lambda: False
WINS["whatsapp"] = 1
