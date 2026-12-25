"""TikTok hesap kurulumu ve elle deneme.

    uv run --no-sync python -m jarvis.tiktok_cli giris secim_sende   # düz Chrome penceresi: Deniz girer, pencereyi kapatır
    uv run --no-sync python -m jarvis.tiktok_cli giris nedenmis
    uv run --no-sync python -m jarvis.tiktok_cli durum               # bağlı hesaplar + son video (Studio'dan okur)
    uv run --no-sync python -m jarvis.tiktok_cli oy secim_sende      # son videonun A/B sayımı (sadece TikTok yorumları)
    uv run --no-sync python -m jarvis.tiktok_cli kesfet <hesap>      # geliştirme: Studio'nun JSON isteklerini dosyaya yazar
"""

from __future__ import annotations

import sys

from jarvis.modules import tiktok


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:] if argv is None else argv
    cmd = args[0] if args else "durum"
    accs = tiktok.accounts()
    if cmd in ("giris", "oy", "kesfet", "cikis") and (len(args) < 2 or args[1] not in accs):
        print(f"Hesap adı gerekli: {', '.join(accs)}")
        return 2
    try:
        if cmd == "giris":
            slug = args[1]
            print(f"{accs[slug]['name']} için Chrome penceresi açılıyor. TikTok'a bu hesapla gir, "
                  "Studio açılınca pencereyi KAPAT.")
            tiktok.login(slug)
            print("Pencere kapandı, oturum kontrol ediliyor…")
            info = tiktok.verify(slug)
            print(f"Bağlandı: {accs[slug]['name']} → TikTok \"{info.get('nickname') or info.get('unique_id') or '?'}\".")
            return 0
        if cmd == "cikis":
            tiktok.logout(args[1])
            print("Profil silindi.")
            return 0
        if cmd == "kesfet":
            print(tiktok.probe(args[1], headless="--gizli" in args))
            return 0
        if cmd == "durum":
            con = tiktok.connected()
            for slug, acc in accs.items():
                print(f"- {acc['name']} ({slug}): {'bağlı' if slug in con else 'bağlı değil'}")
            if not con:
                return 0
            tiktok.refresh()
            from jarvis.modules import social

            speak, display = social.report(platforms=("tiktok",))
            print("\n" + "\n\n".join(display) + "\n\nSesli: " + " ".join(speak))
            return 0
        if cmd == "oy":
            from jarvis.modules import votes

            e = tiktok.check_account(args[1], with_comments=True)
            v = e.get("video")
            if not v:
                print("Video yok.")
                return 0
            res = votes.count_votes(e.get("comment_list") or [])
            print(f"{v['title']} ({v['url']})\n{len(e.get('comment_list') or [])} yorum → {res.summary()}")
            print(f"Kopya/tekrar oy: {res.duplicates}, belirsiz (A ve B birlikte): {res.ambiguous}, "
                  f"hesap sahibinin oyu: {res.owner_vote or '-'}")
            for q in res.quotes:
                print(f"  “{q['text']}” — {q['author']} ({q['vote']}, {q['likes']} beğeni)")
            return 0
    except tiktok.TikTokError as e:
        print(f"Hata: {e}")
        return 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
