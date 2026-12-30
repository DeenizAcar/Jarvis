"""Konuşmayı yazıya çevirir: faster-whisper (brief §6).

GPU varsa CUDA (float16), yoksa ya da CUDA açılamazsa CPU (int8). Model ilk kullanımda
`%LOCALAPPDATA%\\Jarvis\\models` altına iner ve bellekte kalır.
"""

from __future__ import annotations

import importlib.util
import io
import logging
import os
import re
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from jarvis.config import LOCAL_DIR, load_config
from jarvis.testguard import real_effect

log = logging.getLogger("jarvis.stt")
MODELS_DIR = LOCAL_DIR / "models"
# Whisper'ın özel adları doğru yazması için ipucu.
HOTWORDS = "Jarvis OBS IEULearn Spotify YouTube Steam Gmail WhatsApp"  # ders kaydı
# Komut dinlerken kelime listesi yerine örnek cümleler (25 Ara, bozulmuş sentez sesle ölçüldü: örneklerde GEÇMEYEN komutlarda benzerlik
# 0,55 → 0,74, gürültü ve sohbette sahte ad 0/36). Kelime listesi "GITAP DESTAPI AÇ", "kılodu aç" ürettiriyordu. En çok ~220 jeton.
# Sayılı örnekte tek fiil olmasın: "yüzde yirmi kıs" yüzünden "yüzde yirmi aç/yap" da "kıs" yazılıyordu (26 Ara, 58 bozuk seste ters iş 2 → 0).
ORNEK = ("Ultron, Chrome'da yeni sekme aç.", "Jarvis, GitHub Desktop'ı yan monitöre taşı.", "Ultron, Spotify'ın sesini yüzde otuz kıs, ışığı yüzde altmış yap.", "Jarvis, Claude'u kapat.",
         "Ultron, takvimden 5 Mart'taki sınavı sil.", "Jarvis, ışığı aç.", "Ultron, Discord'u önüme getir.", "Jarvis, IEULearn'de ödevim var mı?", "Ultron, sekmeyi kapat.")

_model = None
_device = ""
_lock = threading.Lock()
_son = 0.0  # son ses işinin bittiği an (monotonic)
_hazirlik = threading.Lock()  # aynı anda tek ön yükleme
_olmadi = -1e9  # ön yükleme en son ne zaman başarısız oldu
_dlls_added = False


class SttError(RuntimeError):
    pass


@dataclass
class Transcript:
    text: str
    audio_seconds: float
    took_ms: int
    device: str
    peak: float = 0.0     # ham kaydın tepe genliği, 0..1 (mikrofon seviyesi teşhisi)
    rms_db: float = 0.0   # ham kaydın ortalama seviyesi, dBFS
    confidence: float = 0.0  # ortalama log-olasılık (0'a yakın = emin)
    unsure: bool = False     # güven düşük ya da bilinen uydurma cümle: komut olarak çalıştırılmaz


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
    kw = {"device": device, "compute_type": cfg.stt_compute if device == "cuda" else "int8", "download_root": str(MODELS_DIR)}
    try:
        # Model diskteyse internete hiç çıkma: her açılışta HuggingFace'e soruluyordu, ağ yokken/yavaşken bekletiyor
        # ve bir kez "Server disconnected" yüzünden CPU'ya düşürmüştü (23 Ara, servis logu).
        model = WhisperModel(cfg.stt_model, local_files_only=True, **kw)
    except Exception as e:  # noqa: BLE001 - LocalEntryNotFoundError sınıfı sürüme göre değişiyor
        if not _missing_locally(e):
            raise
        log.info("Whisper modeli diskte yok, indiriliyor (%s)", type(e).__name__)
        model = WhisperModel(cfg.stt_model, **kw)
    log.info("Whisper yüklendi: %s / %s (%.1f sn)", cfg.stt_model, device, time.monotonic() - started)
    return model


def _missing_locally(e: Exception) -> bool:
    return any(k in type(e).__name__ for k in ("LocalEntryNotFound", "FileNotFound", "RepositoryNotFound")) or \
        any(k in str(e).lower() for k in ("local_files_only", "snapshot folder", "cannot find", "unable to open file"))


@contextmanager
def _ses_isi():
    """Whisper tek iş yapar; bitince boşta sayacı sıfırlanır."""
    global _son
    with _lock:
        try:
            yield
        finally:
            _son = time.monotonic()


def _yuklu() -> bool:
    m = _model
    return m is not None and m.model.model_is_loaded


def bosalt(bosta_sn: float = 0) -> bool:
    """Modeli ekran kartından indirir. Whisper o an çalışıyorsa ya da son iş `bosta_sn`den yeniyse dokunmaz, beklemez."""
    global _model
    if not _lock.acquire(blocking=False):
        return False
    try:
        if not _yuklu() or time.monotonic() - _son < bosta_sn:
            return False
        if _device == "cpu":  # nesne de bırakılır: ekran kartı o an doluydu diye işlemciye düşüldüyse sıradaki yükleme kartı yeniden dener
            _model = None
        else:
            _model.model.unload_model()
        log.info("Whisper boşaltıldı (%s)", _device)
        return True
    finally:
        _lock.release()


def _kullanimda() -> bool:
    """Her an konuşulabilir ya da kayıt sürüyor: model yerinde kalsın."""
    from jarvis.modules import ders
    from jarvis.voice import deneme, wake
    from jarvis.voice.kulak import acik, kulak

    return (acik() or time.monotonic() - kulak.istek_son < 30 or kulak.tab is not None or ders.suren() is not None
            or deneme.acik() or wake.durdurulacak())


def bosta_bak() -> None:
    """Zamanlayıcı, dakikada bir."""
    dk = load_config().voice.stt_bosalt_dakika
    if dk > 0 and _yuklu() and time.monotonic() - _son >= dk * 60 and not _kullanimda():
        bosalt(dk * 60)


@real_effect(None)
def hazirla() -> None:
    """Birazdan konuşulacak: boşaltılmış modeli beklemeden, arkada yükler. Yüklüyse bedava."""
    if _yuklu() or time.monotonic() - _olmadi < 60 or not _hazirlik.acquire(blocking=False):  # HUD saniyede birkaç kez sorar
        return

    def yukle() -> None:
        global _olmadi
        try:
            with _ses_isi():
                _ensure()
        except Exception as e:  # noqa: BLE001 - asıl istek aynı hatayı kullanıcıya söyler
            _olmadi = time.monotonic()
            log.warning("Whisper önceden yüklenemedi: %s", e)
        finally:
            _hazirlik.release()

    threading.Thread(target=yukle, daemon=True, name="whisper-hazirla").start()


def _ensure(force_cpu: bool = False):
    global _model, _device
    if _model is not None and not (force_cpu and _device != "cpu"):
        if _model.model.model_is_loaded:
            return _model
        t = time.monotonic()
        try:
            _model.model.load_model()
            log.info("Whisper geri yüklendi (%.1f sn)", time.monotonic() - t)
            return _model
        except Exception as e:  # noqa: BLE001 - ör. oyun ekran kartını doldurdu: aşağıdaki sıra işlemciye de düşer
            log.warning("Whisper geri yüklenemedi: %s", e)
            _model = None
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


def _decode(data: bytes):
    """Sesi 16 kHz mono float32'ye çevirir; çok kısık kayıtları yükseltir. (pcm, tepe, rms_db)"""
    import numpy as np
    from faster_whisper.audio import decode_audio

    pcm = decode_audio(io.BytesIO(data), sampling_rate=16000)
    if pcm.size == 0:
        return pcm, 0.0, -120.0
    peak = float(np.abs(pcm).max())
    rms_db = 20 * float(np.log10(max(float(np.sqrt((pcm ** 2).mean())), 1e-6)))
    if 0.001 < peak < 0.5:  # uzak/kısık mikrofon: VAD konuşmayı kaçırmasın
        pcm = pcm * (0.9 / peak)
    return pcm, peak, rms_db


# Whisper'ın sessiz/gürültülü kayıtta uydurduğu bilinen cümleler (YouTube altyazılarından ezber).
_HALLUCINATIONS = ("izlediğiniz için teşekkür", "altyazı m.k", "altyazı mk", "abone olmayı unutmayın", "abone olmayı",
                   "bir sonraki videoda", "beğenmeyi ve abone", "kanalıma abone", "videoyu beğen", "altyazılar",
                   "çeviri ve altyazı", "seslendiren", "dinlediğiniz için teşekkür")
# Ortalama log-olasılık bunun altındaysa Whisper emin değil: uydurma metni komut diye çalıştırma
# (yanlış anlaşılan cümle Claude'a gidip kota harcamasın), "anlayamadım" de.
MIN_AVG_LOGPROB = -1.0


# Jarvis konuşurken ya da kaydırırken yalnız "dur" aranır. Uzun örnekler kısacık "dur"u "Ulu", "İzlediğiniz için…" yaptırıyordu (25 Ara).
KISA = "Dur. Sus. Yeter. Jarvis, dur. Tamam, dur."


def dur_duy(data: bytes) -> tuple[str, bool]:
    """(metin, kesin mi): 1,5 sn'lik parçada durdurma sözü aranır. İpucu, Jarvis'in kendi sözlerini de "Dur" yaptırıyor (33 cümlenin 6'sı, 25 Ara):
    ipucusuz ikinci dinleme de aynı sözü duyarsa kesindir (0/33)."""
    with _ses_isi():
        model = _ensure()
        pcm = _decode(data)[0]

        def bak(**k):
            s = list(model.transcribe(pcm, language="tr", beam_size=5, vad_filter=False, condition_on_previous_text=False,
                                      temperature=0.0, max_new_tokens=24, **k)[0])
            return " ".join(x.text.strip() for x in s) if s and s[0].avg_logprob > -0.9 else ""

        metin = bak(initial_prompt=KISA)
        if not re.search(r"\b(?:dur|sus|yeter)", metin.lower()):
            return metin, False
        return metin, bool(re.search(r"\b(?:dur|dursana|durdur|sus|yeter)\b", bak().lower()))


def canli(data: bytes) -> str:
    """Söz sürerken ekrana yazılacak kaba metin: hızlı (tek ışın), komut olarak ASLA kullanılmaz. Whisper meşgulse ya da
    ekran kartında değilse hiç denemez; asıl dinlemeyi bekletmesin."""
    global _son
    if _device != "cuda" or not _lock.acquire(blocking=False):
        return ""
    try:
        if not _yuklu():  # yüklemeyi hazirla() ya da asıl çeviri yapar
            return ""
        _son = time.monotonic()
        from jarvis.voice import uydurma

        s = list(_model.transcribe(_decode(data)[0], language="tr", beam_size=1, vad_filter=False, condition_on_previous_text=False, temperature=0.0,
                                      without_timestamps=True, max_new_tokens=60, initial_prompt=" ".join(ORNEK[:2]))[0])
        metin = " ".join(x.text.strip() for x in s).strip()
        if not s or s[0].avg_logprob < -1.0 or _ornek_mi(metin):
            return ""
        return uydurma.temizle(metin)[0]
    finally:
        _lock.release()


def _run(model, pcm, vad: bool = True, komut: bool = False) -> tuple[str, float]:
    """(metin, güven). Güven: bölütlerin ortalama log-olasılığı (0'a yakın = emin).
    vad=False: konuşmayı istemci zaten ayırdıysa (HUD sürekli dinleme). Whisper'ın Silero VAD'ı JBL kulaklıktan
    gelen net konuşmayı da sessizlik sayıp atıyordu (16 Ara: -30 dB konuşma → 0 karakter)."""
    from jarvis.modules import sozluk

    segments, _info = model.transcribe(
        pcm, language="tr", beam_size=5, vad_filter=vad,
        condition_on_previous_text=False,
        **({"initial_prompt": f"{' '.join(ORNEK)} {sozluk.ipucu(120)}".strip()} if komut else {"hotwords": f"{HOTWORDS} {sozluk.ipucu()}".strip()}),
        # Varsayılan 6 sıcaklıkla yeniden dener: anlaşılmayan 3 sn'lik bir parça 21 sn sürmüş, bu sırada gerçek komutlar
        # beklemişti. İki deneme yeter: 27 kayıtlık karşılaştırmada metin 26'sında aynı, güven farkı yok (23 Ara).
        temperature=[0.0, 0.2],
        # Gürültüde 445 karakterlik tekrar üretip 2 sn harcıyordu (25 Ara): kısa kayıtta metin süreyle sınırlı. Uzun kayıtta
        # sınır yok (hotwords ile toplam 448'i aşarsa kütüphane hata verir).
        max_new_tokens=int(30 + 9 * len(pcm) / 16000) if len(pcm) < 20 * 16000 else None,
    )
    segments = list(segments)
    text = " ".join(s.text.strip() for s in segments).strip()
    conf = sum(s.avg_logprob for s in segments) / len(segments) if segments else 0.0
    return text, conf


_ORNEK_SADE = {re.sub(r"[^\w]", "", re.sub(r"^(?:Jarvis|Ultron),", "", o)).lower() for o in ORNEK}


def _ornek_mi(text: str) -> bool:
    """Duyulan, Whisper'a verdiğim örneklerden birinin aynısı mı?"""
    return re.sub(r"[^\w]", "", re.sub(r"^\W*(?:Jarvis|Ultron)\b", "", text)).lower() in _ORNEK_SADE


def _gercekten(model, pcm, text: str) -> bool:
    """Örnek cümle gerçekten söylendi mi: örneksiz dinleyince de sesçe benzer bir şey çıkmalı."""
    from jarvis.router import benzer
    from jarvis.router.intents import NAME, normalize

    duz = " ".join(s.text for s in model.transcribe(pcm, language="tr", beam_size=5, vad_filter=False, condition_on_previous_text=False, temperature=0.0, max_new_tokens=40)[0])
    a, b = (benzer.ses(re.sub(rf"^(?:{NAME}|[uüoa]ltr[oa]n) ", "", normalize(x))) for x in (duz, text))
    return benzer.uzaklik(a, b) <= 0.3 * max(1, len(b))


def transcribe(data: bytes, vad: bool = True) -> Transcript:
    """Ses dosyası baytlarını (m4a, mp3, wav, ogg…) Türkçe metne çevirir. Konuşma yoksa text boş."""
    with _ses_isi():
        started = time.monotonic()
        model = _ensure()
        try:
            pcm, peak, rms_db = _decode(data)
        except Exception as e:
            raise SttError(f"Ses dosyası açılamadı: {e}") from e
        try:
            text, conf = _run(model, pcm, vad, True)
        except Exception as e:
            # CUDA modeli yüklenip ilk çalıştırmada patlayabilir (ör. cuDNN DLL'i): CPU ile bir kez dene.
            if _device == "cuda" and load_config().voice.stt_device == "auto" and _looks_like_cuda(e):
                log.warning("CUDA ile çözümleme başarısız (%s); CPU'ya geçiliyor.", e)
                text, conf = _run(_ensure(force_cpu=True), pcm, vad, True)
            else:
                raise SttError(f"Ses çözümlenemedi: {e}") from e
        from jarvis.modules import sozluk
        from jarvis.router.intents import tr_lower
        from jarvis.voice import uydurma

        if sum(o in text for o in ORNEK) > 1:  # Whisper verdiğim örnekleri geri okuduysa kimse bir şey söylememiştir
            text = ""
        if _ornek_mi(text) and not _gercekten(model, pcm, text):  # "şarkıyı değiştir" bozuk gelince "Jarvis, ışığı aç." yazıp ışığı yakıyordu (26 Ara)
            log.info("Örnek cümle uydurması elendi")
            text = ""
        ham = len(text)
        text, supheli = uydurma.temizle(text)
        if len(text) < ham:  # metin loglanmaz: hitap edilmeyen konuşma olabilir
            log.info("Uydurma/tekrar elendi: %d → %d karakter", ham, len(text))
        text = re.sub(r"^(\W*(?:Jarvis|Ultron)\W+(?:bana|bize)\b.*\banlat)tı(\W*)$", r"\1\2", sozluk.duzelt(text))  # "bana memelileri anlattı" (25 Ara)

        unsure = bool(text) and (supheli or conf < MIN_AVG_LOGPROB or any(h in tr_lower(text) for h in _HALLUCINATIONS))
        return Transcript(text, len(pcm) / 16000, int((time.monotonic() - started) * 1000), _device,
                          peak, rms_db, conf, unsure)


def parca(pcm) -> str:
    """Uzun kaydın (ders) bir parçası, 16 kHz float32. Kilit yalnız bu parça boyunca tutulur; emin olunmayan parça da alınır."""
    import numpy as np

    from jarvis.modules import sozluk
    from jarvis.router.intents import tr_lower
    from jarvis.voice import uydurma

    tepe = float(np.abs(pcm).max()) if len(pcm) else 0.0
    if tepe < 0.001:
        return ""
    with _ses_isi():
        text, _ = _run(_ensure(), pcm * (0.9 / tepe) if tepe < 0.5 else pcm, True)
    if len(text) < 80 and any(h in tr_lower(text) for h in _HALLUCINATIONS):
        return ""
    return sozluk.duzelt(uydurma.temizle(text)[0])


def _looks_like_cuda(e: Exception) -> bool:
    t = str(e).lower()
    return any(k in t for k in ("cuda", "cudnn", "cublas", "dll", "library"))


def warmup() -> None:
    """Sunucu açılırken modeli arka planda yükler; ilk sesli komut beklemez."""
    try:
        import numpy as np

        with _ses_isi():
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
    return {"model": load_config().voice.stt_model, "loaded": _yuklu(), "device": _device or None}
