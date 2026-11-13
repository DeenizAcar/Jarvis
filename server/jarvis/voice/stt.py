"""Konuşmayı yazıya çevirir: faster-whisper (brief §6).

GPU varsa CUDA (float16), yoksa ya da CUDA açılamazsa CPU (int8). Model ilk kullanımda
`%LOCALAPPDATA%\\Jarvis\\models` altına iner ve bellekte kalır.
"""

from __future__ import annotations

import importlib.util
import io
import logging
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from jarvis.config import LOCAL_DIR, load_config

log = logging.getLogger("jarvis.stt")
MODELS_DIR = LOCAL_DIR / "models"
# Whisper'ın özel adları doğru yazması için ipucu.
HOTWORDS = "Jarvis OBS IEULearn Spotify YouTube TikTok"

_model = None
_device = ""
_lock = threading.Lock()
_dlls_added = False


class SttError(RuntimeError):
    pass


@dataclass
class Transcript:
    text: str
    audio_seconds: float
    took_ms: int
    device: str


def _add_cuda_dlls() -> None:
    """nvidia-cublas-cu12 / nvidia-cudnn-cu12 tekerleklerindeki DLL'leri bulunabilir yapar."""
    global _dlls_added
    if _dlls_added or os.name != "nt":
        return
    _dlls_added = True
    for mod in ("nvidia.cublas", "nvidia.cudnn"):
        try:
            spec = importlib.util.find_spec(mod)
        except ModuleNotFoundError:
            continue
        if spec and spec.submodule_search_locations:
            d = Path(list(spec.submodule_search_locations)[0]) / "bin"
            if d.is_dir():
                os.add_dll_directory(str(d))
                os.environ["PATH"] = str(d) + os.pathsep + os.environ.get("PATH", "")


def _load(device: str):
    from faster_whisper import WhisperModel

    cfg = load_config().voice
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    started = time.monotonic()
    if device == "cuda":
        _add_cuda_dlls()
    model = WhisperModel(cfg.stt_model, device=device,
                         compute_type="float16" if device == "cuda" else "int8",
                         download_root=str(MODELS_DIR))
    log.info("Whisper yüklendi: %s / %s (%.1f sn)", cfg.stt_model, device, time.monotonic() - started)
    return model


def _ensure(force_cpu: bool = False):
    global _model, _device
    if _model is not None and not (force_cpu and _device != "cpu"):
        return _model
    want = load_config().voice.stt_device
    order = ["cpu"] if (force_cpu or want == "cpu") else (["cuda"] if want == "cuda" else ["cuda", "cpu"])
    last: Exception | None = None
    for device in order:
        try:
            _model, _device = _load(device), device
            return _model
        except Exception as e:  # CUDA yok / DLL eksik / bellek yetmedi
            log.warning("Whisper %s ile açılamadı: %s", device, e)
            last = e
    raise SttError(f"Ses tanıma modeli yüklenemedi: {last}")


def _run(model, data: bytes) -> tuple[str, float]:
    segments, info = model.transcribe(
        io.BytesIO(data), language="tr", beam_size=5, vad_filter=True,
        condition_on_previous_text=False, hotwords=HOTWORDS,
    )
    return " ".join(s.text.strip() for s in segments).strip(), float(info.duration)


def transcribe(data: bytes) -> Transcript:
    """Ses dosyası baytlarını (m4a, mp3, wav, ogg…) Türkçe metne çevirir. Konuşma yoksa text boş."""
    with _lock:
        started = time.monotonic()
        model = _ensure()
        try:
            text, seconds = _run(model, data)
        except Exception as e:
            # CUDA modeli yüklenip ilk çalıştırmada patlayabilir (ör. cuDNN DLL'i): CPU ile bir kez dene.
            if _device == "cuda" and load_config().voice.stt_device == "auto" and _looks_like_cuda(e):
                log.warning("CUDA ile çözümleme başarısız (%s); CPU'ya geçiliyor.", e)
                text, seconds = _run(_ensure(force_cpu=True), data)
            else:
                raise SttError(f"Ses çözümlenemedi: {e}") from e
        return Transcript(text, seconds, int((time.monotonic() - started) * 1000), _device)


def _looks_like_cuda(e: Exception) -> bool:
    t = str(e).lower()
    return any(k in t for k in ("cuda", "cudnn", "cublas", "dll", "library"))


def warmup() -> None:
    """Sunucu açılırken modeli arka planda yükler; ilk sesli komut beklemez."""
    try:
        import numpy as np

        with _lock:
            model = _ensure()
            # İlk çözümleme CUDA/cuDNN'i ısıtır (~6 sn); bunu gerçek komut beklemesin.
            noise = (np.random.default_rng(0).standard_normal(16000) * 0.01).astype("float32")
            list(model.transcribe(noise, language="tr", beam_size=1, vad_filter=False)[0])
            # VAD modelini de yükle
            list(model.transcribe(noise, language="tr", beam_size=1, vad_filter=True)[0])
        log.info("Whisper hazır (%s).", _device)
    except Exception as e:
        log.warning("Whisper ön yükleme başarısız: %s", e)


def status() -> dict:
    return {"model": load_config().voice.stt_model, "loaded": _model is not None, "device": _device or None}
