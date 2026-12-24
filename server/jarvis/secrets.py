"""Gizli bilgiler: Windows Credential Manager (keyring) üzerinden.

Şifreler/token'lar koda, log'a, commit'e ve Claude sohbetine yazılmaz (brief §8).
Girmek için: python -m jarvis.setup_credentials
"""

from __future__ import annotations

import keyring

SERVICE = "jarvis"

# Bilinen anahtarlar ve açıklamaları (setup_credentials menüsünde görünür).
KNOWN_KEYS: dict[str, str] = {
    "claude_oauth_token": "Claude abonelik token'ı ('claude setup-token' çıktısı)",
    "claude_oauth_token_2": "İkinci Claude hesabının token'ı (biri limite takılınca öbürü kullanılır)",
    "learn_email": "IEULearn giriş e-postası",
    "learn_password": "IEULearn şifresi",
    "obs_student_no": "OBS öğrenci numarası",
    "obs_password": "OBS şifresi",
    "elevenlabs_api_key": "ElevenLabs API anahtarı (yetki: Text to Speech + User okuma)",
    "gmail_address": "Gmail adresin (mail okuma ve taslak)",
    "gmail_app_password": "Google uygulama şifresi, 16 harf (normal Gmail şifren DEĞİL)",
}


def get_secret(key: str) -> str | None:
    return keyring.get_password(SERVICE, key)


def set_secret(key: str, value: str) -> None:
    keyring.set_password(SERVICE, key, value)


def delete_secret(key: str) -> None:
    try:
        keyring.delete_password(SERVICE, key)
    except keyring.errors.PasswordDeleteError:
        pass
