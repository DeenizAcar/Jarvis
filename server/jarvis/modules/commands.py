"""Model gerektirmeyen günlük PC komutları (16 Ara, Deniz: "ışığımı aç, YouTube aç, oyunu aç… güzelce düşün").

Siteler, klasörler, Windows ayarları, Steam oyunları, sistem sesi, ışık, ekran görüntüsü, masaüstü,
zamanlayıcı/hatırlatma, hava durumu. Yönlendirici (`router/intents.py`) buradaki fonksiyonları çağırır.
"""

from __future__ import annotations

from jarvis.testguard import real_effect
from jarvis.modules import geri
import json
import logging
import os
import re
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

log = logging.getLogger("jarvis.commands")

# --- Siteler ---------------------------------------------------------------------------------------------
# Söylenen ad (normalize, eksiz) → adres. Uygulaması kurulu olsa da web'i açılır.
SITES: dict[str, str] = {
    "gmail": "https://mail.google.com", "mail": "https://mail.google.com", "e posta": "https://mail.google.com",
    "mailim": "https://mail.google.com", "whatsapp": "https://web.whatsapp.com", "instagram": "https://www.instagram.com",
    "twitter": "https://x.com", "x": "https://x.com", "netflix": "https://www.netflix.com",
    "github": "https://github.com", "chatgpt": "https://chatgpt.com", "claude": "https://claude.ai",
    "drive": "https://drive.google.com", "google drive": "https://drive.google.com",
    "google": "https://www.google.com", "haritalar": "https://maps.google.com", "harita": "https://maps.google.com",
    "çeviri": "https://translate.google.com", "google çeviri": "https://translate.google.com",
    "youtube": "https://www.youtube.com", "twitch": "https://www.twitch.tv", "reddit": "https://www.reddit.com", "linkedin": "https://www.linkedin.com",
    "learn": "https://learn.ieu.edu.tr", "ieulearn": "https://learn.ieu.edu.tr", "ieu learn": "https://learn.ieu.edu.tr",
    "obs": "https://obs.izmirekonomi.edu.tr/oibs/std/", "google takvim": "https://calendar.google.com",
    "prime video": "https://www.primevideo.com", "disney": "https://www.disneyplus.com",
    **dict.fromkeys(("10fastfingers", "10 fast fingers", "ten fast fingers", "tenfastfingers", "tenfestfingers", "ten fest fingers", "fast fingers"), "https://10fastfingers.com/typing-test/turkish"),
    "trendyol": "https://www.trendyol.com", "hepsiburada": "https://www.hepsiburada.com",
}
_DOMAIN = re.compile(r"\b((?:[a-z0-9-]+\.)+(?:com|net|org|io|dev|ai|tv|app|co|me|edu|gov)(?:\.tr)?)(?![a-z0-9-])(?:/\S*)?", re.I)


def site_url(name: str) -> str | None:
    return SITES.get(name)


def domain_in(text: str) -> str | None:
    """Metindeki ilk alan adı → https adresi ("github.com'a git" → https://github.com)."""
    m = _DOMAIN.search(text)
    return f"https://{m.group(0).rstrip('.,;:!?')}" if m else None


def google_search(q: str) -> bool:
    from jarvis.modules import pc

    return pc.open_url("https://www.google.com/search?q=" + urllib.parse.quote_plus(q))


# --- Klasörler ve ayarlar --------------------------------------------------------------------------------
FOLDERS = {
    "indirilenler": "shell:Downloads", "indirmeler": "shell:Downloads", "downloads": "shell:Downloads",
    "masaüstü": "shell:Desktop", "belgeler": "shell:Personal", "belgelerim": "shell:Personal",
    "dokümanlar": "shell:Personal", "resimler": "shell:My Pictures", "fotoğraflar": "shell:My Pictures",
    "videolar": "shell:My Video", "müzikler": "shell:My Music", "müzik klasörü": "shell:My Music",
    "geri dönüşüm kutusu": "shell:RecycleBinFolder", "çöp kutusu": "shell:RecycleBinFolder",
    "bu bilgisayar": "shell:MyComputerFolder", "ekran görüntüleri": "shell:My Pictures\\Screenshots",
}
SETTINGS = {
    "bluetooth": "ms-settings:bluetooth", "wifi": "ms-settings:network-wifi", "wi fi": "ms-settings:network-wifi",
    "kablosuz": "ms-settings:network-wifi", "internet": "ms-settings:network", "ağ": "ms-settings:network",
    "ses": "ms-settings:sound", "ekran": "ms-settings:display", "görüntü": "ms-settings:display",
    "güncelleme": "ms-settings:windowsupdate", "windows update": "ms-settings:windowsupdate",
    "bildirim": "ms-settings:notifications", "uygulama": "ms-settings:appsfeatures",
    "pil": "ms-settings:batterysaver", "güç": "ms-settings:powersleep", "fare": "ms-settings:mousetouchpad",
    "klavye": "ms-settings:typing", "dil": "ms-settings:regionlanguage", "tarih": "ms-settings:dateandtime",
    "saat": "ms-settings:dateandtime", "depolama": "ms-settings:storagesense", "kişiselleştirme": "ms-settings:personalization",
    "arka plan": "ms-settings:personalization-background", "gizlilik": "ms-settings:privacy",
    "mikrofon": "ms-settings:privacy-microphone", "kamera": "ms-settings:privacy-webcam",
    "odak": "ms-settings:quiethours", "rahatsız etmeyin": "ms-settings:quiethours", "yazıcı": "ms-settings:printers",
}


@real_effect(True)
def open_shell(target: str) -> bool:
    try:
        os.startfile(target)  # noqa: S606 (sabit listeden)
        return True
    except OSError as e:
        log.warning("%s açılamadı: %s", target, e)
        return False


# --- Steam oyunları --------------------------------------------------------------------------------------
_NOT_GAMES = ("steamworks common redistributables", "proton", "steam linux runtime")
_games_cache: dict = {"at": 0.0, "games": {}}


def steam_games() -> dict[str, tuple[str, str]]:
    """{normalize ad: (görünen ad, appid)} — Steam kitaplık klasörlerindeki appmanifest dosyalarından."""
    from jarvis.agent.apps import norm

    if time.monotonic() - _games_cache["at"] < 600 and _games_cache["games"]:
        return _games_cache["games"]
    roots = []
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            roots.append(Path(winreg.QueryValueEx(k, "SteamPath")[0]))
    except OSError:
        pass
    roots.append(Path(r"C:\Program Files (x86)\Steam"))
    libs: list[Path] = []
    for r in roots:
        vdf = r / "steamapps" / "libraryfolders.vdf"
        if vdf.exists():
            libs += [Path(p.replace("\\\\", "\\")) for p in re.findall(r'"path"\s+"([^"]+)"', vdf.read_text("utf-8", "replace"))]
        libs.append(r)
    games: dict[str, tuple[str, str]] = {}
    for lib in dict.fromkeys(libs):
        for m in (lib / "steamapps").glob("appmanifest_*.acf"):
            txt = m.read_text("utf-8", "replace")
            name = re.search(r'"name"\s+"([^"]+)"', txt)
            appid = re.search(r'"appid"\s+"(\d+)"', txt)
            if name and appid and not name.group(1).lower().startswith(_NOT_GAMES):
                games[norm(name.group(1))] = (name.group(1), appid.group(1))
    _games_cache.update(at=time.monotonic(), games=games)
    return games


def find_game(spoken: str) -> tuple[str, str] | None:
    from jarvis.agent.apps import _candidates

    games = steam_games()
    for c in _candidates(spoken):
        c = re.sub(r"\s*oyun(u|unu)?$", "", c).strip()
        if not c:
            continue
        if c in games:
            return games[c]
        hits = [g for n, g in games.items() if n.startswith(c + " ") or re.search(rf"\b{re.escape(c)}\b", n)]
        if len(hits) == 1 and len(c) >= 3:
            return hits[0]
    return None


@real_effect(True)
def launch_game(appid: str) -> bool:
    return open_shell(f"steam://rungameid/{appid}")


# --- Sistem sesi -----------------------------------------------------------------------------------------
def set_muted(on: bool) -> str:
    """Sessize al / sessizden çıkar: durum okunur, tuş gibi ters çevirmez. Dönen: "ok" | "zaten" | "hata"."""
    from jarvis.modules import pc

    now = pc.is_muted()
    if now is None:  # okunamadıysa eski yol: sessize al = tuş, sessizden çıkar = ses tuşu (Windows sessizden çıkarır)
        pc.media_key("mute" if on else "volume_up")
        return "ok"
    if now == on:
        return "zaten"
    return "ok" if pc.set_mute(on) else "hata"


def system_volume(percent: int | None = None, delta: int = 0, mute: bool = False) -> None:
    """Medya tuşlarıyla (her basış 2 birim). percent: önce sıfıra indir, sonra yükselt."""
    from jarvis.modules import pc

    if mute:
        pc.media_key("mute")
        return
    if (percent or delta > 0) and pc.is_muted():  # sessizdeyken ses açılınca sessizden de çıkar
        pc.set_mute(False)
    if percent is not None:
        pc.media_key("volume_down", 50)
        if percent > 0:
            pc.media_key("volume_up", max(1, round(percent / 2)))
    elif delta:
        pc.media_key("volume_up" if delta > 0 else "volume_down", max(1, abs(delta) // 2))


# --- Işık ------------------------------------------------------------------------------------------------
def light(percent: int | None = None, delta: int = 0) -> tuple[bool, int | None, int | None]:
    """(hedefe ulaştı mı, hedef, okunan gerçek seviye ya da None). percent=None ve delta≠0: mevcut seviyeye göre."""
    from jarvis.modules import smartthings

    if percent is None:
        cur = smartthings.level()
        if cur is None:
            return False, None, None
        percent = cur + delta
    percent = max(0, min(100, percent))
    smartthings.last_level = None
    ok = smartthings.set_level(percent)
    return ok, percent, smartthings.last_level


# --- Ekran görüntüsü / masaüstü --------------------------------------------------------------------------
@real_effect(None)
def screenshot() -> Path | None:
    """Öndeki pencerenin monitörünün tam çözünürlüklü görüntüsü → Resimler\\Ekran Görüntüleri\\Jarvis-*.png."""
    from jarvis.agent import winio

    try:
        winio.dpi_aware()
        rect = winio.active_monitor()
        png = winio.png(winio.capture(rect, max_w=rect[2]))
    except OSError as e:
        log.warning("Ekran görüntüsü alınamadı: %s", e)
        return None
    pics = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Pictures"
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            pics = Path(os.path.expandvars(winreg.QueryValueEx(k, "My Pictures")[0]))
    except OSError:
        pass
    out = pics / "Screenshots" / f"Jarvis-{datetime.now():%Y%m%d-%H%M%S}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(png)
    return out


@real_effect(None)
def show_desktop() -> None:
    from jarvis.agent import winio

    winio.press("win+d")


# --- Zamanlayıcı / hatırlatma / gecikmeli komut ----------------------------------------------------------------------------
# Kalıcı (KV `timers`): servis/PC yeniden başlarsa hatırlatma kaybolmaz. {"at": datetime, "text", "from_phone", "timer"}
_timers: list[dict] = []
_timer_lock = threading.RLock()
_TIMER_KEY = "timers"
KOMUT_GEC = timedelta(minutes=5)  # gecikmeli komut bundan geç kaldıysa yapılmaz, sadece söylenir
LATE_LIMIT = timedelta(hours=12)  # bundan eski kaçırılmış hatırlatma artık söylenmez


def _persist() -> None:
    from jarvis.storage.db import kv_set

    rows = [{"at": i["at"].isoformat(), "text": i["text"], "from_phone": bool(i.get("from_phone")),
             **({"komut": i["komut"], "onayli": bool(i.get("onayli"))} if i.get("komut") else {})} for i in _timers]
    kv_set(_TIMER_KEY, json.dumps(rows, ensure_ascii=False) if rows else None)


def _misafir_acik() -> bool:
    from jarvis.modules import kisisel

    return kisisel.misafir()


def _komut_yap(item: dict) -> None:
    """Vakti gelen gecikmeli komutu çalıştırır, sonucu kartla (gündüz sesle) söyler."""
    komut, gec = item["komut"], datetime.now() - item["at"]
    if gec > KOMUT_GEC:  # PC uyuyordu/kapalıydı: sabah açılınca "bilgisayarı kapat" çalışmasın
        metin, onemli = f"Saat {item['at']:%H:%M} için kurduğun komutu yapmadım, o sırada kapalıydım: {komut}.", True
    else:
        try:
            from jarvis.router import zamanli

            r = zamanli.calistir(komut, bool(item.get("from_phone")), bool(item.get("onayli")))
        except Exception:  # noqa: BLE001
            log.exception("Gecikmeli komut çalışmadı: %s", komut)
            r = None
        metin = r.speak if r else f"Kurduğun komutu yapamadım: {komut}."
        onemli = r is None or r.intent == "pc_guc" or r.speak.endswith("?")
        log.info("Gecikmeli komut: %s → %s", komut, r.intent if r else "olmadı")
    _komut_bildir(metin, onemli, bool(item.get("from_phone")))


def _komut_bildir(metin: str, onemli: bool, from_phone: bool) -> None:
    from jarvis.modules import aliskanlik, pc

    uzakta = pc.user_away()
    try:
        if onemli or not aliskanlik._mesgul():  # tam ekran oyunu/filmi sıradan sonuç bölmesin
            aliskanlik._soyle(metin, datetime.now())
    except Exception:  # noqa: BLE001
        log.exception("Gecikmeli komutun sonucu gösterilemedi")
    if from_phone or uzakta:
        from jarvis.notify import outbox

        outbox.push("Jarvis", metin, "sistem", ttl_hours=12)


def _fire(item: dict) -> None:
    with _timer_lock:
        if item not in _timers:
            return  # iptal edildi ya da tick_timers daha önce çaldı
        _timers.remove(item)
        _persist()
    if item.get("komut"):
        return _komut_yap(item)
    text = item["text"]
    late = datetime.now() - item["at"]
    if late > timedelta(minutes=2):  # PC uyuyordu ya da kapalıydı
        text = f"Saat {item['at']:%H:%M} hatırlatması, o sırada kapalıydım. {text}"
    from jarvis.modules import pc

    away = pc.user_away()
    try:
        from jarvis.modules import pc_voice

        if pc_voice.session_unlocked():
            from jarvis.modules import kisisel

            pc_voice.speak_on_pc("Bir hatırlatman var, telefonuna yazdım." if kisisel.misafir() else text)
    except Exception:  # noqa: BLE001
        log.exception("Hatırlatma PC'de okunamadı")
    if not away and not item.get("from_phone") and not _misafir_acik():
        return  # PC başında: sesli söylemek yeter, telefona bildirim gereksiz
    from jarvis.notify import outbox

    outbox.push("Jarvis hatırlatıyor", text, "sistem", ttl_hours=12)


def _arm(item: dict) -> None:
    t = threading.Timer(max(0.0, (item["at"] - datetime.now()).total_seconds()), _fire, args=(item,))
    t.daemon = True
    item["timer"] = t
    _timers.append(item)
    t.start()


def add_timer(seconds: int, text: str, from_phone: bool = False) -> datetime:
    item = {"at": datetime.now() + timedelta(seconds=seconds), "text": text, "from_phone": from_phone}
    with _timer_lock:
        _arm(item)
        _persist()
    geri.kaydet("zamanlayıcı", f"#zaman:{item['at'].isoformat()}")
    return item["at"]


def timer_kaldir(at: str) -> bool:
    """Yalnız o an kurulmuş olanı kaldırır ("geri al")."""
    with _timer_lock:
        v = [i for i in _timers if i["at"].isoformat() == at]
        for i in v:
            i["timer"].cancel()
            _timers.remove(i)
        if v:
            _persist()
    return bool(v)


def add_command(at: datetime, komut: str, from_phone: bool = False, onayli: bool = False) -> None:
    """`at` gelince çalışacak yönlendirici komutu (router/zamanli.py). onayli: Deniz kurarken "evet" dedi, vaktinde sorulmaz."""
    with _timer_lock:
        _arm({"at": at, "text": komut, "komut": komut, "from_phone": from_phone, "onayli": onayli})
        _persist()
    geri.kaydet("zamanlayıcı", f"#zaman:{at.isoformat()}")


def cancel_commands(uyar) -> list[str]:
    """uyar(komut) doğru olan gecikmeli komutları iptal eder; iptal edilenleri döndürür."""
    with _timer_lock:
        v = [i for i in _timers if i.get("komut") and uyar(i["komut"])]
        for i in v:
            i["timer"].cancel()
            _timers.remove(i)
        if v:
            _persist()
    return [i["komut"] for i in v]


def restore_timers() -> int:
    """Servis açılınca: kayıtlı hatırlatmaları yeniden kurar; kapalıyken vakti geçenler (12 saate kadar) hemen söylenir."""
    from jarvis.storage.db import kv_get

    try:
        rows = json.loads(kv_get(_TIMER_KEY) or "[]")
    except ValueError:
        rows = []
    n = 0
    with _timer_lock:
        for r in rows:
            try:
                item = {"at": datetime.fromisoformat(r["at"]), "text": str(r["text"]), "from_phone": bool(r.get("from_phone"))}
                if r.get("komut"):
                    item.update(komut=str(r["komut"]), onayli=bool(r.get("onayli")))
            except (KeyError, ValueError, TypeError):
                continue
            if datetime.now() - item["at"] > LATE_LIMIT:
                continue
            _arm(item)
            n += 1
        _persist()
    if n:
        log.info("%d hatırlatma geri yüklendi", n)
    return n


def tick_timers() -> None:
    """Uyku sırasında threading.Timer'ın saati durur: uyanınca vakti geçmişleri bu çalar (dakikada bir)."""
    with _timer_lock:
        due = [i for i in _timers if datetime.now() - i["at"] > timedelta(seconds=5)]
    for i in due:
        i["timer"].cancel()
        _fire(i)


def cancel_timers() -> int:
    with _timer_lock:
        n = len(_timers)
        for item in _timers:
            item["timer"].cancel()
        _timers.clear()
        _persist()
    return n


def timers() -> list[dict]:
    return sorted(_timers, key=lambda i: i["at"])


# --- Hava durumu (Open-Meteo: ücretsiz, anahtarsız) ------------------------------------------------------
_WMO = {0: "açık", 1: "çoğunlukla açık", 2: "parçalı bulutlu", 3: "kapalı", 45: "sisli", 48: "sisli",
        51: "hafif çiseleyen", 53: "çiseleyen", 55: "yoğun çiseleyen", 61: "hafif yağmurlu", 63: "yağmurlu",
        65: "sağanak yağmurlu", 66: "dondurucu yağmurlu", 67: "dondurucu yağmurlu", 71: "hafif karlı", 73: "karlı",
        75: "yoğun karlı", 77: "kar taneli", 80: "hafif sağanaklı", 81: "sağanaklı", 82: "şiddetli sağanaklı",
        85: "kar sağanaklı", 86: "yoğun kar sağanaklı", 95: "gök gürültülü", 96: "dolu ihtimalli fırtınalı",
        99: "dolu ihtimalli fırtınalı"}


def _hava_al(c) -> dict:
    q = urllib.parse.urlencode({
        "latitude": c.weather_lat, "longitude": c.weather_lon, "timezone": "Europe/Istanbul", "forecast_days": 2,
        "current": "temperature_2m,weather_code", "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
                                                            "precipitation_probability_max"})
    with urllib.request.urlopen("https://api.open-meteo.com/v1/forecast?" + q, timeout=10) as r:  # noqa: S310
        data = json.load(r)
    from jarvis.storage.db import kv_set
    current = data.get("current", {})
    if "temperature_2m" in current:
        desc = _WMO.get(current.get("weather_code"), "")
        kv_set("haber_hava", json.dumps([time.time(), f"{c.weather_city}  {round(current['temperature_2m'])}°  {desc}"]))
    return data


_hava: tuple[float, dict | None] = (-1e9, None)


def hava_ozet() -> dict | None:
    """HUD köşesi için bugünün havası; 20 dakikada bir alınır, alınamazsa 5 dakika sonra yeniden denenir."""
    global _hava
    from jarvis.config import load_config

    if time.monotonic() - _hava[0] > 1200:
        c = load_config().pc
        try:
            d = _hava_al(c)
            g = d["daily"]
            _hava = (time.monotonic(), {"sehir": c.weather_city, "derece": round(d["current"]["temperature_2m"]),
                                        "durum": _WMO.get(d["current"]["weather_code"], ""), "dusuk": round(g["temperature_2m_min"][0]),
                                        "yuksek": round(g["temperature_2m_max"][0]), "yagis": g["precipitation_probability_max"][0] or 0})
        except Exception:  # noqa: BLE001 - internet yoksa eskisi kalır
            _hava = (time.monotonic() - 900, _hava[1])
    return _hava[1]


def weather(day: int = 0) -> str:
    """day: 0 bugün, 1 yarın. Konum config `[pc] weather_*` (varsayılan İzmir)."""
    from jarvis.config import load_config

    c = load_config().pc
    d = _hava_al(c)
    daily = d["daily"]
    desc = _WMO.get(daily["weather_code"][day], "")
    hi, lo = round(daily["temperature_2m_max"][day]), round(daily["temperature_2m_min"][day])
    rain = daily.get("precipitation_probability_max", [None, None])[day]
    rain_s = f", yağış ihtimali yüzde {rain}" if rain is not None and rain >= 20 else ""
    if day == 0:
        now = round(d["current"]["temperature_2m"])
        return f"{c.weather_city}'de şu an {now} derece, bugün {desc}; en yüksek {hi}, en düşük {lo}{rain_s}."
    return f"Yarın {c.weather_city}'de {desc}; en yüksek {hi}, en düşük {lo} derece{rain_s}."


def giyim(day: int = 0) -> str:
    """"Mont giyeyim mi": önce karar, sonra dayandığı hava. Ölçü günün en yükseği ile en düşüğünün ortası."""
    from jarvis.config import load_config

    c = load_config().pc
    d = _hava_al(c)
    g = d["daily"]
    hi, lo = round(g["temperature_2m_max"][day]), round(g["temperature_2m_min"][day])
    yagis = (g.get("precipitation_probability_max") or [None, None])[day] or 0
    orta = (hi + lo) / 2
    ne = ("Kalın mont giy" if orta < 8 else "Mont giy" if orta < 14 else "Ceket ya da hırka yeter" if orta < 20 else
          "Mont gerekmez, akşam için ince bir şey al" if orta < 25 else "Mont gerekmez, ince giyin")
    return f"{ne}{', şemsiye de al' if yagis >= 50 else ''}. {'Yarın' if day else 'Bugün'} {c.weather_city}'de en yüksek {hi}, en düşük {lo} derece" \
           + (f", yağış ihtimali yüzde {yagis}." if yagis >= 20 else ".")


# --- Pencereler: açıksa öne getir, monitöre yerleştir (16 Ara, Deniz: "yan monitöre Spotify'ı aç") ---------------
HUD_TITLE = "Jarvis"  # HUD penceresi (Edge --app) hiçbir zaman taşınmaz/öne getirilmez


def find_window(spoken: str) -> tuple[str, int] | None:
    """Söylenen uygulamanın açık ana penceresi: (görünen ad, hwnd)."""
    from jarvis.agent import apps
    from jarvis.modules import pc

    hit = apps.resolve(spoken)
    names = {hit[0]} if hit else set()
    names |= {apps.ALIASES.get(c, c) for c in apps._candidates(spoken)}
    for hwnd, title, exe in apps._windows():
        # NEVER_CLOSE kapatmayı engeller; taşıma/öne getirme Claude masaüstünde de çalışmalı (claude.exe)
        if title == HUD_TITLE or (exe in apps.NEVER_CLOSE and exe != "claude.exe") or not pc._is_main_window(hwnd):
            continue
        if any(apps._matches(n, title, exe) for n in names):
            return (apps.display(hit[0]) if hit else spoken), hwnd
    return None


@real_effect(None)
def bring_existing(spoken: str):
    """Uygulama zaten açıksa penceresini öne getirir (yeni pencere açmadan): `apps.Acilis` ("onde" | "arkada") ya da None."""
    from jarvis.agent import apps, winio

    w = find_window(spoken)
    if not w:
        return None
    return apps.Acilis(w[0], "onde" if winio.bring_to_front(w[1]) else "arkada")


@real_effect(None)
def pencere_boyut(spoken: str, nasil: int) -> str | None:
    """Adı söylenen pencereyi küçültür (6) ya da büyütür (3) → görünen ad; açık değilse None."""
    from jarvis.agent import winio

    w = find_window(spoken)
    if not w:
        return None
    winio.user32.ShowWindow(w[1], nasil)
    return w[0]


def monitor_key(word: str) -> str | None:
    """Söylenen monitör → "ana" (birincil) | "yan"; tek monitör varsa None."""
    from jarvis.modules import pc

    mons = pc.monitors()
    if len(mons) < 2:
        return None
    if word in ("sol", "sağ"):
        side = min(mons, key=lambda m: m["work"][0]) if word == "sol" else max(mons, key=lambda m: m["work"][0])
        return "ana" if side["primary"] else "yan"
    if word in ("öbür", "diğer", "öteki"):
        return "diğer"  # pencerenin şu an olmadığı monitör (place çözer)
    return "yan" if word in ("yan", "ikinci", "2") else "ana"


def _monitor_of(hwnd: int) -> str:
    """Pencerenin bulunduğu monitör: "ana" | "yan"."""
    import ctypes
    from ctypes import wintypes

    from jarvis.modules import pc

    r = wintypes.RECT()
    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(r))
    cx, cy = (r.left + r.right) // 2, (r.top + r.bottom) // 2
    for m in pc.monitors():
        left, top, right, bottom = m["work"]
        if left <= cx < right and top <= cy < bottom:
            return "ana" if m["primary"] else "yan"
    return "ana"


@real_effect(None)
def place(spoken: str, monitor: str) -> tuple[str, str] | None:
    """Uygulamayı/siteyi o monitörde gösterir: açıksa penceresi taşınır, değilse açılıp taşınır.
    monitor: "ana" | "yan" | "diğer" (penceresinin olmadığı monitör). (ad, monitör) ya da None;
    monitör boşsa uygulama başladı ama penceresi görülmedi."""
    from jarvis.agent import apps, winio
    from jarvis.modules import pc

    w = find_window(spoken)
    onceki = _monitor_of(w[1]) if w else None
    if monitor == "diğer":
        monitor = "yan" if not w or _monitor_of(w[1]) == "ana" else "ana"
    mon = pc.pick_monitor(monitor)
    for c in apps._candidates(spoken):
        if c in SITES and not w:
            return (c.capitalize(), monitor) if pc.open_url(SITES[c], monitor) else None
    if not w:
        before = {h for h, _t, _e in apps._windows()}
        acilan = apps.open_app(spoken, focus=False)
        if not acilan:
            return None
        name = acilan.ad
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and not (w := find_window(spoken)):
            time.sleep(0.4)
        if not w:  # adı başlıkta geçmeyen pencere: yeni açılan ilk ana pencere
            new = [h for h, _t, e in apps._windows() if h not in before and e not in apps.NEVER_CLOSE]
            w = (name, new[0]) if new else None
        if not w:
            return name, ""
        time.sleep(0.5)  # pencere kendi boyutunu ayarlasın
    if mon:
        pc.move_to_monitor(w[1], mon)
    if onceki is None:
        geri.kaydet("pencere", f"{spoken} kapat")
    elif onceki != monitor:
        geri.kaydet("pencere", f"{spoken} {'ana' if onceki == 'ana' else 'yan'} monitöre taşı")
    winio.bring_to_front(w[1])
    return w[0], monitor
