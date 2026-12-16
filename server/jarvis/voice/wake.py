"""Sürekli dinleme (HUD): duyulan cümle Jarvis'e mi söylendi?

Kural (yerel, model yok; odadaki konuşmalar hiçbir yere gitmez, kaydedilmez):
- Cümlenin BAŞINDA ("Jarvis, saat kaç", "Hey Jarvis …") ya da SONUNDA ("saat kaç Jarvis") çıplak "Jarvis" hitabı varsa evet.
- Ortada ya da ekli geçerse ("dün Jarvis'e sordum", "Jarvis'in sesi") Jarvis'ten BAHSEDİLİYOR: hayır.
- Takip penceresi (Jarvis konuştuktan hemen sonra, follow=True): isim söylemeden en az 2 kelimelik cümle ya da
  "evet/hayır/dur" gibi kısa cevap da sayılır.
Whisper adı farklı yazabiliyor (Carvis, Cervis, Jarvıs…): hepsi aynı sayılır.
"""

from __future__ import annotations

import re

from jarvis.router.intents import normalize

# Hitap biçimleri (normalize edilmiş, ek almamış): jarvis, jarvıs, carvis, cervis, çarvis, jervis, garvis, jarviz…
# "r" zorunlu: isteğe bağlıyken "ceviz", "gaviz", "çavız" de hitap sayılıyordu (16 Ara test raporu, hata 5).
_NAME = r"(?:[jcçg][aeı]rv[iı][sz]|ciarvis|jarvas|jarves)"
_START = re.compile(rf"^(?:(?:hey|hay|ey|hi|selam|tamam)\s+)?{_NAME}(?:\s+|$)(?P<rest>.*)$")
_SHORT = {"evet", "hayır", "dur", "durdur", "iptal", "tamam", "yeter", "vazgeç", "teşekkürler", "sağ ol"}
_END = re.compile(rf"^(?P<rest>.*?)\s+(?:hey\s+)?{_NAME}$")


def addressed(text: str, follow: bool = False) -> tuple[bool, str]:
    """(Jarvis'e mi söylendi, hitap çıkarılmış komut). Komut boş olabilir ("Jarvis?" → sadece seslenme)."""
    t = normalize(text)
    if not t:
        return False, ""
    m = _START.match(t)
    if m:
        return True, _strip_original(text, m.group("rest"))
    m = _END.match(t)
    if m:
        return True, _strip_original(text, m.group("rest"))
    if follow and (len(t.split()) >= 2 or t in _SHORT):
        return True, text.strip()
    return False, ""


def _strip_original(original: str, rest_norm: str) -> str:
    """Komutu özgün yazılışıyla döndürür (noktalama/URL bozulmasın): hitap kelimesini baştan/sondan atar."""
    o = original.strip()
    o = re.sub(rf"^\s*(?:(?:hey|hay|ey|hi|selam|tamam)[\s,]+)?{_NAME}[\s,.!?:;]*", "", o, flags=re.I)
    o = re.sub(rf"[\s,]+(?:hey\s+)?{_NAME}[\s.!?]*$", "", o, flags=re.I)
    return o.strip() if normalize(o) == rest_norm else rest_norm
