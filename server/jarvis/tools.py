"""PC'de çalıştırılan küçük komutlar.

    uv run jarvis-pair                         # telefon eşleştirme kodu üret
    uv run jarvis-notify "Başlık" "Metin"      # telefona test bildirimi
    uv run jarvis-notify "Başlık" "Metin" --kanal okul
"""

from __future__ import annotations

import argparse
import sys

from jarvis.auth import CODE_TTL, new_pairing_code
from jarvis.notify.fcm import CHANNELS, NotifyError, send


def _utf8() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


def pair_main() -> int:
    _utf8()
    code = new_pairing_code()
    minutes = int(CODE_TTL.total_seconds() // 60)
    print("\nTelefondaki Jarvis uygulamasında Ayarlar → Eşleştir'e bu kodu gir:\n")
    print(f"        {code[:3]} {code[3:]}\n")
    print(f"Kod {minutes} dakika geçerli ve tek kullanımlık. (Bu kod gizli değil, token değil.)")
    return 0


def school_main() -> int:
    """uv run jarvis-school check | simulate-grade | reminders"""
    import json

    from jarvis.modules import school

    _utf8()
    p = argparse.ArgumentParser(prog="jarvis-school")
    p.add_argument("komut", choices=["check", "simulate-grade", "reminders", "ozet", "sabah-ozeti", "takvim-iste"])
    a = p.parse_args()
    if a.komut == "ozet":  # özetin metnini göster (bildirim gitmez)
        from jarvis.modules import briefing

        speak, display = briefing.build("morning")
        print("SESLİ:", speak, "\n\nEKRAN:\n" + display)
    elif a.komut == "sabah-ozeti":  # kabul testi: sabah özeti bildirimini şimdi gönder
        from jarvis.modules import briefing

        msg = briefing.send_morning(force=True)
        print(f"Gönderildi (mesaj {msg.id}):", msg.speak)
    elif a.komut == "takvim-iste":  # telefondan takvimi şimdi iste (sessiz FCM)
        from jarvis.notify.fcm import send_data

        print(send_data({"action": "calendar_sync"}))
    elif a.komut == "check":
        print("IEULearn:", school.check_learn())
        print("OBS:", school.check_obs())
    elif a.komut == "simulate-grade":
        # Kabul testi: kayıtlı görüntüden en son notu sil → sonraki kontrol onu "yeni not" sanar.
        snap = school._load("learn_snapshot")
        if not snap:
            print("Önce 'check' çalıştır.")
            return 1
        graded = sorted((g for g in snap["grades"] if g.get("score")), key=lambda g: g.get("date") or "")
        victim = graded[-1]
        snap["grades"] = [g for g in snap["grades"] if g["key"] != victim["key"]]
        school._store("learn_snapshot", snap)
        print(f"Simülasyon: '{victim['title']}' notu kayıttan silindi. Şimdi kontrol ediliyor…")
        print("IEULearn:", json.dumps(school.check_learn(), ensure_ascii=False))
    else:
        print("Hatırlatmalar:", school.check_reminders())
    return 0


def notify_main() -> int:
    _utf8()
    p = argparse.ArgumentParser(prog="jarvis-notify")
    p.add_argument("baslik")
    p.add_argument("metin")
    p.add_argument("--kanal", default="sistem", choices=CHANNELS)
    a = p.parse_args()
    try:
        r = send(a.baslik, a.metin, a.kanal)
    except NotifyError as e:
        print(f"HATA: {e}", file=sys.stderr)
        return 1
    print(f"Gönderildi: {r.sent}, başarısız: {r.failed}, silinen geçersiz token: {r.removed}")
    return 0 if r.sent else 1
