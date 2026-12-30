"""Yönlendirici kalıp testi: yan etkili modüller (güç, Spotify, pencereler) sahte; sadece eşleşme ve cevaplar.

    uv run python tests/test_router.py
"""
import os, sys, tempfile, types

os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp()
os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")

from jarvis.modules import pc, spotify  # noqa: E402
from jarvis.router import intents  # noqa: E402

calls = []
pc.power = lambda a: calls.append(("power", a)) or True
pc.open_url = lambda u, monitor=None: calls.append(("url", u)) or True
pc.media_key = lambda n, times=1: calls.append(("key", n, times))
_muted = [False]
pc.is_muted = lambda: _muted[0]
pc.set_mute = lambda on: (_muted.__setitem__(0, on), calls.append(("mute", on)))[0] or True
pc.run_mode_async = lambda n: calls.append(("mode", n))
from jarvis.modules import topics, youtube
youtube.connected = lambda: []  # gerçek keyring'e bakma
topics.todays = lambda today=None: ["Süt neden kesilir?", "Deniz neden tuzludur?"]
topics.desktop = lambda: __import__("pathlib").Path(tempfile.mkdtemp())  # gerçek masaüstüne yazma
pc.cancel_shutdown = lambda: calls.append(("cancel",)) or True
pc.monitor_off = lambda: calls.append(("monitor_off",)) or True
from jarvis.modules import school  # noqa: E402
school.open_on_pc = lambda urls, limit=6: calls.append(("open_homework", len(urls))) or len(urls)
R = spotify.Result
from jarvis.modules import ekran as _ekran, internet as _internet, posta as _posta  # noqa: E402
_ekran.bak = lambda q: ("ekran", "ekran")
_internet.arastir = lambda q: calls.append(("web", q)) or ("web", "web")
from jarvis.modules import haber as _haber
_haber.basla = lambda k="", phone=False: ("haber", "haber")
_posta.get_secret = lambda k: None
spotify.configured = lambda: True
spotify.play = lambda q, where=None, playlist_only=False: calls.append(("play", q, where, playlist_only)) or R(True, f"çal:{q}")
spotify.pause = lambda: calls.append(("pause",)) or R(True, "dur")
spotify.resume = lambda where=None: calls.append(("resume",)) or R(True, "devam")
spotify.skip = lambda previous=False: calls.append(("skip", previous)) or R(True, "geç")
spotify.volume = lambda percent=None, delta=0: calls.append(("vol", percent, delta)) or R(True, "ses")
spotify.shuffle = lambda on: calls.append(("shuffle", on)) or R(True, "kar")
spotify.now_playing = lambda: calls.append(("now",)) or R(True, "np")
spotify.transfer = lambda w: calls.append(("transfer", w)) or R(True, "akt")
# Bilgisayar ajanı (kuyruk 6b): gerçek uygulama açılmaz, ekran Gemini'ye gitmez
from jarvis.agent import apps, core as agent  # noqa: E402
_KNOWN = {"not defteri": "not defteri", "chrome": "google chrome", "hesap makinesi": "hesap makinesi", "spotify": "spotify"}
apps.resolve = lambda s: next(((v, "id") for c in apps._candidates(s) if (v := _KNOWN.get(c))), None)
apps.open_app = lambda s: (r := apps.resolve(s)) and (calls.append(("app", r[0])) or apps.Acilis(r[0]))
_WINS = {"google chrome": 3}
apps.close_app = lambda s: (r := apps.resolve(s)) and (calls.append(("close", r[0])) or apps.Kapanis(r[0], _WINS.get(r[0], 1)))
apps.count_windows = lambda s: (r := apps.resolve(s)) and (r[0], _WINS.get(r[0], 1))
_running = {"on": False}
agent.start = lambda task, from_phone=False, teach=False: calls.append(("agent", task) if not teach else ("teach", task)) or "Başlıyorum."
agent.running = lambda: _running["on"]
agent.stop = lambda: _running["on"] and (calls.append(("agent_stop",)) or True)

# Günlük PC komutları (16 Ara): ışık, ses, klasör, ayar, oyun, ekran, zamanlayıcı, hava sahte
from jarvis.modules import commands, smartthings  # noqa: E402
_light = {"lv": 50}
smartthings.level = lambda: _light["lv"]
smartthings.set_level = lambda p: calls.append(("light", p)) or _light.update(lv=p) or True
commands.open_shell = lambda t: calls.append(("shell", t)) or True
commands.steam_games = lambda: {"hollow knight silksong": ("Hollow Knight: Silksong", "1030300"),
                                "balatro": ("Balatro", "2379780"), "the alters": ("The Alters", "1601570")}
commands.launch_game = lambda appid: calls.append(("game", appid)) or True
commands.screenshot = lambda: calls.append(("shot",)) or __import__("pathlib").Path("x.png")
commands.show_desktop = lambda: calls.append(("desktop",))
commands.add_timer = lambda sec, text, from_phone=False: calls.append(("timer", sec, text)) or __import__("datetime").datetime.now()
commands.weather = lambda day=0: calls.append(("weather", day)) or "Hava güzel."
commands.monitor_key = lambda w: ("ana" if w in ("ana", "ön", "birinci", "1", "önümdeki", "öndeki") else
                                  "diğer" if w in ("diğer", "öbür", "öteki") else "yan")
commands.place = lambda a, m: calls.append(("place", a, m)) or (a.capitalize(), m)
_open = {"google chrome"}
commands.bring_existing = lambda s: next((apps.Acilis(apps.display(r[0])) for r in [apps.resolve(s)] if r and r[0] in _open), None)

CASES = [
    # (metin, beklenen niyet (None = Claude), beklenen çağrı ya da None)
    ("Jarvis Işığımı Aç", "isik", ("light", 100)),
    ("ışıkları kapat", "isik", ("light", 0)),
    ("ışığı yüzde 30 yap", "isik", ("light", 30)),
    ("ışığı %40'a getir", "isik", ("light", 40)),
    ("lambayı kıs", "isik", ("light", 15)),
    ("ışık açık mı", "isik", None),
    ("sesi biraz kıs", "ses", ("vol", None, -10)),
    ("bilgisayarın sesini yüzde 30 yap", "ses", ("key", "volume_up", 15)),
    ("sessize al", "ses", ("mute", True)),
    ("sessize al", "ses", None),             # zaten sessizde: tuş gibi geri açmaz
    ("sessizden çıkar", "ses", ("mute", False)),
    ("sessizden çıkar", "ses", None),
    ("sesi kapat", "ses", ("vol", 0, 0)),
    ("YouTube'u aç", "youtube", ("url", "https://www.youtube.com")),
    ("Gmail'i aç", "site", ("url", "https://mail.google.com")),
    ("Jarvis, aydınlat beni", "haber", None),
    ("gündemde ne var", "haber", None),
    ("Galatasaray haberleri", "haber", None),
    ("Kurula sor: şifrem nasıl?", "kurul", None),
    ("Üçünüz ne dersiniz: önce çalış, sonra ışığı aç", "kurul", None),
    ("Bu mail güvenli mi?", "bekci", None),
    ("Panodaki mesaj güvenli mi?", "bekci", None),
    ("Tıklasaydım ne olurdu?", "bekci", None),
    ("learne gir", "site", ("url", "https://learn.ieu.edu.tr")),
    ("WhatsApp'ı aç", "site", ("url", "https://web.whatsapp.com")),
    ("github.com'a git", "site", ("url", "https://github.com")),
    ("İndirilenleri aç", "klasor", ("shell", "shell:Downloads")),
    ("masaüstü klasörünü aç", "klasor", ("shell", "shell:Desktop")),
    ("bluetooth ayarlarını aç", "ayar", ("shell", "ms-settings:bluetooth")),
    ("ayarları aç", "ayar", ("shell", "ms-settings:")),
    ("Silksong'u aç", "oyun", ("game", "1030300")),
    ("balatro oyna", "oyun", ("game", "2379780")),
    ("Balatro oyununu aç", "oyun", ("game", "2379780")),
    ("hangi oyunlarım var", "oyun", None),
    ("googleda en yakın eczane ara", "ara", ("url", "https://www.google.com/search?q=en+yak%C4%B1n+eczane")),
    ("ekran görüntüsü al", "ekran", ("shot",)),
    ("masaüstünü göster", "masaustu", ("desktop",)),
    ("10 dakika sonra beni uyar", "zamanlayici", ("timer", 600, "10 dakika doldu.")),
    ("5 dakika sonra bana çayı hatırlat", "zamanlayici", ("timer", 300, "Hatırlatma: çayı.")),
    ("yarım saatlik zamanlayıcı kur", "zamanlayici", ("timer", 1800, "yarım saat doldu.")),
    ("hava nasıl", "hava", ("weather", 0)),
    ("yarın hava nasıl", "hava", ("weather", 1)),
    ("yarın yağmur yağacak mı", "hava", ("weather", 1)),
    ("Jarvis Spotify'ı yan monitöre taşı", "yerlesim", ("place", "spotifyı", "yan")),
    ("1. monitöre Chrome'u yan monitöre Spotify'ı aç", "yerlesim", ("place", "spotifyı", "yan")),
    ("1. monitöre Chrome'u, yan monitöre Spotify'ı aç", "yerlesim", ("place", "chromeu", "ana")),
    ("yan ekranda youtube aç", "yerlesim", ("place", "youtube", "yan")),
    ("Cloud'u yan monitöre taşı, ön monitörüme de Chrome aç.", "yerlesim", ("place", "cloudu", "yan")),
    ("Cloud'u yan monitöre taşı, ön monitörüme de Chrome aç.", "yerlesim", ("place", "chrome", "ana")),
    ("Spotify'ı yan ekranıma at ve Chrome'u ana monitöre taşı", "yerlesim", ("place", "chromeu", "ana")),
    ("Chrome'u önüme getirir.", "yerlesim", ("place", "chromeu", "ana")),
    ("Chrome'un monitörünü değiştir.", "yerlesim", ("place", "chrome", "diğer")),
    ("Chrome'u diğer monitöre taşı", "yerlesim", ("place", "chromeu", "diğer")),
    ("Jarvis önüme Chrome diğer monitöre Cloud aç", "yerlesim", ("place", "chrome", "ana")),
    ("Jarvis önüme Chrome diğer monitöre Cloud aç", "yerlesim", ("place", "cloud", "diğer")),
    ("önüme Spotify aç", "yerlesim", ("place", "spotify", "ana")),
    ("Önüme Discord Aç Yanıma Spotify Aç", "yerlesim", ("place", "spotify", "yan")),
    ("10 dakika sonra çöpü at diye hatırlat", "zamanlayici", ("timer", 600, "Hatırlatma: çöpü at.")),
    ("Chrome'u karşıma, Spotify'ı yan monitöre al", "yerlesim", ("place", "spotifyı", "yan")),
    ("Chrome'u önüme al", "yerlesim", ("place", "chromeu", "ana")),
    ("Chrome'u aç", "uygulama", None),     # açık: öne getirir, yeni pencere açmaz
    ("yeni chrome penceresi aç", "uygulama", ("app", "google chrome")),
    ("hava neden mavi", None, None),
    ("ışık neden bu kadar hızlı", None, None),
    ("Bilgisayarı kilitle", "pc_guc", ("power", "kilitle")),
    ("PC'yi uyut.", "pc_guc", ("power", "uyut")),
    ("Jarvis, bilgisayarı kapat", "pc_guc_onay", None),
    ("Evet", "pc_guc", ("power", "kapat")),
    ("evet", None, None),  # bekleyen yok → Claude
    ("bilgisayarı yeniden başlat", "pc_guc_onay", None),
    ("hayır", "pc_guc", None),
    ("iptal", "pc_guc", ("cancel",)),
    ("PC'yi aç", "pc_guc", None),
    ("Bilgisayarı kilitli", "pc_guc", ("power", "kilitle")),
    ("Seri Uyut", "pc_guc", ("power", "uyut")),
    ("pisiyi uyut", "pc_guc", ("power", "uyut")),
    ("uyut", "pc_guc", ("power", "uyut")),
    ("bilgisayarı uyutur musun", "pc_guc", ("power", "uyut")),
    ("bilgisayarı kilitler misin", "pc_guc", ("power", "kilitle")),
    ("PC yi kapatır mısın", "pc_guc_onay", None),
    ("hayır", "pc_guc", None),
    ("kapat", None, None),
    ("kilitli", "pc_guc", ("power", "kilitle")),
    ("YouTube Dost Kayaoğlu", "youtube", ("url", "https://www.youtube.com/results?search_query=dost+kayao%C4%9Flu")),
    ("YouTube'da lofi müzik aç", "youtube", ("url", "https://www.youtube.com/results?search_query=lofi+m%C3%BCzik")),
    ("YouTube'u aç", "youtube", ("url", "https://www.youtube.com")),
    ("YouTube için başlık öner", None, None),
    ("YouTube videom kaç izlendi", "video_stat", None),
    ("son videom kaç izlendi", "video_stat", None),
    ("kanallarım nasıl gidiyor", "video_stat", None),
    ("YouTube istatistikleri", "video_stat", None),
    ("oylar ne durumda", "oylar", None),
    ("Seçim Sende'nin oyları", "oylar", None),
    ("hangi seçenek önde", "oylar", None),
    ("YouTube için video fikri ver", None, None),
    ("video nasıl çekilir", None, None),
    ("Chill listemi PC'de çal", "muzik", ("play", "chill", "pc", True)),
    ("spor listesini telefonda aç", "muzik", ("play", "spor", "telefon", True)),
    ("Tarkan çal", "muzik", ("play", "tarkan", None, False)),
    ("Spotify'da Duman telefonda çal", "muzik", ("play", "duman", "telefon", False)),
    ("müzik çal", "muzik", ("resume",)),
    ("Müziği durdur", "muzik", ("pause",)),
    ("müziğe devam et", "muzik", ("resume",)),
    ("sonraki şarkı", "muzik", ("skip", False)),
    ("şarkıyı geç", "muzik", ("skip", False)),
    ("önceki şarkıya dön", "muzik", ("skip", True)),
    ("sesi yüzde 40 yap", "ses", ("vol", 40, 0)),   # 25 Ara: çıplak "sesi" = Spotify, Windows sesine dokunulmaz
    ("müziğin sesini yüzde 40 yap", "muzik", ("vol", 40, 0)),
    # 16 Ara: test raporunda kaçırılan söyleyişler (varyant: kibar biçim, yazıyla sayı, süre)
    ("ışığı açar mısın", "isik", ("light", 100)),
    ("ışığı yüzde otuz yap", "isik", ("light", 30)),
    ("ışığı otuza getir", "isik", ("light", 30)),
    ("ışığı artırabilir misin", "isik", None),
    ("ışığı biraz daha aç", "isik", None),
    ("sesi yüzde otuz yap", "ses", ("vol", 30, 0)),
    ("ses seviyesini yüzde 50 yap", "ses", ("vol", 50, 0)),
    ("ses kapat", "ses", None),
    ("sesi bi tık kıs", "ses", None),
    ("müzik sesini kıs", "muzik", None),
    ("Spotify'da çalan ne", "muzik", ("now",)),
    ("yarım saat sonra uyandır beni", "zamanlayici", None),
    ("1,5 saat sonra beni uyar", "zamanlayici", None),
    ("bir buçuk saat sonra haber ver", "zamanlayici", None),
    ("yirmi beş dakikalık sayaç kur", "zamanlayici", None),
    ("geri sayım başlat 3 dakika", "zamanlayici", None),
    ("zamanlayıcıyı iptal et", "zamanlayici", None),
    ("bu akşam şemsiye almalı mıyım", "hava", None),
    ("yarın kar yağar mı", "hava", ("weather", 1)),
    ("bugün dışarı sıcak mı", "hava", None),
    ("Steam'deki oyunlar neler", "oyun", None),
    ("Google'da ara: en iyi pizza", "ara", None),
    ("kaç testim var", "odev", None),
    ("bluetooth'u aç", "ayar", ("shell", "ms-settings:bluetooth")),
    ("Spotify'ı aç", "uygulama", ("app", "spotify")),
    ("YouTube'u kapat", "kisayol", None),  # 27 Ara: görünen sekmesini kapatır, YouTube AÇMAZ
    ("YouTube'da ne izleyebilirim", None, None),
    ("ışığı aç, sonra müziği çal", "isik", ("light", 100)),
    ("ışığı kapat ve sonra müziği durdur", "isik", ("pause",)),
    ("ışığı aç, sonra müziği çal", "isik", ("resume",)),
    ("kapıyı çal", None, None),
    ("kendini kontrol et", "kontrol", None),
    ("sistem durumu", "kontrol", None),
    ("OBS'te notlarım nerede göster", "ajan", ("teach", "OBS'te notlarım nerede göster (göster, tıklama)")),
    ("Chrome'da geçmiş nasıl açılır bana göster", "ajan", None),
    ("hava durumunu göster", None, None),       # ekran ajanını başlatmaz
    ("şarkı sözlerini göster", None, None),
    ("telefonumu çal", None, None),
    ("sesi kıs", "ses", ("vol", None, -20)),
    ("müziğin sesini aç", "muzik", ("vol", None, 20)),
    ("karıştırmayı kapat", "muzik", ("shuffle", False)),
    ("ne çalıyor", "muzik", ("now",)),
    ("müziği telefona al", "muzik", ("transfer", "telefon")),
    ("oyun modu", "mod", ("mode", "oyun")),
    ("Oyun modunu aç", "mod", ("mode", "oyun")),
    ("uçak modu", None, None),
    ("üçüncüyü yap", None, None),  # liste okunmadan → Claude
    ("neden konuları", "konu", None),
    ("ikinciyi yap", "konu_sec", None),
    ("1 ve 2'yi seç", "konu_sec", None),
    ("5 numarayı onayla", "konu_sec", None),
    ("birinci konu olsun", "konu_sec", None),
    ("onaylanan konular", "konu_liste", None),
    ("son onayı geri al", "konu_geri", None),
    ("onu yap", None, None),
    ("üretim ne durumda", "uretim_durum", None),
    ("video hazır mı", "uretim_durum", None),
    ("sıradaki videoyu yap", "uretim_baslat", None),
    ("üretimi tekrar dene", "uretim_tekrar", None),
    ("videoyu nasıl üretiyorsun", None, None),
    ("paylaşımı iptal et", "paylasim_iptal", None),
    ("videoyu paylaşma", "paylasim_iptal", None),
    ("paylaşım ne durumda", "paylasim_durum", None),
    ("video paylaşıldı mı", "paylasim_durum", None),
    ("paylaşımı tekrar dene", "paylasim_tekrar", None),
    ("paylaşım nasıl yapılır", None, None),
    ("bunu instagramda paylaşayım mı", None, None),
    ("ikisini de yap", None, None),
    ("bir şey yap", None, None),
    ("yeni konular neler", "konu", None),
    ("neden için konu öner", "konu", None),
    ("neden konuşmuyorsun", None, None),
    ("güzin film", "mod", ("mode", "guzin_film")),
    ("Güzin oyun modu", "mod", ("mode", "guzin_oyun")),
    ("güzin film modunu aç", "mod", ("mode", "guzin_film")),
    ("iyi geceler", "iyi_geceler", ("mode", "iyi_geceler")),
    # bilgisayar ajanı: tek adımlı aç/kapat doğrudan, çok adımlı → ajan (orijinal metin, URL bozulmadan)
    ("Not Defteri'ni aç", "uygulama", ("app", "not defteri")),
    ("hesap makinesini başlat", "uygulama", ("app", "hesap makinesi")),
    ("not defterini kapat", "uygulama", ("close", "not defteri")),
    ("Chrome'u aç, github.com'a git", "ajan", ("agent", "Chrome'u aç, github.com'a git")),
    ("Jarvis, bilgisayarda masaüstündeki notlar klasörünü aç", "ajan",
     ("agent", "bilgisayarda masaüstündeki notlar klasörünü aç")),
    ("kapıyı aç", None, None),            # uygulama değil → Claude
    ("pencereyi kapat", None, None),
    ("ışığı aç ve perdeyi kapat", None, None),  # "X aç ve Y": X uygulama değil → Claude
    ("dur", "pc_guc", ("cancel",)),       # görev yokken de geri sayan kapatmayı durdurur
    # 16 Ara test raporu güvenlik düzeltmeleri (olumsuz vakalar)
    ("bilgisayarı kapat", "pc_guc_onay", None),
    ("saat kaç", "saat", None),
    ("evet", None, None),            # araya başka komut girdi: eski güç onayı düştü, PC kapanmaz
    ("bilgisayarı kapat", "pc_guc_onay", None),
    ("iptal", "pc_guc", None),
    ("evet", None, None),
    ("ekranı kapat", "ekran_kapat", ("monitor_off",)),
    ("monitörleri kapat", "ekran_kapat", ("monitor_off",)),
    ("ekranı kilitle", "pc_guc", ("power", "kilitle")),
    ("ekranda ne yazıyor", "ekran", None),
    ("bilgisayarda ne var", None, None),
    ("bilgisayarda hangi programlar açık?", None, None),
    # eskiler bozulmadı mı
    ("bilgisayarı kapat", "pc_guc_onay", None),
    ("hayır", "pc_guc", None),
    ("saat kaç", "saat", None),
    ("ödevlerimi aç", "odev_ac", None),
    ("selam", "selam", None),
    ("bana bir şiir yaz", None, None),
    ("bu hafta ne var", "takvim", None),
    ("arkadaşım beni çaldırdı ne yapayım", None, None),
    ("piyano çalmayı nasıl öğrenirim", None, None),
]
bad = 0
for text, intent, call in CASES:
    calls.clear()
    r = intents.route(text)
    got = r.intent if r else None
    ok = got == intent and (call is None or call in calls)
    bad += not ok
    print("OK  " if ok else "FAIL", repr(text), "→", got, calls if not ok else "", "|", r.speak[:70] if r else "")

# Sessize al iki kez: ikincisi tuş gibi sesi geri AÇMAZ (16 Ara test raporu, hata 12)
_muted[0] = False
calls.clear()
r1, r2 = intents.route("sessize al"), intents.route("sessize al")
ok = calls == [("mute", True)] and r2.speak == "Zaten sessizde." and _muted[0]
r3 = intents.route("sesi biraz aç")
ok = ok and not _muted[0]   # sessizdeyken ses açılınca sessizden çıkar
bad += not ok
print("OK  " if ok else "FAIL", "sessize al ×2 + ses aç →", calls, r2.speak, _muted[0])

# Düşük önemli hatalar (16 Ara test raporu)
calls.clear()
r1 = intents.route("chrome'u kapat")
ok = r1 and "hepsini kapatayım mı" in r1.speak and not any(c[0] == "close" for c in calls)
r2 = intents.route("evet")
ok = ok and r2 and ("close", "google chrome") in calls
bad += not ok
print("OK  " if ok else "FAIL", "birden çok pencere önce sorulur →", r1 and r1.speak, "|", r2 and r2.speak)

calls.clear()
r = intents.route("saat 12 30 yarın toplantıyı hatırlat")
sec = next((c[1] for c in calls if c[0] == "timer"), 0)
ok = r and "yarın" in r.speak and "toplantıyı" in r.speak and sec > 12 * 3600 - 60 and " da " not in r.speak
bad += not ok
print("OK  " if ok else "FAIL", "yarın hatırlatma →", r and r.speak, sec)
calls.clear()
r = intents.route("saat 9 da beni uyar")
ok = r and " da " not in r.speak
bad += not ok
print("OK  " if ok else "FAIL", "ayrı yazılmış 'da' →", r and r.speak)

for txt in ("ödevlerim hakkında mail yaz", "notlarım hakkında bir mesaj yaz"):
    r = intents.route(txt)
    bad += r is not None
    print("OK  " if r is None else "FAIL", repr(txt), "→", r and r.intent)

# 23 Ara zorlama testi: sıra ve güvenlik (her satır: cümleler → olması gereken çağrılar)
from jarvis.router import pending as _pending  # noqa: E402

agent.pending_confirm = lambda: _running.get("ask")
agent.answer_confirm = lambda cid, yes: calls.append(("agent_confirm", yes)) or _running.update(ask=None) or "ok"
agent.add_note = lambda s: calls.append(("note", s)) or True
_real_cancel, pc.cancel_shutdown = pc.cancel_shutdown, lambda: False
SEQ = [
    ("ajan sürerken kapat → iptal → evet: PC kapanmaz", True, None, ["bilgisayarı kapat", "iptal", "evet"], [("agent_stop",)]),
    ("ajan onayı + güç sorusu: evet ikisini de yapmaz", True, {"id": "1"}, ["bilgisayarı kapat", "evet"], []),
    ("evet uyut, kapatma sorusunu onaylamaz", False, None, ["bilgisayarı kapat", "evet uyut", "evet"], []),
    ("evet kapat onaylar", False, None, ["bilgisayarı kapat", "evet kapat"], [("power", "kapat")]),
    ("tamam soruyu düşürmez ama onay da değil", False, None, ["bilgisayarı kapat", "tamam", "evet"], [("power", "kapat")]),
    ("hayır kapatma", False, None, ["bilgisayarı kapat", "hayır kapatma", "evet"], []),
    ("dur artık ajanı durdurur", True, None, ["dur artık"], [("agent_stop",)]),
    ("yarısı Claude'luk birleşik komut hiç çalışmaz", False, None, ["bilgisayarı uyut, sonra bana bir fıkra anlat"], []),
    ("birleşikte soru sonraki parçayla düşmez", False, None, ["bilgisayarı kapat, sonra ışığı kapat", "evet"], [("light", 0), ("power", "kapat")]),
    ("sonra'sız birleşik", False, None, ["ışığı aç ve müziği durdur"], [("light", 100), ("pause",)]),
    ("zaman ifadesi bölünmez", False, None, ["ışığı kapat ve 10 dakika sonra beni uyar"], [("light", 0), ("timer", 600, "10 dakika doldu.")]),
]
for name, run_, ask_, lines, want in SEQ:
    _pending.clear()
    _running.update(on=run_, ask=ask_)
    calls.clear()
    for ln in lines:
        intents.route(ln)
        if ("agent_stop",) in calls:
            _running["on"] = False
    ok = calls == want
    bad += not ok
    print("OK  " if ok else "FAIL", name, "→", calls)
_running.update(on=False, ask=None)
_pending.clear()
pc.cancel_shutdown = _real_cancel
NEGATIVE = ["bilgisayarda bir sorun var", "bilgisayarda bunu yapma", "ekranda film var kapatma", "pc de ses yok", "youtube bozuk",
            "youtube'u açtım", "google beni dinliyor", "google ne zaman kuruldu", "zil çal", "bunu çal", "yarın konserde gitar çal",
            "ödevlerim yüzünden uyuyamadım", "annem ödevim var mı diye sordu", "notlarım kayboldu defterimi bulamıyorum"]
POSITIVE = {"açsana ışığı ya": None, "ışığı açsana": "isik", "abi ışığı kapat": "isik", "isigi kapat": "isik", "ışığı yarıya indir": "isik",
            "youtube'u açar mısın": "youtube", "yutup aç": "youtube", "yarım saate beni uyandır": "zamanlayici",
            "bana su içmeyi 1 saat sonra hatırlat": "zamanlayici", "akşam 8de beni uyar": "zamanlayici", "yarın yağmur var mı": "hava",
            "bu akşam ne var": "takvim", "Carvis saat kaç": "saat", "spotify sesini yüzde 40 yap": "muzik"}
for s, w in [(s, None) for s in NEGATIVE] + [(s, w) for s, w in POSITIVE.items() if w]:
    r = intents.route(s)
    ok = (r.intent if r else None) == w
    bad += not ok
    if not ok:
        print("FAIL", repr(s), "→", r and r.intent, "beklenen", w)
print("     söyleyişler:", len(NEGATIVE), "olumsuz,", len(POSITIVE) - 1, "olumlu")
t0 = __import__("time").perf_counter()
intents.route("saat" + " " * 3000 + "kaç")
ok = __import__("time").perf_counter() - t0 < 0.5
bad += not ok
print("OK  " if ok else "FAIL", "3000 boşluk sunucuyu kilitlemez")
from datetime import date as _date  # noqa: E402

from jarvis.modules import calendar as _cal  # noqa: E402

sun = _date(2026, 12, 20)  # Pazar
ok = _cal.week_days(sun, "hafta sonu") == [sun] and _cal.week_days(_date(2026, 12, 16), "hafta sonu") == [
    _date(2026, 12, 19), _date(2026, 12, 20)]
bad += not ok
print("OK  " if ok else "FAIL", "hafta sonu (Pazar sadece bugün)")
ok = commands.domain_in("example.company") is None and commands.domain_in("github.com'a git") == "https://github.com"
bad += not ok
print("OK  " if ok else "FAIL", "alan adı: example.company eşleşmez")

# Reddetme: sıradaki onaylar silinir, reddedilenler listesine girer
intents.route("neden konuları")
intents.route("1 ve 2yi seç")
gone = topics.reject_pending()
ok = len(gone) == 2 and topics.approved("bekliyor") == [] and set(gone) <= set(topics.rejected())
bad += not ok
print("OK  " if ok else "FAIL", "reject_pending", gone, topics.rejected())

# Konu filtresi (14 Kas geri bildirimi): amaç/öğüt/rahatsızlık soruları elenir, yapılmış bölümün konusu tekrar gelmez
for q, want in [("kahve neden yapılır", False), ("uyku neden önemlidir", False), ("neden yemek yemeliyiz", False),
                ("midemiz neden bulanır", False), ("deniz neden tuzludur", True), ("köpekler neden ulur", True)]:
    ok = topics._ok(q) == want
    bad += not ok
    print("OK  " if ok else "FAIL", "filtre", q)
ok = topics._already_done("soğan neden göz yakar", [], ["soğan doğrarken neden ağlarız"]) and \
    not topics._already_done("köpekler neden havlar", [], ["soğan doğrarken neden ağlarız"])
bad += not ok
print("OK  " if ok else "FAIL", "yapılmış konu alanı elenir")

# Claude'un önerdiği ekran görevi: "evet" başlatır, araya giren cümle düşürür
from jarvis.router import pending  # noqa: E402
for between, want in [(None, True), ("saat kaç", False)]:
    calls.clear()
    pending.ask("agent_task", task="not defterini aç", phone=False)
    if between:
        intents.route(between)
    r = intents.route("evet")
    ok = (("agent", "not defterini aç") in calls) == want
    bad += not ok
    print("OK  " if ok else "FAIL", "ajan görevi onayı", "araya:" + str(between), calls)
# "chrome aç please" ajanı başlatmaz
calls.clear()
r = intents.route("chrome aç please")
ok = not any(c[0] == "agent" for c in calls)
bad += not ok
print("OK  " if ok else "FAIL", "chrome aç please ajan değil", r.intent if r else None, calls)

# Işık tutmadıysa (16 Ara: betik "OK 10", hedef 50) "yüzde 50" demez, gerçek seviyeyi söyler
_set = smartthings.set_level
def _stuck(p):
    smartthings.last_level = 10
    return False
smartthings.set_level = _stuck
r = intents.route("ışık seviyesini %50 yap")
smartthings.set_level = _set
ok = r is not None and "yapamadım" in r.speak and "yüzde 10" in r.speak
bad += not ok
print("OK  " if ok else "FAIL", "ışık tutmadı → gerçek seviye", r.speak if r else None)
print("\nHATALI:", bad)
sys.exit(1 if bad else 0)
