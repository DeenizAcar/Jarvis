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

from jarvis.router.intents import NAME as _NAME, normalize

# Hitap biçimleri `intents.NAME`'de (yönlendirici de aynısını atar): jarvis, carvis, cervis, çarvis, jervis, jarviz…
_ON = r"(?:hey|hay|ey|hi|selam|tamam|ya|peki|e|ee|şimdi|lan|abi|hadi|bak|günaydın|iyi geceler|merhaba)"
_START = re.compile(rf"^(?P<on>(?:{_ON}\s+)*){_NAME}(?:\s+|$)(?P<rest>.*)$")
# Jarvis'ten BAHSETME: "projemin adı Jarvis", "bunu yapan Jarvis", "Jarvis değil de başka bir şey"
_ABOUT_END = re.compile(r"\b(adı|ismi|bu|şu|o|yapan|olan|yardımcısı|asistanı|gibi|denen)$")
_ABOUT_START = re.compile(r"^(değil|diye|gibi|adı|ismi|adında|isminde|projesi|ne güzel (isim|ad))\b")
_SHORT = {"evet", "hayır", "dur", "durdur", "iptal", "tamam", "yeter", "vazgeç", "teşekkürler", "sağ ol"}
_END = re.compile(rf"^(?P<rest>.*?)\s+(?:hey\s+)?{_NAME}$")


def addressed(text: str, follow: bool = False) -> tuple[bool, str]:
    """(Jarvis'e mi söylendi, hitap çıkarılmış komut). Komut boş olabilir ("Jarvis?" → sadece seslenme)."""
    t = normalize(text)
    if not t:
        return False, ""
    m = _START.match(t)
    if m:
        rest = m.group("rest")
        if _ABOUT_START.match(rest):
            return False, ""
        greet = re.match(r"(?:.*\s)?(günaydın|iyi geceler)\s+$", m.group("on"))
        if greet:  # "Günaydın Jarvis" / "İyi geceler Jarvis": selam komutun kendisi
            return True, f"{greet.group(1)} {rest}".strip()
        return True, _strip_original(text, rest)
    m = _END.match(t)
    if m and not _ABOUT_END.search(m.group("rest")):
        return True, _strip_original(text, m.group("rest"))
    if follow and (len(t.split()) >= 2 or t in _SHORT):
        return True, text.strip()
    return False, ""


def _strip_original(original: str, rest_norm: str) -> str:
    """Komutu özgün yazılışıyla döndürür (noktalama/URL bozulmasın): hitap kelimesini baştan/sondan atar."""
    o = original.strip()
    o = re.sub(rf"^\s*(?:{_ON}[\s,]+)*{_NAME}[\s,.!?:;]*", "", o, flags=re.I)
    o = re.sub(rf"[\s,]+(?:hey\s+)?{_NAME}[\s.!?]*$", "", o, flags=re.I)
    return o.strip() if normalize(o) == rest_norm else rest_norm
