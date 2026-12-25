"""Gemini REST istemcisi (ek paket yok). Ücretsiz AI Studio anahtarı.

Anahtar sırası: keyring `gemini_api_key` → ortam değişkeni GEMINI_API_KEY → HKCU\\Environment (servis, anahtar
eklenmeden önce başlamış olabilir). Anahtar hiçbir yere yazılmaz/loglanmaz.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import queue
import threading
import time
import urllib.error
import urllib.request

log = logging.getLogger("jarvis.agent")
URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class GeminiError(Exception):
    pass


class QuotaError(GeminiError):
    """Ücretsiz kota doldu (429). Ajan durur, ücretli yola geçmez."""


def api_key() -> str | None:
    from jarvis.secrets import get_secret

    try:
        k = get_secret("gemini_api_key")
    except Exception:  # noqa: BLE001  (keyring arka ucu yoksa)
        k = None
    if k:
        return k
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"]
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as h:
            return winreg.QueryValueEx(h, "GEMINI_API_KEY")[0] or None
    except OSError:
        return None


def _post(model: str, body: dict, key: str, timeout: float) -> dict:
    req = urllib.request.Request(URL.format(model=model), data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (sabit https adresi)
        return json.load(r)


def generate(models: list[str], system: str, text: str, image: bytes | None, schema: dict,
             timeout: float = 15) -> tuple[dict, str]:
    """JSON cevap (schema'ya uygun) + kullanılan model. Model yoğunsa ya da gecikirse sıradakine de sorulur.
    Hepsi kota hatası verirse QuotaError."""
    key = api_key()
    if not key:
        raise GeminiError("Gemini anahtarı yok (GEMINI_API_KEY ya da keyring gemini_api_key).")
    parts: list[dict] = [{"text": text}]
    if image:
        tur = "image/jpeg" if image[:2] == b"\xff\xd8" else "image/png"
        parts.append({"inline_data": {"mime_type": tur, "data": base64.b64encode(image).decode()}})
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"responseMimeType": "application/json", "responseSchema": schema,
                             "temperature": 0.2},
    }
    quota: set[str] = set()
    hatalar: list[str] = []
    cevap = _yaris(models, body, key, timeout, quota, hatalar)
    if cevap:
        return cevap
    if models and len(quota) == len(models):
        raise QuotaError("Gemini ücretsiz kotası doldu.")
    raise GeminiError(hatalar[-1] if hatalar else "Gemini cevap vermedi")


YEDEK_SN = 2.0  # olağan cevap 1-2 sn; bu sürede gelmezse beklemeden öbür modele de sorulur (25 Ara: 13 ve 35 sn'lik takılmalar)
# Hangi model hızlı, gün içinde değişiyor (25 Ara akşamı 3.5: 1,9 sn ve 503'ler, 3.1: 1 sn; öğlen tersi): son sürelere göre sıralanır
_sure: dict[str, tuple[float, float]] = {}  # model: (yumuşatılmış sn, ne zaman)
UNUT_SN, FARK = 900.0, 1.3


def _olc(model: str, sn: float) -> None:
    eski = _sure.get(model)
    taze = eski and time.monotonic() - eski[1] < UNUT_SN
    _sure[model] = (eski[0] * 0.6 + sn * 0.4 if taze else sn, time.monotonic())


def _sirala(models: list[str]) -> list[str]:
    """Yalnız son 15 dakikada ölçülmüş ve belirgin daha hızlı olan öne geçer; yoksa ayardaki sıra."""
    t = time.monotonic()
    v = {m: _sure[m][0] for m in models if m in _sure and t - _sure[m][1] < UNUT_SN}
    if not models or models[0] not in v:
        return list(models)
    hizli = min(v, key=lambda m: v[m])
    return [hizli, *(m for m in models if m != hizli)] if v[hizli] * FARK < v[models[0]] else list(models)


def _yaris(models: list[str], body: dict, key: str, timeout: float, quota: set, hatalar: list) -> tuple[dict, str] | None:
    """Modelleri sırayla başlatır, ilk geçerli cevabı alır. Sıradaki deneme, önceki hata verince hemen, susarsa YEDEK_SN sonra
    başlar; her model en çok iki kez denenir (25 Ara: biri 503 verip öbürü susunca 50 sn beklenmişti)."""
    sonuc: queue.Queue = queue.Queue()
    models = _sirala(models)

    def sor(m: str) -> None:
        t = time.monotonic()
        try:
            d = _bir(m, body, key, timeout)
            _olc(m, time.monotonic() - t)
            sonuc.put((m, d, None))
        except Exception as e:  # noqa: BLE001
            if isinstance(e, _Yogun):
                _olc(m, max(5.0, time.monotonic() - t))
            sonuc.put((m, None, e))

    sira, acik, kalici = [*models, *models], 0, set()
    while True:
        while sira and (sira[0] in quota or sira[0] in kalici):
            sira.pop(0)
        if not sira and not acik:
            return None
        if sira:
            if len(sira) <= len(models) and hatalar and not acik:
                time.sleep(1.5)  # hepsi az önce "yoğunum" dedi: hemen aynı kapıyı çalma
            threading.Thread(target=sor, args=(sira.pop(0),), daemon=True, name="gemini").start()
            acik += 1
        try:
            m, d, e = sonuc.get(timeout=YEDEK_SN if sira else timeout + 5)
        except queue.Empty:
            if sira:
                continue
            hatalar.append("zaman aşımı")
            return None
        acik -= 1
        if d is not None:
            return d, m
        if isinstance(e, QuotaError):
            quota.add(m)
        elif not isinstance(e, _Yogun):
            kalici.add(m)
        hatalar.append(f"{m}: {e}")
        log.warning("Gemini %s", " ".join(hatalar[-1].split())[:160])


class _Yogun(GeminiError):
    """Geçici: sunucu yoğun ya da ağ koptu."""


def _bir(model: str, body: dict, key: str, timeout: float) -> dict:
    try:
        d = _post(model, body, key, timeout)
    except urllib.error.HTTPError as e:
        detail = e.read()[:300].decode("utf-8", "replace")
        if e.code == 429:
            raise QuotaError("kota (429)") from e
        raise (_Yogun if e.code in (500, 502, 503, 504) else GeminiError)(f"HTTP {e.code} {detail}") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise _Yogun(str(e)) from e
    try:
        return json.loads(d["candidates"][0]["content"]["parts"][0]["text"])
    except (KeyError, IndexError, ValueError, TypeError) as e:
        raise GeminiError(f"anlaşılmayan cevap ({str(d)[:200]})") from e
