"""PC kontrolü için elle çalıştırılan komutlar (Aşama 5).

    uv run --no-sync python -m jarvis.pc_cli spotify-durum     # çalma listeleri + şu an çalan (arayüzden okur)
    uv run --no-sync python -m jarvis.pc_cli profil            # Control Center'da seçili profil
    uv run --no-sync python -m jarvis.pc_cli profil quiet      # performance | entertainment | quiet
    uv run --no-sync python -m jarvis.pc_cli mod oyun          # bir modu çalıştır
    uv run --no-sync python -m jarvis.pc_cli sor "youtube dost kayaoğlu"   # yönlendiriciyi dene (komut ÇALIŞIR)
    uv run --no-sync python -m jarvis.pc_cli wol               # telefonun kullanacağı MAC + yayın adresi
"""

from __future__ import annotations

import argparse
import sys


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m jarvis.pc_cli")
    p.add_argument("komut", choices=["spotify-durum", "profil", "mod", "sor", "wol", "monitor"])
    p.add_argument("deger", nargs="?")
    a = p.parse_args()

    if a.komut.startswith("spotify"):
        from jarvis.modules import spotify

        lists = spotify.playlists(refresh=True)
        print(f"{len(lists)} liste:", ", ".join(lists))
        print("Şu an:", spotify.now_playing().text)
    elif a.komut == "profil":
        from jarvis.modules import control_center

        if a.deger:
            print("Tamam." if control_center.set_profile(a.deger) else "Değiştirilemedi (log'a bak).")
        print("Seçili profil:", control_center.current() or "okunamadı")
    elif a.komut == "mod":
        from jarvis.modules import pc

        if a.deger not in pc.modes():
            print("Modlar:", ", ".join(pc.modes()))
            return 1
        failed = pc.run_mode(a.deger)
        print("Tamam." if not failed else f"Başarısız adımlar: {failed}")
    elif a.komut == "sor":
        from jarvis.router.intents import route

        r = route(a.deger or "")
        print("→ Claude'a giderdi." if r is None else f"[{r.intent}] {r.speak}")
        if r is not None:  # arka plandaki mod adımları (pencere açma) bitsin
            import threading

            for t in threading.enumerate():
                if t.name.startswith("mod-"):
                    t.join(60)
    elif a.komut == "wol":
        from jarvis.modules import pc

        print(pc.wol_info() or "Bağlı Ethernet kartı bulunamadı.")
    else:
        from jarvis.modules import pc

        for i, m in enumerate(pc.monitors()):
            print(i, "birincil" if m["primary"] else "yan", m["work"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
