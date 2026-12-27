"""Gecikmeli komut testi ("5 dakika sonra ışığı kapat"). Işık, güç, uygulama, ses, bildirim sahte.

    uv run python tests/test_zamanli.py
"""
import json, os, sys, tempfile, time
from datetime import datetime, timedelta

os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

from jarvis.agent import apps, core as agent  # noqa: E402
from jarvis.modules import aliskanlik, commands, pc, smartthings, spotify, ultron  # noqa: E402
from jarvis.notify import outbox  # noqa: E402
from jarvis.router import intents, pending, zamanli  # noqa: E402
from jarvis.storage import db  # noqa: E402

bad, calls = 0, []


def check(ad, ok, bilgi=""):
    global bad
    bad += not ok
    print("OK  " if ok else "FAIL", ad, "" if ok else bilgi)


KNOWN = {"chrome": "google chrome", "discord": "discord", "spotify": "spotify", "not defteri": "not defteri"}
apps.resolve = lambda s: next(((v, "id") for c in apps._candidates(s) if (v := KNOWN.get(c))), None)
apps.open_app = lambda s: (r := apps.resolve(s)) and (calls.append(("app", r[0])) or apps.Acilis(r[0]))
apps.close_app = lambda s: (r := apps.resolve(s)) and (calls.append(("close", r[0])) or apps.Kapanis(r[0], 1))
apps.count_windows = lambda s: (r := apps.resolve(s)) and (r[0], 3 if r[0] == "google chrome" else 1)
agent.start = lambda *a, **k: calls.append(("agent",)) or "Başlıyorum."
agent.running = lambda: False
agent.pending_confirm = lambda: None
commands.steam_games = lambda: {"balatro": ("Balatro", "1")}
commands.launch_game = lambda i: calls.append(("game", i)) or True
commands.monitor_key = lambda w: "yan"
commands.place = lambda a, m: calls.append(("place", a)) or (a, m)
commands.bring_existing = lambda s: None
smartthings.level = lambda: 50
smartthings.set_level = lambda p: calls.append(("light", p)) or True
pc.power = lambda a: calls.append(("power", a)) or True
pc.cancel_shutdown = lambda: False
pc.user_away = lambda *a: False
pc.open_url = lambda u, monitor=None: calls.append(("url", u)) or True
R = spotify.Result
spotify.configured = lambda: True
spotify.play = lambda q, where=None, playlist_only=False: calls.append(("play", q)) or R(True, "çal")
spotify.pause = lambda: calls.append(("pause",)) or R(True, "dur")
soylenen, bildirim = [], []
aliskanlik._mesgul = lambda: False
aliskanlik._soyle = lambda m, s: soylenen.append(m)
outbox.push = lambda b, m, *a, **k: bildirim.append(m)

# 1) Ayrıştırma: hiçbir şey çalışmaz. 24 Aralık 2026 22:00
S = datetime(2026, 12, 24, 22, 0)
dk = lambda n: S + timedelta(minutes=n)  # noqa: E731
OLUR = {
    "5 dakika sonra ışığı kapat": [(dk(5), "ışığı kapat")],
    "Jarvis, beş dakika sonra ışığı kapatır mısın?": [(dk(5), "ışığı kapat")],
    "ışığı 5 dakika sonra kapat": [(dk(5), "ışığı kapat")],
    "ışığı kapat 5 dakika sonra": [(dk(5), "ışığı kapat")],
    "10 dakikaya ışığı yüzde 30 yap": [(dk(10), "ışığı yüzde 30 yap")],
    "yarım saat sonra bilgisayarı kapat": [(dk(30), "bilgisayarı kapat")],
    "1,5 saat sonra ışığı kapat": [(dk(90), "ışığı kapat")],
    "bir buçuk saat sonra ışığı kapat": [(dk(90), "ışığı kapat")],
    "1 saat 20 dakika sonra ışığı kapat": [(dk(80), "ışığı kapat")],
    "yirmi bir dakika sonra ışığı kapat": [(dk(21), "ışığı kapat")],
    "5 dakika sonra Discord'u aç": [(dk(5), "discordu aç")],
    "5 dakika sonra balatro oyna": [(dk(5), "balatro oyna")],
    "5 dakika sonra Tarkan çal": [(dk(5), "tarkan çal")],
    "5 dakika sonra müziği durdur": [(dk(5), "müziği durdur")],
    "10 dakika sonra film modu": [(dk(10), "film modu")],
    "10 saniye sonra yan monitöre Discord aç": [(S + timedelta(seconds=10), "yan monitöre discord aç")],
    "saat 11'de ışığı kapat": [(dk(60), "ışığı kapat")],
    "saat 23:30'da ışığı kapat": [(dk(90), "ışığı kapat")],
    "saat 8'de ışığı aç": [(dk(600), "ışığı aç")],
    "yarın sabah 8'de ışığı aç": [(dk(600), "ışığı aç")],
    "sabah 7 buçukta ışığı aç": [(dk(570), "ışığı aç")],
    "ışığı aç, 5 dakika sonra kapat": [(None, "ışığı aç"), (dk(5), "ışığı kapat")],
    "ışığı aç 5 dakika sonra kapat": [(None, "ışığı aç"), (dk(5), "ışığı kapat")],
    "ışığı yüzde 30 yap, 5 dakika sonra kapat": [(None, "ışığı yüzde 30 yap"), (dk(5), "ışığı kapat")],
    "5 dakika sonra ışığı kapat ve müziği durdur": [(dk(5), "ışığı kapat"), (dk(5), "müziği durdur")],
    "ışığı kapat ve 5 dakika sonra müziği durdur": [(None, "ışığı kapat"), (dk(5), "müziği durdur")],
    "5 dakika sonra ışığı kapat, 10 dakika sonra beni uyar": [(dk(5), "ışığı kapat"), (None, "10 dakika sonra beni uyar")],
}
for c, w in OLUR.items():
    p = zamanli.plan(c, S)
    check(c, p == w, p)
for c in ("10 dakika sonra beni uyar", "5 dakika sonra bana çayı hatırlat", "15 dakika sonra fırını kapatmamı hatırlat", "ışığı kapat",
          "5 dakika sonra annemi ara", "5 dakika sonra Emirhan'a mail gönder", "5 dakika sonra bir fıkra anlat", "akşam 8'de maç var mı",
          "5 dakika sonra bilgisayarı aç", "saat 8'de hava nasıl", "ışığı 5 dakika önce kapattım", "saat kaç",
          "her akşam 8'de ışığı kapat", "5 dakika sonra indirilenleri sil", "saat 9'da dersim var"):
    p = zamanli.plan(c, S)
    check("kurulmaz: " + c, p is None, p)
check("aralık dışı söylenir", isinstance(zamanli.plan("2 saniye sonra ışığı kapat", S), str) and isinstance(zamanli.plan("30 saat sonra ışığı kapat", S), str))
check("geçmiş saat söylenir", "geçti" in str(zamanli.plan("bugün akşam 8'de ışığı kapat", S)))


# 2) Kurma ve çalıştırma
def vakti_gelsin(gec=0.0):
    i = commands._timers[0]
    i["timer"].cancel()
    i["at"] = datetime.now() - timedelta(minutes=gec)
    commands._fire(i)


def temiz():
    commands.cancel_timers(); pending.clear(); calls.clear(); soylenen.clear(); bildirim.clear()


r = intents.route("5 dakika sonra ışığı kapat")
check("kurulur, hemen çalışmaz", r.intent == "gecikmeli" and "5 dakika sonra: ışığı kapat" in r.speak and not calls, r)
check("listede görünür", "ışığı kapat" in intents.route("zamanlayıcı").speak)
kayit = json.loads(db.kv_get("timers"))
check("diske yazılır", kayit[0]["komut"] == "ışığı kapat", kayit)
commands._timers[0]["timer"].cancel(); commands._timers.clear()
check("servis yeniden açılınca sürer", commands.restore_timers() == 1 and commands._timers[0]["komut"] == "ışığı kapat")
pending.ask("power", action="kapat")
vakti_gelsin()
check("vakti gelince çalışır ve söyler", calls == [("light", 0)] and len(soylenen) == 1 and not bildirim, (calls, soylenen))
check("bekleyen soruyu düşürmez", bool(pending.peek()))
temiz()
intents.route("5 saniye sonra ışığı kapat")
time.sleep(5.6)
check("gerçek süreyle çalışır", calls == [("light", 0)] and not commands.timers(), calls)
temiz()
intents.route("5 dakika sonra ışığı kapat", phone=True); vakti_gelsin()
check("telefondan kurulduysa sonuç telefona da gider", len(bildirim) == 1)
temiz()
intents.route("5 dakika sonra ışığı kapat"); vakti_gelsin(gec=30)
check("PC kapalıyken vakti geçen komut yapılmaz, söylenir", not calls and "yapmadım" in soylenen[0], (calls, soylenen))
temiz()
r = intents.route("yarım saat sonra bilgisayarı kapat")
check("kapatma kurulurken sorulur", not commands.timers() and "kurayım mı" in r.speak, r.speak)
intents.route("evet")
check("evet deyince kurulur", len(commands.timers()) == 1 and not calls, calls)
vakti_gelsin()
check("vakti gelince tekrar sormaz", calls == [("power", "kapat")] and not pending.peek(), calls)
temiz()
intents.route("yarım saat sonra bilgisayarı kapat"); intents.route("hayır"); intents.route("evet")
check("hayır deyince kurulmaz", not commands.timers() and not calls)
temiz()
intents.route("yarım saat sonra bilgisayarı kapat"); intents.route("saat kaç"); intents.route("evet")
check("araya cümle girince soru düşer", not commands.timers() and not calls)
temiz()
intents.route("5 dakika sonra bilgisayarı uyut", from_model=True)
check("Claude'un kurduğu güç komutu sorulur", not commands.timers() and pending.peek()["kind"] == "zamanli")
temiz()
ultron.gec(True); intents.route("yarım saat sonra bilgisayarı kapat")
check("Ultron sormadan kurar", len(commands.timers()) == 1)
ultron.gec(False); temiz()
intents.route("5 dakika sonra chrome'u kapat")
check("çok pencereli uygulama sorulur", not commands.timers() and bool(pending.peek()))
intents.route("evet"); vakti_gelsin()
check("onaylı uygulama kapanır", calls == [("close", "google chrome")], calls)
temiz()
intents.route("ışığı aç, 5 dakika sonra kapat")
check("şimdiki hemen, sonraki kurulur", calls == [("light", 100)] and [i["komut"] for i in commands.timers()] == ["ışığı kapat"], calls)
temiz()
r = intents.route("her akşam 8'de ışığı kapat")
check("tekrarlı komut dürüstçe reddedilir", r and "Tekrarlanan" in r.speak and not calls and not commands.timers(), r)

# 3) İptal
for c in ("ışığı kapatmayı iptal et", "kapatmayı iptal et", "ışığı kapatma", "ışığı kapatmaktan vazgeç"):
    temiz()
    intents.route("5 dakika sonra ışığı kapat"); intents.route("10 dakika sonra müziği durdur"); intents.route("20 dakika sonra beni uyar")
    r = intents.route(c)
    check("iptal: " + c, r and "ışığı kapat" in r.speak and len(commands.timers()) == 2 and not calls, r)
r = intents.route("komutları iptal et")
check("hepsini iptal", not commands.timers() and "2" in r.speak, r)
check("kurulu komut yokken iptal karışmaz", intents.route("ışığı kapatma") is None)
temiz()
print("\nHata:", bad)
sys.exit(bool(bad))
