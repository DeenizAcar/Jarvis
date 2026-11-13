"""Niyet yönlendirici (brief §2.4, §3.1-3).

Basit, kalıplı komutları anahtar kelime / regex ile yakalar ve Claude'u çağırmadan
cevaplar. Eşleşmeyen her şey claude -p'ye gider.

Kalıplar dar tutulur: "YouTube için başlık öner" gibi düşünme isteyen cümleler
yanlışlıkla burada yakalanmamalı.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos",
         "Eylül", "Ekim", "Kasım", "Aralık"]
GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]


@dataclass
class RouterReply:
    intent: str
    speak: str
    display: str
    action: str | None = None  # "reset_session"


def tr_lower(text: str) -> str:
    """Türkçe'ye uygun küçük harf: I→ı, İ→i."""
    return text.replace("I", "ı").replace("İ", "i").lower()


def normalize(text: str) -> str:
    t = tr_lower(text)
    t = re.sub(r"[’'`]", "", t)           # pc'yi → pcyi
    t = re.sub(r"[^\w\s]", " ", t)         # noktalama → boşluk
    return re.sub(r"\s+", " ", t).strip()


def _say(intent: str, text: str, display: str | None = None, action: str | None = None):
    return RouterReply(intent, text, display or text, action)


def _time(_: str) -> RouterReply:
    n = datetime.now()
    return _say("saat", f"Saat {n:%H:%M}.")


def _date(_: str) -> RouterReply:
    n = datetime.now()
    return _say("tarih", f"Bugün {n.day} {AYLAR[n.month - 1]} {n.year}, {GUNLER[n.weekday()]}.")


def _reset(_: str) -> RouterReply:
    return _say("yeni_konu", "Tamam, yeni bir konuya geçtik.", action="reset_session")


def _ping(_: str) -> RouterReply:
    return _say("ping", "Buradayım, bilgisayar açık.")


def _help(_: str) -> RouterReply:
    display = (
        "Şu an yapabildiklerim:\n"
        "- Serbest sohbet ve soru-cevap (Claude)\n"
        "- \"saat kaç\", \"bugün ayın kaçı\"\n"
        "- \"yeni konu\": sohbeti sıfırlar\n\n"
        "Yakında: ödevler ve notlar (Aşama 2), sesli komut (3), takvim (4), "
        "Spotify ve PC güç kontrolü (5), YouTube (6), TikTok (7)."
    )
    return _say("yardim", "Şimdilik sohbet edebiliyorum, saati ve tarihi söyleyebiliyorum. "
                          "Okul, takvim, Spotify ve PC kontrolü sırayla geliyor.", display)


# Sayının okunuşuna göre bulunma eki: 2'de, 3'te, 4'te, 5'te, 6'da, 7'de, 8'de
_EK = {2: "de", 3: "te", 4: "te", 5: "te", 6: "da", 7: "de", 8: "de"}


def _soon(feature: str, phase: int) -> Callable[[str], RouterReply]:
    def handler(_: str) -> RouterReply:
        return _say(f"yakinda_{phase}",
                    f"{feature} henüz hazır değil, Aşama {phase}'{_EK.get(phase, 'de')} geliyor.")
    return handler


# (isim, kalıp, işleyici). Sıra önemli: ilk eşleşen kazanır. Kalıplar normalize edilmiş
# metne uygulanır (küçük harf, kesme işareti ve noktalama yok).
INTENTS: list[tuple[str, re.Pattern, Callable[[str], RouterReply]]] = [
    ("yeni_konu", re.compile(r"^(yeni (konu|sohbet)|konuyu değiştir(elim)?|baştan başla(yalım)?)$"), _reset),
    ("saat", re.compile(r"^(saat kaç|saat ne|saati söyle)( oldu)?$"), _time),
    ("tarih", re.compile(r"^(bugün )?(ayın kaçı|günlerden ne|tarih ne|bugünün tarihi|hangi gündeyiz)$"), _date),
    ("ping", re.compile(r"^(orada mısın|burada mısın|uyanık mısın|ping|test)$"), _ping),
    ("yardim", re.compile(r"^(yardım|neler yapabilirsin|ne yapabilirsin|komutlar)$"), _help),
    # Henüz yapılmamış modüller: Claude'a gitmesin, nazikçe söyle.
    ("odev", re.compile(r"\b(ödevim var mı|ödevlerim|ödev var mı|teslim tarihleri)\b"),
     _soon("Ödev takibi", 2)),
    ("not", re.compile(r"\b(notlarım|notum geldi mi|yeni not var mı|devamsızlığım|devamsızlık durumum|obs)\b"),
     _soon("Not ve devamsızlık takibi", 2)),
    ("takvim", re.compile(r"^(bugün|yarın|bu hafta) ne var$|\btakvimim\b"), _soon("Takvim", 4)),
    ("spotify", re.compile(r"\b(spotify|listemi çal|şarkıyı (geç|değiştir)|sonraki şarkı|müziği (durdur|aç|kapat)|ne çalıyor)\b"),
     _soon("Spotify kontrolü", 5)),
    ("pc_guc", re.compile(r"\b(pcyi|bilgisayarı) (kapat|uyut|kilitle|aç|yeniden başlat)\b"),
     _soon("PC güç kontrolü", 5)),
]


def route(text: str) -> RouterReply | None:
    t = normalize(text)
    # Hitap kelimesi komutun parçası değil: "jarvis saat kaç", "orada mısın jarvis"
    t = re.sub(r"^(hey )?jarvis\s*|\s*jarvis$", "", t).strip()
    if not t:
        return _say("bos", "Bir şey yazmadın.")
    for _name, pattern, handler in INTENTS:
        if pattern.search(t):
            return handler(t)
    return None
