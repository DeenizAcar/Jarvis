"""Spotify kontrolü: masaüstü uygulamasının arayüzü üzerinden (API ve giriş yok; Deniz'in kararı, 14 Kas).

`scripts/spotify-ui.ps1` Spotify penceresindeki düğmelere UI Automation ile basar (fare oynamaz):
sol kitaplıktaki "Çal: <liste>" düğmeleri, oynatıcının Çal/Duraklat/Sonraki/Önceki düğmeleri.
Spotify kapalıysa açılır. Sadece PC'de çalar (telefona aktarma API isterdi).
Arama ("Tarkan çal"): `spotify:search:` adresiyle arama sayfası açılır, ilk sonucun Çal düğmesine basılır.
Ses: uygulamanın kendi ses çubuğu (`volume`); Windows sesine dokunulmaz.
"""

from __future__ import annotations

from jarvis.testguard import real_effect, testing
import difflib
import logging
import os
import subprocess
import threading
import time
import urllib.parse
from dataclasses import dataclass

from jarvis.config import SERVER_DIR, load_config
from jarvis.modules import geri

log = logging.getLogger("jarvis.spotify")
SCRIPT = SERVER_DIR.parent / "scripts" / "spotify-ui.ps1"
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_lock = threading.Lock()
_cache: tuple[float, list[str]] | None = None


class SpotifyError(Exception):
    pass


@dataclass
class Result:
    ok: bool
    text: str


def configured() -> bool:
    """Spotify masaüstü uygulaması kurulu mu (giriş/anahtar gerekmez)."""
    return True


@real_effect([])
def _run(*args: str, timeout: int = 40) -> list[str]:
    with _lock:
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                                "-File", str(SCRIPT), *args],
                               capture_output=True, timeout=timeout, creationflags=_NO_WINDOW)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise SpotifyError(f"Spotify'a ulaşamadım ({e}).") from None
    lines = r.stdout.decode("utf-8", "replace").strip().splitlines()
    if lines and lines[-1].startswith("ERR "):
        log.warning("spotify-ui %s: %s", args, lines[-1])
        raise SpotifyError(_human(lines[-1][4:]))
    if r.returncode != 0 or (args[:1] in (("cal",), ("tus",)) and not lines):
        # Betik yarıda öldüyse (politika, UIA hatası) eskiden "Çalıyor" deniyordu
        log.warning("spotify-ui %s: çıkış %s, %s", args, r.returncode, r.stderr.decode("utf-8", "replace")[-300:])
        raise SpotifyError("Spotify'a ulaşamadım.")
    return lines


def _human(err: str) -> str:
    if "penceresi yok" in err:
        return "Spotify açılamadı."
    if err == "kapali":
        return "Spotify açık değil."
    if "ses cubugu" in err:
        return "Spotify'ın ses çubuğunu bulamadım."
    if "bulunamadi" in err:
        return "Spotify'da o listeyi bulamadım."
    if "okunamadi" in err:
        return "Spotify'ın ekranını okuyamadım; pencere açık mı?"
    return "Spotify'da bir sorun çıktı."


def playlists(refresh: bool = False) -> list[str]:
    global _cache
    if _cache and not refresh and time.time() - _cache[0] < 600:
        return _cache[1]
    names = [ln[5:] for ln in _run("listeler") if ln.startswith("LIST ")]
    _cache = (time.time(), names)
    return names


def _norm(text: str) -> str:
    from jarvis.router.intents import normalize

    return normalize(text)


def _known() -> list[str]:
    """Şimdiye kadar kitaplıkta görülen tüm adlar (liste sanal: her seferinde sadece ekrandakiler okunur)."""
    import json

    from jarvis.storage.db import kv_get

    return json.loads(kv_get("spotify_known") or "[]")


def _remember(names: list[str]) -> None:
    import json

    from jarvis.storage.db import kv_set

    known = _known()
    merged = known + [n for n in names if n not in known]
    if merged != known:
        kv_set("spotify_known", json.dumps(merged[-300:], ensure_ascii=False))


def find_playlist(query: str) -> str | None:
    """Bilinen adlar + takma adlar içinde eşleşme. Bulunamazsa None (çağıran yine de adı deneyebilir:
    betik kitaplığın filtre kutusunda arar)."""
    aliases = {_norm(k): v for k, v in load_config().spotify.aliases.items()}
    q = _norm(query)
    q = _norm(aliases.get(q, q))
    for refresh in (False, True):
        current = playlists(refresh)
        _remember(current)
        names = {_norm(n): n for n in _known() + current}
        if q in names:
            return names[q]
        part = [n for k, n in names.items() if q and (q in k.split() or k.startswith(q + " "))]
        if len(part) == 1:
            return part[0]
        close = difflib.get_close_matches(q, list(names), n=1, cutoff=0.75)
        if close:
            return names[close[0]]
    return None


def _safe(fn):
    def wrapper(*a, **kw) -> Result:
        try:
            return fn(*a, **kw)
        except SpotifyError as e:
            return Result(False, str(e))
    wrapper.__name__ = fn.__name__
    return wrapper


@_safe
def play(query: str, where: str | None = None, playlist_only: bool = False) -> Result:
    if where == "telefon":
        return Result(False, "Telefonda çalamıyorum, sadece PC'de. PC'de çalmamı istersen söyle.")
    geri.kaydet("müzik", "müziği durdur")
    name = find_playlist(query)
    if name:
        _run("cal", name)
        return Result(True, f"{name} çalıyor.")
    # Ekranda görünmeyen bir liste olabilir: adı kitaplık filtresinde dene (Türkçe büyük harfle)
    guess = " ".join(w[:1].upper() + w[1:] for w in query.split())
    try:
        _run("cal", guess)
        return Result(True, f"{guess} çalıyor.")
    except SpotifyError:
        pass
    if playlist_only:
        return Result(False, f"“{query}” adında bir çalma listen yok.")
    if testing():
        return Result(True, f"{query} çalıyor.")
    os.startfile("spotify:search:" + urllib.parse.quote(query))  # noqa: S606
    time.sleep(3)
    before = set(playlists())
    for _ in range(6):
        lines = _run("listeler")
        new = [ln[5:] for ln in lines if ln.startswith("LIST ") and ln[5:] not in before]
        if new:
            # En üstteki sonucun (sanatçı) Çal düğmesi ağaçta yok; adında aranan kelime geçeni seç
            # ("Tarkan" → "Tarkan Radyosu"), yoksa ilk sonuç.
            q = _norm(query)
            pick = next((n for n in new if q in _norm(n)), new[0])
            _run("cal", pick)
            return Result(True, f"{pick} çalıyor.")
        time.sleep(1)
    return Result(False, f"Spotify'da “{query}” aramasını açtım ama çalacak bir sonuç bulamadım.")


@_safe
def resume(where: str | None = None) -> Result:
    out = _run("tus", "cal")
    if out[-1:] != ["ALREADY"]:
        geri.kaydet("müzik", "müziği durdur")
    return Result(True, "Zaten çalıyor." if out[-1:] == ["ALREADY"] else "Devam ediyor.")


@_safe
def pause() -> Result:
    out = _run("tus", "duraklat")
    if out[-1:] != ["ALREADY"]:
        geri.kaydet("müzik", "müziği devam ettir")
    return Result(True, "Zaten durmuş." if out[-1:] == ["ALREADY"] else "Durdurdum.")


@_safe
def skip(previous: bool = False) -> Result:
    _run("tus", "onceki" if previous else "sonraki")
    geri.kaydet("şarkı", "sonraki şarkı" if previous else "önceki şarkı")
    return Result(True, "Önceki şarkı." if previous else "Geçtim.")


@_safe
def volume(percent: int | None = None, delta: int = 0) -> Result:
    """Spotify'ın KENDİ ses çubuğu. Windows sesine asla dokunma: Deniz orayı hep en yüksekte tutar (25 Ara)."""
    out = _run("ses", str(max(0, min(100, percent))) if percent is not None else f"{'a' if delta >= 0 else 'e'}{abs(delta)}")
    p = out[-1].split() if out and out[-1].startswith("SES ") else []
    v = p[1] if len(p) > 1 else None
    if len(p) > 2 and p[2] != v:
        geri.kaydet("ses", f"sesi yüzde {p[2]} yap")
    if v is None:
        return Result(testing(), "Spotify'ın sesi ayarlandı." if testing() else "Spotify'ın sesini ayarlayamadım.")
    return Result(True, f"Spotify'ın sesi yüzde {v}.")


@_safe
def shuffle(on: bool) -> Result:
    return Result(False, "Karıştırmayı henüz ayarlayamıyorum, Spotify'dan açabilirsin.")


@_safe
def transfer(where: str) -> Result:
    return Result(False, "Müziği cihazlar arasında taşıyamıyorum; sadece PC'de çalabiliyorum.")


@_safe
def now_playing() -> Result:
    out = _run("durum")
    line = out[-1] if out else ""
    if line.startswith("PLAYING "):
        return Result(True, line[8:].replace(" tarafından ", ", ") + ".")
    return Result(True, "Şu an bir şey çalmıyor.")


def calan() -> tuple[str, str] | None:
    """(sanatçı, şarkı): çalarken pencere başlığı "Sanatçı - Şarkı" olur. Çalmıyorsa/kapalıysa None. Pencereye dokunmaz, ucuz."""
    from jarvis.modules import pc

    return None if testing() else basliktan(pc.titles_of("spotify.exe"))


def basliktan(basliklar: list[str]) -> tuple[str, str] | None:
    for b in basliklar:
        ad, tire, sarki = b.partition(" - ")
        if tire and ad and sarki and not ad.lower().startswith("spotify"):
            return ad.strip(), sarki.strip()
    return None
