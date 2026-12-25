"""Gizli bilgileri bir kere girip keyring'e kaydetme aracı.

Kullanım:
    uv run --no-sync python -m jarvis.setup_credentials                          # menü, elle gir
    uv run --no-sync python -m jarvis.setup_credentials claude_oauth_token --pano  # panodan oku

Elle girişte yazılanlar ekranda görünmez (getpass).
--pano ile değer panodan okunur, kaydedilince pano temizlenir.
Değerin kendisi hiçbir yere yazdırılmaz.
"""

from __future__ import annotations

import getpass
import re
import sys

from jarvis.secrets import KNOWN_KEYS, get_secret, set_secret

# Bilinen biçimler: yanlış/eksik kopyalamayı yakalamak için (değerin kendisi gösterilmez).
# Dar pencerede token alt satırlara bölünür: sadece token karakterlerinden oluşan devam satırları da alınır
# (16 Ara: ikinci satırın tek başına kopyalanması 63 karakterlik yanlış değer verdi).
_CLAUDE_RE = re.compile(r"sk-ant-[A-Za-z0-9_\-]{30,}(?:[ \t]*\r?\n[ \t]*[A-Za-z0-9_\-]+(?=[ \t]*(?:\r?\n|$)))*")
# Claude setup-token token'ı ~108 karakter; daha kısası yarım kopyalanmıştır.
MIN_LENGTH = {"gmail_app_password": 16, "claude_oauth_token": 90, "claude_oauth_token_2": 90}
EXPECTED_PREFIX = {"claude_oauth_token": "sk-ant-", "claude_oauth_token_2": "sk-ant-", "elevenlabs_api_key": "sk_"}
# --pano ile bütün pencere metni kopyalanmışsa değer bu kalıpla içinden bulunur.
PATTERN = {"claude_oauth_token": _CLAUDE_RE, "claude_oauth_token_2": _CLAUDE_RE}
# Bu değerlerde boşluk olamaz; satır kaydırmasından gelen boşluk/satır sonları silinir.
NO_WHITESPACE = {"gmail_app_password", "gmail_address", "claude_oauth_token", "claude_oauth_token_2", "elevenlabs_api_key"}


def _clipboard_text() -> str:
    """Panodaki metni okur (Windows API, ek paket gerekmez)."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.GetClipboardData.argtypes = [wintypes.UINT]
    user32.GetClipboardData.restype = wintypes.HANDLE
    user32.CloseClipboard.restype = wintypes.BOOL
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = wintypes.LPVOID
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.restype = wintypes.BOOL

    cf_unicodetext = 13
    if not user32.OpenClipboard(None):
        raise OSError("Pano açılamadı.")
    try:
        handle = user32.GetClipboardData(cf_unicodetext)
        if not handle:
            return ""
        ptr = kernel32.GlobalLock(handle)
        if not ptr:
            return ""
        try:
            return ctypes.wstring_at(ptr)
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def _clear_clipboard() -> None:
    import ctypes

    user32 = ctypes.WinDLL("user32")
    if user32.OpenClipboard(None):
        try:
            user32.EmptyClipboard()
        finally:
            user32.CloseClipboard()


def _extract(key: str, text: str) -> str:
    """Panoda bütün pencere metni varsa değeri kalıpla bulur (sonuncusu = en yenisi)."""
    pattern = PATTERN.get(key)
    if not pattern:
        return text
    matches = pattern.findall(text)
    if not matches:
        return text  # kalıp yoksa olduğu gibi bırak; önek kontrolü yakalar
    if len(matches) > 1:
        print(f"Panoda {len(matches)} token bulundu, en alttaki (en yeni) alındı.")
    return matches[-1]


def _ask(key: str, from_clipboard: bool) -> bool:
    desc = KNOWN_KEYS[key]
    current = "kayıtlı" if get_secret(key) else "yok"
    print(f"\n{key} — {desc} (şu an: {current})")

    if from_clipboard:
        value = _extract(key, _clipboard_text())
    else:
        value = getpass.getpass("Değeri yaz ve Enter'a bas (ekranda görünmez, boş = atla): ")
    value = "".join(value.split()) if key in NO_WHITESPACE else value.strip()

    if not value:
        print("Pano boş." if from_clipboard else "Atlandı.")
        return False
    # Değeri göstermeden, kopyalamanın tam olduğunu kontrol etmeye yetecek bilgi ver.
    print(f"Alındı: {len(value)} karakter.")
    prefix = EXPECTED_PREFIX.get(key)
    if prefix and not value.startswith(prefix):
        print(f"UYARI: Değer '{prefix}' ile başlamıyor, yanlış şey kopyalanmış olabilir. Kaydedilmedi.")
        if key in PATTERN:
            print("İpucu: token çıkan pencerede Ctrl+Shift+A ile her şeyi seçip Ctrl+C ile kopyala; araç token'ı içinden bulur.")
        return False
    if len(value) < MIN_LENGTH.get(key, 0):
        print(f"UYARI: Çok kısa ({len(value)} < {MIN_LENGTH[key]}), token yarım kopyalanmış. Kaydedilmedi.")
        return False
    set_secret(key, value)
    print("Kaydedildi (Windows Kimlik Bilgisi Yöneticisi).")
    if from_clipboard:
        _clear_clipboard()
        print("Pano temizlendi.")
    return True


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:] if argv is None else argv
    from_clipboard = any(a in ("--pano", "--clipboard") for a in args)
    keys = [a for a in args if not a.startswith("--")] or list(KNOWN_KEYS)
    for key in keys:
        if key not in KNOWN_KEYS:
            print(f"Bilinmeyen anahtar: {key}. Geçerli olanlar: {', '.join(KNOWN_KEYS)}")
            return 2
    ok = all([_ask(key, from_clipboard) for key in keys])
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
