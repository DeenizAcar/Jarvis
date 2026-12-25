"""YouTube hesap kurulumu ve elle deneme.

    uv run --no-sync python -m jarvis.youtube_cli giris secim_sende   # tarayıcıda Google izni (Deniz yapar)
    uv run --no-sync python -m jarvis.youtube_cli giris nedenmis
    uv run --no-sync python -m jarvis.youtube_cli durum               # bağlı hesaplar + son video + oy (tazeler)
    uv run --no-sync python -m jarvis.youtube_cli oy secim_sende      # son videonun A/B sayımı, ayrıntılı
    uv run --no-sync python -m jarvis.youtube_cli cikis <hesap>       # keyring'deki token'ı siler

Girişten sonra servis yeniden başlatılmadan çalışır (token keyring'den okunur).
"""

from __future__ import annotations

import sys

from jarvis.modules import votes, youtube


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:] if argv is None else argv
    cmd = args[0] if args else "durum"
    accs = youtube.accounts()
    if cmd in ("giris", "cikis", "oy") and (len(args) < 2 or args[1] not in accs):
        print(f"Hesap adı gerekli: {', '.join(accs)}")
        return 2
    try:
        if cmd == "giris":
            ch = youtube.login(args[1])
            print(f"Bağlandı: {accs[args[1]]['name']} → kanal \"{ch['title']}\" ({ch['id']}).")
            if ch["title"].casefold() != accs[args[1]]["name"].casefold():
                print("UYARI: kanal adı beklenenden farklı. Yanlış kanalı seçtiysen 'cikis' + 'giris' yap.")
            return 0
        if cmd == "cikis":
            youtube.logout(args[1])
            print("Silindi.")
            return 0
        if cmd == "durum":
            con = youtube.connected()
            for slug, acc in accs.items():
                print(f"- {acc['name']} ({slug}): {'bağlı' if slug in con else 'bağlı değil'}")
            if not con:
                return 0
            youtube.refresh()
            speak, display = youtube.report()
            print("\n" + "\n\n".join(display) + "\n\nSesli: " + " ".join(speak))
            return 0
        if cmd == "oy":
            ch = youtube.channel(args[1])
            v = youtube.latest_video(args[1], ch["uploads"])
            if not v:
                print("Public video yok.")
                return 0
            cs = youtube.comments(args[1], v["id"], ch["id"])
            res = votes.count_votes(cs)
            print(f"{v['title']} ({v['url']})\n{len(cs)} yorum → {res.summary()}")
            print(f"Kopya/tekrar oy: {res.duplicates}, belirsiz (A ve B birlikte): {res.ambiguous}, "
                  f"kanal sahibinin oyu: {res.owner_vote or '-'}")
            for q in res.quotes:
                print(f"  “{q['text']}” — {q['author']} ({q['vote']}, {q['likes']} beğeni)")
            return 0
    except youtube.YouTubeError as e:
        print(f"Hata: {e}")
        return 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
