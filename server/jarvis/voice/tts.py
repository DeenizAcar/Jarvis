"""Yazıyı sese çevirir: ElevenLabs → edge-tts (brief §6). Piper ertelendi.

ElevenLabs kotasını korumak için:
- Her üretilen ses metnin özetiyle önbelleğe alınır (aynı cümle bir daha kredi harcamaz).
- Kullanım API'den okunur; `quota_switch_ratio`'ya (varsayılan %90) gelince edge-tts'e geçilir
  ve Deniz'e dönem başına bir kez bildirim gider.
- ElevenLabs hata verirse o istek edge-tts ile karşılanır, kısa süre tekrar denenmez.

API anahtarı keyring'de (`elevenlabs_api_key`); log'a ve hata mesajına yazılmaz.
"""

from __future__ import annotations

import functools
import asyncio
import hashlib
import json
import logging
import re
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from jarvis.config import LOCAL_DIR, VoiceConfig, load_config
from jarvis.secrets import get_secret
from jarvis.storage.db import kv_get, kv_set

log = logging.getLogger("jarvis.tts")
CACHE_DIR = LOCAL_DIR / "tts_cache"
CACHE_MAX_FILES = 400
MIN_AUDIO = 256         # bayt: bundan kısa "mp3" boş/bozuktur, önbelleğe girmez
API = "https://api.elevenlabs.io/v1"
MIME = "audio/mpeg"
_USAGE_TTL = 600        # sn: kullanım bilgisi bu kadar süre bellekte tutulur
_FAIL_COOLDOWN = 120    # sn: ElevenLabs hata verince bu kadar süre denenmez
_QUOTA_NOTIFIED_KEY = "tts_quota_notified"

# Metin başına kilit (16 Ara test raporu, hata 20): tek genel kilit varken bir ElevenLabs isteği sürerken
# önbellekteki hazır sesler bile bekliyordu. Aynı metin yine tek kez üretilir (çift kredi harcanmaz).
_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


def _text_lock(text: str) -> threading.Lock:
    with _locks_guard:
        if len(_locks) > 500:
            for k in [k for k, v in _locks.items() if not v.locked()]:
                del _locks[k]
        return _locks.setdefault(text, threading.Lock())
_usage: dict | None = None
_usage_at = 0.0
_failed_at = 0.0
_last_error: str | None = None


class TtsError(RuntimeError):
    pass


@dataclass
class Speech:
    audio: bytes
    engine: str  # "elevenlabs" | "edge"
    cached: bool = False
    mime: str = MIME


def clean(text: str) -> str:
    """Sesli okunmayacak biçimleme işaretlerini temizler (markdown, link)."""
    from jarvis.voice.speech_text import strip_markup

    return strip_markup(text)


# ── Önbellek ─────────────────────────────────────────────────────────────────
def _cache_path(engine: str, cfg: VoiceConfig, text: str):
    ident = (f"{cfg.elevenlabs_voice_id}|{cfg.elevenlabs_model}|{cfg.elevenlabs_speed}"
             if engine == "elevenlabs" else f"{cfg.edge_voice}|{cfg.edge_rate}")
    digest = hashlib.sha256(f"{ident}|{text}".encode("utf-8")).hexdigest()[:32]
    return CACHE_DIR / f"{engine}-{digest}.mp3"


def _cache_put(path, audio: bytes) -> None:
    """Önbelleğe yazar. Disk doluysa/dosya kilitliyse sadece loglar: üretilmiş (parası ödenmiş) ses yine çalınır.
    Geçici dosya + yer değiştirme: yarım yazılmış mp3 önbellekte kalıp hep bozuk çalmasın."""
    if len(audio) < MIN_AUDIO:
        return
    tmp = path.with_suffix(f".{threading.get_ident()}.tmp")
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        tmp.write_bytes(audio)
        tmp.replace(path)
        files = sorted(CACHE_DIR.glob("*.mp3"), key=lambda p: p.stat().st_mtime)
        for old in files[:-CACHE_MAX_FILES]:
            old.unlink(missing_ok=True)
    except OSError as e:
        log.warning("Ses önbelleğe yazılamadı: %s", e)
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


def _cache_get(path) -> bytes | None:
    try:
        audio = path.read_bytes()
        if len(audio) < MIN_AUDIO:  # boş/bozuk kayıt: yeniden üret
            path.unlink(missing_ok=True)
            return None
        path.touch()  # sık kullanılanlar silinmesin
        return audio
    except OSError:
        return None


# ── ElevenLabs ───────────────────────────────────────────────────────────────
def _request(path: str, key: str, payload: dict | None = None, timeout: float = 20) -> bytes:
    req = urllib.request.Request(API + path, headers={"xi-api-key": key, "Accept": "*/*"})
    if payload is not None:
        req.data = json.dumps(payload).encode("utf-8")
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:300]
        try:
            d = json.loads(detail).get("detail")
            detail = d.get("status") or d.get("message") if isinstance(d, dict) else str(d)
        except (json.JSONDecodeError, AttributeError):
            pass
        raise TtsError(f"ElevenLabs HTTP {e.code}: {detail}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise TtsError(f"ElevenLabs'e ulaşılamadı: {e}") from None


def elevenlabs_usage(force: bool = False) -> dict | None:
    """{"used", "limit", "resets_at"}; anahtar yoksa ya da okunamıyorsa None."""
    global _usage, _usage_at
    key = get_secret("elevenlabs_api_key")
    if not key:
        return None
    # Okunamadıysa da (None) bir süre yeniden sorma: her cümle 10 sn'lik zaman aşımını beklemesin
    ttl = _USAGE_TTL if _usage is not None else _FAIL_COOLDOWN
    if not force and _usage_at and time.monotonic() - _usage_at < ttl:
        return _usage
    try:
        d = json.loads(_request("/user/subscription", key, timeout=10))
        _usage = {"used": int(d["character_count"]), "limit": int(d["character_limit"]),
                  "resets_at": d.get("next_character_count_reset_unix")}
    except (TtsError, KeyError, ValueError, TypeError) as e:
        log.warning("ElevenLabs kullanımı okunamadı: %s", e)
        _usage = None
    _usage_at = time.monotonic()
    return _usage


def _over_quota(cfg: VoiceConfig, extra_chars: int) -> bool:
    u = elevenlabs_usage()
    if not u or not u["limit"]:
        return False  # okunamıyorsa dene; kota biterse API hata verir, yedeğe düşülür
    if (u["used"] + extra_chars) / u["limit"] < cfg.quota_switch_ratio:
        return False
    period = str(u.get("resets_at") or "")
    if kv_get(_QUOTA_NOTIFIED_KEY) != period:
        kv_set(_QUOTA_NOTIFIED_KEY, period)
        try:
            from jarvis.notify import outbox

            outbox.push("ElevenLabs kotası dolmak üzere",
                     f"Aylık kredinin %{int(cfg.quota_switch_ratio * 100)}'ı kullanıldı "
                     f"({u['used']}/{u['limit']}). Dönem sonuna kadar yedek sesle konuşacağım.", "sistem")
        except Exception as e:
            log.warning("Kota bildirimi gönderilemedi: %s", e)
    return True


def _elevenlabs(text: str, cfg: VoiceConfig, key: str) -> bytes:
    payload: dict = {"text": text, "model_id": cfg.elevenlabs_model}
    if cfg.elevenlabs_model.endswith("v2_5"):
        payload["language_code"] = "tr"  # sadece v2.5 modelleri kabul ediyor
    if cfg.elevenlabs_speed != 1.0:
        payload["voice_settings"] = {"speed": cfg.elevenlabs_speed}
    audio = _request(f"/text-to-speech/{cfg.elevenlabs_voice_id}?output_format=mp3_44100_128", key, payload)
    if len(audio) < MIN_AUDIO:
        raise TtsError("ElevenLabs boş ses döndürdü.")
    if _usage is not None:
        _usage["used"] += len(text)  # bir sonraki okumaya kadar yaklaşık takip
    return audio


# ── edge-tts (yedek 1) ───────────────────────────────────────────────────────
def _edge(text: str, cfg: VoiceConfig) -> bytes:
    import edge_tts

    async def run() -> bytes:
        out = bytearray()
        async for chunk in edge_tts.Communicate(text, cfg.edge_voice, rate=cfg.edge_rate).stream():
            if chunk["type"] == "audio":
                out += chunk["data"]
        return bytes(out)

    try:
        audio = asyncio.run(run())
    except Exception as e:
        raise TtsError(f"edge-tts başarısız: {e}") from None
    if not audio:
        raise TtsError("edge-tts boş ses döndürdü.")
    return audio


# ── Dışa açık ────────────────────────────────────────────────────────────────
def synthesize(text: str, kalin: bool | None = None) -> Speech:
    """Metni seslendirir (Ultron modunda kalın sesle). Engelleyen çağrı: asyncio.to_thread ile kullan."""
    sp = _duz(text)
    from jarvis.modules import ultron

    if not (ultron.aktif() if kalin is None else kalin):  # kalin: kapışmada satır satır seçilir
        return sp
    from jarvis.voice import efekt

    path = CACHE_DIR / f"ultron-{hashlib.sha256(efekt.SURUM.encode() + sp.audio).hexdigest()[:32]}.mp3"
    if (hit := _cache_get(path)) is not None:
        return Speech(hit, sp.engine, cached=True)
    try:
        ses = efekt.ultron(sp.audio)
    except Exception as e:  # noqa: BLE001 - efekt olmazsa düz ses, sessizlikten iyidir
        log.warning("Ultron sesi yapılamadı: %s", e)
        return sp
    _cache_put(path, ses)
    return Speech(ses, sp.engine)


_BITIS = re.compile(r"(?<=[.!?…])\s+(?=[A-ZÇĞİÖŞÜ0-9\"“])")


def parcala(text: str) -> list[str]:
    """Uzun cevabı cümlelere böler: ilk cümle ~0,6 sn'de hazır, tamamı 1,7 sn sürüyordu (25 Ara). Kısa metin tek parça."""
    text = clean(text)
    if len(text) < 70:
        return [text]
    out: list[str] = []
    for c in _BITIS.split(text):
        # Kısaltma/sıra sayısı ("3. madde", "Dr. X") ya da çok kısa cümle öncekine yapışır; ilk parça kısa kalsın
        if out and (len(out[-1]) < 25 or re.search(r"(?:^|\s)(?:\d{1,3}|\w{1,3})\.$", out[-1]) or len(out) > 1 and len(out[-1]) + len(c) < 220):
            out[-1] += " " + c
        else:
            out.append(c)
    return out


def hazirla(text: str, kalin: bool | None = None) -> None:
    try:
        synthesize(text, kalin)
    except TtsError:
        pass


def _duz(text: str) -> Speech:
    global _failed_at, _last_error
    from jarvis.voice.speech_text import for_speech

    text = for_speech(clean(text))  # ders takma adları + saatler yazıyla
    if not text:
        raise TtsError("Seslendirilecek metin yok.")
    cfg = load_config().voice

    with _text_lock(text):
        key = get_secret("elevenlabs_api_key") if cfg.tts_engine == "elevenlabs" else None
        if key:
            path = _cache_path("elevenlabs", cfg, text)
            if (hit := _cache_get(path)) is not None:
                return Speech(hit, "elevenlabs", cached=True)
            cooling = time.monotonic() - _failed_at < _FAIL_COOLDOWN and _failed_at > 0
            if not cooling and not _over_quota(cfg, len(text)):
                try:
                    audio = _elevenlabs(text, cfg, key)
                    _cache_put(path, audio)
                    _last_error = None
                    return Speech(audio, "elevenlabs")
                except TtsError as e:
                    _failed_at, _last_error = time.monotonic(), str(e)
                    log.warning("%s → edge-tts'e düşülüyor.", e)

        path = _cache_path("edge", cfg, text)
        if (hit := _cache_get(path)) is not None:
            return Speech(hit, "edge", cached=True)
        audio = _edge(text, cfg)
        _cache_put(path, audio)
        return Speech(audio, "edge")


ENVELOPE_FPS = 30


@functools.lru_cache(maxsize=32)
def envelope(audio: bytes) -> list[float]:
    """Sesin kare başına (30 fps) yüksekliği, 0..1. HUD konuşma animasyonu için."""
    import io

    import numpy as np
    from faster_whisper.audio import decode_audio

    try:
        pcm = decode_audio(io.BytesIO(audio), sampling_rate=16000)
    except Exception as e:
        raise TtsError(f"Ses çözülemedi: {e}") from None
    hop = 16000 // ENVELOPE_FPS
    n = len(pcm) // hop
    if n == 0:
        return []
    rms = np.sqrt((pcm[: n * hop].reshape(n, hop) ** 2).mean(axis=1))
    peak = float(np.percentile(rms, 95)) or 1.0
    return [round(float(v), 3) for v in np.clip(rms / peak, 0, 1)]


def status() -> dict:
    cfg = load_config().voice
    has_key = bool(get_secret("elevenlabs_api_key"))
    return {
        "engine": cfg.tts_engine,
        "elevenlabs_key": has_key,
        "elevenlabs_usage": elevenlabs_usage() if has_key else None,
        "elevenlabs_last_error": _last_error,
        "fallback": "edge",
    }
