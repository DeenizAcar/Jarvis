"""Video hesapları, iki platform birlikte (YouTube + TikTok): hesap başına rapor satırı ve birleşik A/B oyu.

- YouTube anlık görüntüsü `youtube.snapshot()` (Data API), TikTok'unki `tiktok.snapshot()` (Studio).
- Oy: aynı bölümün iki platformdaki yorumları toplanır (`votes.count_votes`, platform + yazar = bir hesap).
  "Aynı bölüm" = iki platformdaki son videoların yayın zamanı en çok `SAME_EPISODE_HOURS` farklı.
- Rapor/özet TikTok için tarayıcı AÇMAZ (zamanlanmış kontrolün kaydını kullanır).
"""

from __future__ import annotations

from datetime import datetime

from jarvis.modules import votes

SAME_EPISODE_HOURS = 36
VOTE_AFTER_HOURS = 20  # oy sonucu sesli söylenmeden önce yayından geçmesi gereken süre (sayım 24 saatte)
LABEL = {"youtube": "YouTube", "tiktok": "TikTok"}


def vote_dict(comments: list[dict], platforms: list[str]) -> dict:
    res = votes.count_votes(comments)
    return {"a": res.a, "b": res.b, "pct_a": res.pct_a, "pct_b": res.pct_b, "winner": res.winner,
            "owner_vote": res.owner_vote, "tiebreak": res.tiebreak, "comments": res.comments,
            "duplicates": res.duplicates, "ambiguous": res.ambiguous, "quotes": res.quotes, "platforms": platforms}


def _ts(iso: str) -> float:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()


def same_episode(v1: dict | None, v2: dict | None) -> bool:
    return bool(v1 and v2 and abs(_ts(v1["published"]) - _ts(v2["published"])) <= SAME_EPISODE_HOURS * 3600)


def tiktok_comments_for(slug: str, yt_video: dict | None) -> list[dict]:
    """YouTube'daki son videoyla aynı bölümse TikTok yorumları (kayıtlı görüntüden), değilse boş."""
    from jarvis.modules import tiktok

    e = tiktok.snapshot().get(slug) or {}
    if not same_episode(yt_video, e.get("video")):
        return []
    return e.get("comment_list") or []


def combined_votes(slug: str, yt_video: dict | None, yt_comments: list[dict]) -> dict:
    """YouTube yorumları + (aynı bölümse) TikTok yorumları → oy sözlüğü."""
    tt = tiktok_comments_for(slug, yt_video)
    platforms = ["youtube"] + (["tiktok"] if tt else [])
    return vote_dict(yt_comments + tt, platforms)


def connected() -> bool:
    from jarvis.modules import tiktok, youtube

    return bool(youtube.connected() or tiktok.connected())


def accounts() -> dict[str, dict]:
    from jarvis.modules import tiktok, youtube

    accs = dict(youtube.accounts())
    for k, v in tiktok.accounts().items():
        accs.setdefault(k, v)
    return accs


def _spoken_counts(v: dict) -> str:
    parts = [f"{v['views']} izlenme" if v.get("views") is not None else None,
             f"{v['likes']} beğeni" if v.get("likes") is not None else None,
             f"{v['comments']} yorum" if v.get("comments") is not None else None]
    return ", ".join(p for p in parts if p)


def account_votes(yt: dict | None, tt: dict | None) -> tuple[dict | None, dict | None]:
    """(oy, oyun ait olduğu video): YouTube kaydındaki (birleşik) oy; yoksa TikTok'unki."""
    if yt and yt.get("votes"):
        return yt["votes"], yt.get("video")
    if tt and tt.get("votes"):
        return tt["votes"], tt.get("video")
    return None, None


def report(yt_snap: dict | None = None, tt_snap: dict | None = None, now: datetime | None = None,
           platforms: tuple[str, ...] = ("youtube", "tiktok")) -> tuple[list[str], list[str]]:
    """(speak, display) hesap başına; verisi olmayan platform/hesap için satır yok."""
    from jarvis.modules import tiktok, youtube

    yt_snap = (youtube.snapshot() if yt_snap is None else yt_snap) if "youtube" in platforms else {}
    tt_snap = (tiktok.snapshot() if tt_snap is None else tt_snap) if "tiktok" in platforms else {}
    now = now or datetime.now().astimezone()
    speak, display = [], []
    for slug, acc in accounts().items():
        yt = yt_snap.get(slug) if (yt_snap.get(slug) or {}).get("video") else None
        tt = tt_snap.get(slug) if (tt_snap.get(slug) or {}).get("video") else None
        if not yt and not tt:
            continue
        name = acc.get("name", slug)
        said, shown = [], [f"**{name}**"]
        for label, e in (("YouTube", yt), ("TikTok", tt)):
            if not e:
                continue
            v = e["video"]
            _, ago = youtube._ago(v["published"], now)
            said.append(f"{label} son videosu {_spoken_counts(v)}")
            shown.append(f"- {label}: [{v['title']}]({v['url']}) ({ago}) · {youtube.fmt_n(v.get('views'))} izlenme · "
                         f"{youtube.fmt_n(v.get('likes'))} beğeni · {youtube.fmt_n(v.get('comments'))} yorum")
        s = f"{name}: " + "; ".join(said) + "."
        vt, vv = account_votes(yt, tt)
        if vt and vt["a"] + vt["b"]:
            hours, _ = youtube._ago(vv["published"], now)
            line = f"A %{vt['pct_a']} ({vt['a']}) · B %{vt['pct_b']} ({vt['b']})"
            line += " · berabere" if vt["winner"] is None else f" · önde: {vt['winner']}"
            line += " · " + " + ".join(LABEL.get(p, p) for p in vt.get("platforms", []))
            if hours < 24:
                line += " _(sayım yayından 24 saat sonra)_"
            shown.append(f"- Oy: {line}")
            if hours >= VOTE_AFTER_HOURS:
                s += (" Oylar berabere." if vt["winner"] is None
                      else f" Oylarda {vt['winner']} önde, yüzde {max(vt['pct_a'], vt['pct_b'])}.")
            for q in vt.get("quotes") or []:
                shown.append(f"  > “{q['text']}” — {q['author']} ({q['vote']})")
        speak.append(s)
        display.append("\n".join(shown))
    return speak, display
