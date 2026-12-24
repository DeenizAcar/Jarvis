"""Yönlendirici ek kalıpları: gelisim. intents.py kendiliğinden toplar; her sohbet yalnız kendi dosyasını düzenler.

INTENTS: (isim, derlenmiş kalıp, işleyici) — intents.INTENTS ile aynı biçim. Kalıp normalize edilmiş cümleye uygulanır.
EVET: {pending türü: işleyici(data) -> RouterReply} — "evet" denince çağrılır (router/pending.ask(tür, **data)).
isler(s): APScheduler'a iş ekler.   sonra(soru, cevap): Claude'la her sohbet cevabından sonra arka planda çağrılır.
"""

from __future__ import annotations

INTENTS: list = []
EVET: dict = {}


def isler(s) -> None:
    pass


def sonra(soru: str, cevap: str) -> None:
    pass
