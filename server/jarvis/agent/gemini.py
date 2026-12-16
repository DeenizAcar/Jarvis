"""Gemini REST istemcisi (ek paket yok). Ücretsiz AI Studio anahtarı.

Anahtar sırası: keyring `gemini_api_key` → ortam değişkeni GEMINI_API_KEY → HKCU\\Environment (servis, anahtar
eklenmeden önce başlamış olabilir). Anahtar hiçbir yere yazılmaz/loglanmaz.
"""

from __future__ import annotations

import base64
import json
import logging
import os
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


def generate(models: list[str], system: str, text: str, image_png: bytes | None, schema: dict,
             timeout: float = 45) -> tuple[dict, str]:
    """JSON cevap (schema'ya uygun) + kullanılan model. Model yoğunsa (503/500) sıradakine geçer.
    Hepsi kota hatası verirse QuotaError."""
    key = api_key()
    if not key:
        raise GeminiError("Gemini anahtarı yok (GEMINI_API_KEY ya da keyring gemini_api_key).")
    parts: list[dict] = [{"text": text}]
    if image_png:
        parts.append({"inline_data": {"mime_type": "image/png", "data": base64.b64encode(image_png).decode()}})
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"responseMimeType": "application/json", "responseSchema": schema,
                             "temperature": 0.2},
    }
    quota = 0
    last = ""
    for model in models:
        for attempt in range(2):
            try:
                d = _post(model, body, key, timeout)
            except urllib.error.HTTPError as e:
                detail = e.read()[:300].decode("utf-8", "replace")
                if e.code == 429:
                    quota += 1
                    last = f"{model}: kota (429)"
                    break  # sıradaki model (ücretsiz kota model başına)
                if e.code in (500, 502, 503, 504) and attempt == 0:
                    time.sleep(2)
                    continue
                last = f"{model}: HTTP {e.code} {detail}"
                break
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                last = f"{model}: {e}"
                if attempt == 0:
                    continue
                break
            try:
                txt = d["candidates"][0]["content"]["parts"][0]["text"]
                return json.loads(txt), model
            except (KeyError, IndexError, ValueError):
                last = f"{model}: anlaşılmayan cevap ({str(d)[:200]})"
                break
        log.warning("Gemini %s", last)
    if quota == len(models):
        raise QuotaError("Gemini ücretsiz kotası doldu.")
    raise GeminiError(last or "Gemini cevap vermedi")
