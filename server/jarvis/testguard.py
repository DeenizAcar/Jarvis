"""Testlerde gerçek yan etki olmasın: JARVIS_NO_SCHEDULER=1 iken işaretli fonksiyonlar çalışmaz, varsayılanı döndürür.

16 Ara: test_router'daki "ödevlerimi aç" her test çalışmasında Deniz'in Chrome'unda Learn sekmeleri açıyordu.
Tarayıcı/uygulama açma, pencere kapatma, tuş basma, ışık, güç, Spotify/Control Center otomasyonu buradan geçer.
"""

from __future__ import annotations

import functools
import logging
import os

log = logging.getLogger("jarvis.testguard")


def testing() -> bool:
    return bool(os.environ.get("JARVIS_NO_SCHEDULER"))


def real_effect(default=True):
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*a, **k):
            if testing():
                log.info("Test modu: %s gerçekten çalıştırılmadı", fn.__qualname__)
                return default
            return fn(*a, **k)
        return wrapper
    return deco
