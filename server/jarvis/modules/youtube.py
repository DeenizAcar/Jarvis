"""YouTube kanalları: son video istatistiği, yorumlar, A/B oyu, (ileride) yükleme. Video hattı V1–V2.

Data API v3, OAuth "masaüstü uygulaması" akışı (PKCE + 127.0.0.1 geri dönüşü). Ek paket yok (urllib).
- İstemci dosyası: Google Cloud → Kimlik bilgileri → OAuth istemcisi (Masaüstü) JSON'u →
  `%LOCALAPPDATA%\\Jarvis\\secrets\\youtube-client.json` (`[youtube] client_file`).
- Hesap başına giriş (Deniz yapar, tarayıcıda kanalı seçer):
  `uv run python -m jarvis.youtube_cli giris secim_sende`. Yenileme token'ı keyring'de `youtube_token_<hesap>`.
- Google Cloud'da uygulama "Testing" durumundaysa yenileme token'ı 7 günde ölür → "In production"a alınmalı
  (doğrulama gerekmez; giriş ekranında "Google bu uygulamayı doğrulamadı" uyarısı çıkar, Deniz geçer).

Anlık görüntü KV `youtube_stats` (hesap → kanal, son public video, oy). Kontrol: `refresh()` (zamanlayıcı
`[youtube] check_hours`, ayrıca sorulunca 30 dk'dan eskiyse). Sabah özeti satırları: `report()`.

Yükleme (`upload`) yazıldı ama V5'e kadar SADECE private: public'e izin, brief §2.3 / CLAUDE.md güncellenince açılır.
"""

from __future__ import annotations

import base64
import hashlib
import http.server
import json
import logging
import secrets as pysecrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime, timezone
from pathlib import Path

from jarvis.config import load_config
from jarvis.secrets import delete_secret, get_secret, set_secret
from jarvis.storage.db import kv_get, kv_set

log = logging.getLogger("jarvis.youtube")

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3/"
UPLOAD_API = "https://www.googleapis.com/upload/youtube/v3/"
# force-ssl: okuma + yorum yazma/sabitleme (V5 ilk yorum); upload: video yükleme (V5).
SCOPES = ["https://www.googleapis.com/auth/youtube.force-ssl", "https://www.googleapis.com/auth/youtube.upload"]
SNAPSHOT_KEY = "youtube_stats"
# V5'e kadar yalnızca bunlar (brief §2.3: public'e son tıklama Deniz'de; otomatik paylaşım kararı V5'te uygulanacak)
ALLOWED_PRIVACY = {"private"}


class YouTubeError(Exception):
    pass


class YouTubeAuthError(YouTubeError):
    """Giriş yok ya da yenileme token'ı geçersiz: Deniz `giris` komutunu yeniden çalıştırmalı."""


# ── HTTP (testlerde değiştirilir) ─────────────────────────────────────────────

def _http(method: str, url: str, data: bytes | None = None, headers: dict | None = None,
          timeout: float = 30) -> tuple[int, dict, bytes]:
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read()


def _json_or_error(status: int, body: bytes, what: str) -> dict:
    try:
        data = json.loads(body or b"{}")
    except ValueError:
        data = {}
    if status >= 400:
        err = data.get("error")
        msg = (err.get("message") if isinstance(err, dict) else data.get("error_description") or err) or body[:200]
        raise YouTubeError(f"{what}: HTTP {status}: {msg}")
    return data


# ── Hesaplar ve OAuth ────────────────────────────────────────────────────────

def accounts() -> dict[str, dict]:
    return load_config().youtube.accounts


def _token_key(slug: str) -> str:
    return f"youtube_token_{slug}"


def connected() -> list[str]:
    """Girişi yapılmış hesaplar (config sırasıyla)."""
    return [s for s in accounts() if get_secret(_token_key(s))]


def _client() -> dict:
    path = load_config().youtube.client_path()
    if not path.exists():
        raise YouTubeAuthError(f"OAuth istemci dosyası yok: {path}")
    raw = json.loads(path.read_text(encoding="utf-8"))
    c = raw.get("installed") or raw.get("web") or raw
    if not c.get("client_id") or not c.get("client_secret"):
        raise YouTubeAuthError("İstemci dosyasında client_id/client_secret yok.")
    return c


_access: dict[str, tuple[str, float]] = {}  # hesap → (erişim token'ı, bitiş zamanı)
_lock = threading.Lock()


def _access_token(slug: str) -> str:
    with _lock:
        tok = _access.get(slug)
        if tok and tok[1] > time.time() + 60:
            return tok[0]
        raw = get_secret(_token_key(slug))
        if not raw:
            raise YouTubeAuthError(f"{slug}: YouTube girişi yapılmamış.")
        refresh = json.loads(raw)["refresh_token"]
        c = _client()
        body = urllib.parse.urlencode({"client_id": c["client_id"], "client_secret": c["client_secret"],
                                       "refresh_token": refresh, "grant_type": "refresh_token"}).encode()
        status, _, data = _http("POST", TOKEN_URL, body, {"Content-Type": "application/x-www-form-urlencoded"})
        if status == 400 and b"invalid_grant" in data:
            raise YouTubeAuthError(f"{slug}: YouTube girişi geçersiz olmuş (yeniden giriş gerekli).")
        out = _json_or_error(status, data, "token yenileme")
        _access[slug] = (out["access_token"], time.time() + int(out.get("expires_in", 3600)))
        return out["access_token"]


def login(slug: str, open_browser: bool = True, timeout: int = 300) -> dict:
    """Tarayıcıda Google izni → yenileme token'ı keyring'e. Döner: bağlanan kanal bilgisi.
    Token hiçbir yere yazdırılmaz."""
    if slug not in accounts():
        raise YouTubeError(f"Bilinmeyen hesap: {slug}. Geçerli: {', '.join(accounts())}")
    c = _client()
    verifier = pysecrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = pysecrets.token_urlsafe(16)
    got: dict = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if "code" in q or "error" in q:
                got.update({k: v[0] for k, v in q.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            ok = "code" in got
            self.wfile.write(("<h2>Jarvis: " + ("YouTube bağlandı, pencereyi kapatabilirsin." if ok
                              else "Giriş tamamlanmadı.") + "</h2>").encode("utf-8"))

        def log_message(self, *_):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    redirect = f"http://127.0.0.1:{server.server_port}/"
    url = AUTH_URL + "?" + urllib.parse.urlencode({
        "client_id": c["client_id"], "redirect_uri": redirect, "response_type": "code",
        "scope": " ".join(SCOPES), "access_type": "offline", "prompt": "consent select_account",
        "code_challenge": challenge, "code_challenge_method": "S256", "state": state,
    })
    print("Tarayıcıda Google izin sayfası açılıyor. Açılmazsa bu adresi kopyala:\n" + url)
    if open_browser:
        webbrowser.open(url)
    server.timeout = 5
    deadline = time.time() + timeout
    try:
        while not got and time.time() < deadline:
            server.handle_request()
    finally:
        server.server_close()
    if "error" in got:
        raise YouTubeAuthError(f"Google izni verilmedi: {got['error']}")
    if not got:
        raise YouTubeAuthError("Süre doldu, izin gelmedi.")
    if got.get("state") != state:
        raise YouTubeAuthError("Güvenlik kontrolü (state) tutmadı, tekrar dene.")
    body = urllib.parse.urlencode({
        "client_id": c["client_id"], "client_secret": c["client_secret"], "code": got["code"],
        "redirect_uri": redirect, "grant_type": "authorization_code", "code_verifier": verifier,
    }).encode()
    status, _, data = _http("POST", TOKEN_URL, body, {"Content-Type": "application/x-www-form-urlencoded"})
    out = _json_or_error(status, data, "token alma")
    if not out.get("refresh_token"):
        raise YouTubeAuthError("Google yenileme token'ı vermedi (izin sayfasında tüm izinleri onayla).")
    set_secret(_token_key(slug), json.dumps({"refresh_token": out["refresh_token"], "scope": out.get("scope", "")}))
    _access[slug] = (out["access_token"], time.time() + int(out.get("expires_in", 3600)))
    return channel(slug)


def logout(slug: str) -> None:
    delete_secret(_token_key(slug))
    _access.pop(slug, None)


# ── Okuma ────────────────────────────────────────────────────────────────────

def _get(slug: str, path: str, **params) -> dict:
    url = API + path + "?" + urllib.parse.urlencode(params)
    status, _, body = _http("GET", url, headers={"Authorization": f"Bearer {_access_token(slug)}"})
    if status == 401:  # erişim token'ı erken düşmüş olabilir: bir kez yenile
        _access.pop(slug, None)
        status, _, body = _http("GET", url, headers={"Authorization": f"Bearer {_access_token(slug)}"})
    return _json_or_error(status, body, path)


def channel(slug: str) -> dict:
    """Bağlı kanal: {id, title, uploads}."""
    data = _get(slug, "channels", part="snippet,contentDetails,statistics", mine="true")
    items = data.get("items") or []
    if not items:
        raise YouTubeError(f"{slug}: bu Google hesabında YouTube kanalı yok (girişte kanalı seç).")
    ch = items[0]
    return {"id": ch["id"], "title": ch["snippet"]["title"],
            "uploads": ch["contentDetails"]["relatedPlaylists"]["uploads"],
            "subscribers": _int(ch.get("statistics", {}).get("subscriberCount"))}


def _int(v) -> int | None:
    return int(v) if v not in (None, "") else None


def latest_video(slug: str, uploads: str) -> dict | None:
    """Son PUBLIC video (private/planlanmış olanlar atlanır)."""
    pl = _get(slug, "playlistItems", part="contentDetails", playlistId=uploads, maxResults=15)
    ids = [i["contentDetails"]["videoId"] for i in pl.get("items") or []]
    if not ids:
        return None
    vids = _get(slug, "videos", part="snippet,statistics,status", id=",".join(ids)).get("items") or []
    public = [v for v in vids if v.get("status", {}).get("privacyStatus") == "public"]
    if not public:
        return None
    v = max(public, key=lambda v: v["snippet"]["publishedAt"])
    st = v.get("statistics", {})
    return {"id": v["id"], "title": v["snippet"]["title"], "published": v["snippet"]["publishedAt"],
            "views": _int(st.get("viewCount")), "likes": _int(st.get("likeCount")),
            "comments": _int(st.get("commentCount")), "url": f"https://youtu.be/{v['id']}"}


def comments(slug: str, video_id: str, owner_channel_id: str | None = None, limit: int | None = None) -> list[dict]:
    """Videonun yorumları (üst yorumlar + gelen yanıtlar), votes.py biçiminde."""
    limit = limit or load_config().youtube.max_comments
    out: list[dict] = []
    token = None
    while len(out) < limit:
        params = {"part": "snippet,replies", "videoId": video_id, "maxResults": 100, "textFormat": "plainText",
                  "order": "time"}
        if token:
            params["pageToken"] = token
        try:
            data = _get(slug, "commentThreads", **params)
        except YouTubeError as e:
            if "disabled comments" in str(e).lower() or "commentsDisabled" in str(e):
                return out
            raise
        for th in data.get("items") or []:
            top = th["snippet"]["topLevelComment"]
            out.append(_comment(top, owner_channel_id))
            for rep in (th.get("replies") or {}).get("comments") or []:
                out.append(_comment(rep, owner_channel_id))
        token = data.get("nextPageToken")
        if not token:
            break
    return out[:limit]


def _comment(c: dict, owner: str | None) -> dict:
    s = c["snippet"]
    author_id = (s.get("authorChannelId") or {}).get("value")
    return {"platform": "youtube", "id": c.get("id"), "author_id": author_id,
            "author": s.get("authorDisplayName"), "text": s.get("textOriginal") or s.get("textDisplay") or "",
            "likes": s.get("likeCount") or 0, "published": s.get("publishedAt"),
            "is_owner": bool(owner and author_id == owner)}


def first_video(query: str) -> str | None:
    """Aramadaki ilk videonun kimliği (bağlı ilk hesabın token'ıyla). "YouTube <arama>" komutu için."""
    con = connected()
    if not con:
        return None
    items = _get(con[0], "search", part="id", q=query, type="video", maxResults=1,
                 regionCode="TR", relevanceLanguage="tr").get("items") or []
    return items[0]["id"]["videoId"] if items else None


# ── Anlık görüntü ────────────────────────────────────────────────────────────

def snapshot() -> dict:
    raw = kv_get(SNAPSHOT_KEY)
    return json.loads(raw) if raw else {}


def check_account(slug: str) -> dict:
    """Bir hesabın kanalını, son videosunu ve (hikâye kanalıysa) oyunu okur."""
    from jarvis.modules import votes

    acc = accounts()[slug]
    ch = channel(slug)
    video = latest_video(slug, ch["uploads"])
    entry = {"name": acc.get("name", slug), "channel_id": ch["id"], "channel_title": ch["title"],
             "subscribers": ch["subscribers"], "video": video, "votes": None,
             "checked": datetime.now().isoformat(timespec="seconds")}
    if video and acc.get("votes"):
        res = votes.count_votes(comments(slug, video["id"], ch["id"]))
        entry["votes"] = {"a": res.a, "b": res.b, "pct_a": res.pct_a, "pct_b": res.pct_b, "winner": res.winner,
                          "owner_vote": res.owner_vote, "tiebreak": res.tiebreak, "comments": res.comments, "duplicates": res.duplicates,
                          "ambiguous": res.ambiguous, "quotes": res.quotes, "platforms": ["youtube"]}
    return entry


VOTE_FILE_HOURS = 24  # oy sonucu dosyası yayından bu kadar sonra yazılır (SecimliTiktok: sayım 24 saatte)


def vote_markdown(entry: dict) -> str:
    """Oy sonucu dosyası: kazanan + yüzdeler + gerçek yorumlar + bölüm JSON'una girecek `previousResult` taslağı.
    Seçenek adları (label) bölümün kendisinden gelir; burada bilinmez, üretimi yapan oturum doldurur."""
    v, vt = entry["video"], entry["votes"]
    win = {"A": "A kazandı", "B": "B kazandı"}.get(vt["winner"], "Berabere")
    lines = [f"# Oy sonucu: {v['title']}", "", f"{entry['name']} · {v['url']} · yayın {v['published'][:10]}", "",
             f"**{win}:** A %{vt['pct_a']} ({vt['a']} oy) · B %{vt['pct_b']} ({vt['b']} oy)", "",
             f"- Bakılan yorum: {vt['comments']} (platform: {', '.join(vt.get('platforms', ['youtube']))})",
             f"- Aynı hesabın fazladan oyları (sayılmadı): {vt['duplicates']}",
             f"- A ve B birlikte geçen yorumlar (sayılmadı): {vt['ambiguous']}",
             f"- Senin oyun (sadece beraberlikte sayılır): {vt['owner_vote'] or '-'}" + (" → beraberliği bozdu" if vt.get('tiebreak') else ""), ""]
    if vt.get("quotes"):
        lines += ["## Videoda gösterilebilecek gerçek yorumlar", ""]
        lines += [f"- “{q['text']}” — {q['author']} ({q['vote']}, {q['likes']} beğeni)" for q in vt["quotes"]]
        lines.append("")
    prev = {"question": "?", "options": [{"key": "A", "label": "?", "percent": vt["pct_a"]},
                                         {"key": "B", "label": "?", "percent": vt["pct_b"]}],
            "winner": vt["winner"], "comments": [{"user": q["author"], "text": q["text"]} for q in vt.get("quotes", [])]}
    lines += ["## `previousResult` taslağı (soru ve seçenek adlarını önceki bölümden doldur)", "", "```json",
              json.dumps(prev, ensure_ascii=False, indent=2), "```", ""]
    return "\n".join(lines)


def write_vote_files(snap: dict, now: datetime | None = None) -> list[Path]:
    """Hikâye kanallarında yayından 24 saat geçmiş ve oyu olan son video için Masaüstü\\Jarvis\\oy-<video>.md
    yazar; her video için BİR kez (KV `vote_file_<id>`) ve telefona tek bildirim."""
    from jarvis.modules.topics import desktop

    now = now or datetime.now().astimezone()
    written = []
    for slug, e in snap.items():
        v, vt = e.get("video"), e.get("votes")
        if not v or not vt or not vt["a"] + vt["b"] or kv_get(f"vote_file_{v['id']}"):
            continue
        if _ago(v["published"], now)[0] < VOTE_FILE_HOURS:
            continue
        if vt["winner"] is None:  # berabere: Deniz hakem yorumu atsın (bir kez haber ver), sonra dosya yazılır
            if not kv_get(f"vote_tie_{v['id']}"):
                kv_set(f"vote_tie_{v['id']}", now.isoformat(timespec="seconds"))
                try:
                    from jarvis.notify.fcm import send

                    send(f"{e['name']}: oylar berabere", f"{v['title']}: A {vt['a']} · B {vt['b']}. Kazananı "
                         "belirlemek için kendi kanalından A ya da B yorumu at.", "sosyal")
                except Exception as ne:
                    log.warning("Beraberlik bildirimi gönderilemedi: %s", ne)
            continue
        folder = desktop() / "Jarvis"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"oy-{slug}-{v['published'][:10]}-{v['id']}.md"
        path.write_text(vote_markdown(e), encoding="utf-8")
        kv_set(f"vote_file_{v['id']}", path.name)
        written.append(path)
        log.info("Oy sonucu yazıldı: %s", path)
        try:
            from jarvis.notify.fcm import send

            win = "berabere" if vt["winner"] is None else f"{vt['winner']} kazandı"
            send(f"{e['name']}: oy sonucu", f"{v['title']}: {win} (A %{vt['pct_a']} · B %{vt['pct_b']}). "
                 "Ayrıntı masaüstünde, Jarvis klasöründe.", "sosyal")
        except Exception as ne:
            log.warning("Oy bildirimi gönderilemedi: %s", ne)
    return written


def refresh() -> dict:
    """Bağlı tüm hesapları okur, KV'ye yazar. Hesaplardan biri hata verirse eskisi kalır ve hata yükseltilir
    (zamanlayıcıdaki `school.checked` üst üste hatada tek bildirim atar)."""
    snap = snapshot()
    errors = []
    for slug in connected():
        try:
            snap[slug] = check_account(slug)
        except YouTubeError as e:
            errors.append(str(e))
            log.warning("YouTube %s okunamadı: %s", slug, e)
    for slug in list(snap):
        if slug not in accounts():
            snap.pop(slug)
    kv_set(SNAPSHOT_KEY, json.dumps(snap, ensure_ascii=False))
    try:
        write_vote_files(snap)
    except OSError as e:
        log.warning("Oy dosyası yazılamadı: %s", e)
    if errors:
        raise YouTubeError("; ".join(errors))
    return snap


def stats(max_age_min: int = 30) -> dict:
    """Kayıtlı görüntü; bağlı bir hesabın verisi eskiyse tazeler (hata olursa kayıtlıyla devam)."""
    snap = snapshot()
    now = datetime.now()
    stale = [s for s in connected() if s not in snap or
             (now - datetime.fromisoformat(snap[s]["checked"])).total_seconds() > max_age_min * 60]
    if stale:
        try:
            snap = refresh()
        except YouTubeError as e:
            log.warning("YouTube tazelenemedi: %s", e)
            snap = snapshot()
    return snap


# ── Rapor (sabah özeti, "son videom kaç izlendi") ────────────────────────────

def fmt_n(n: int | None) -> str:
    return "?" if n is None else f"{n:,}".replace(",", ".")


def _ago(published: str, now: datetime) -> tuple[float, str]:
    pub = datetime.fromisoformat(published.replace("Z", "+00:00"))
    hours = (now.astimezone(timezone.utc) - pub).total_seconds() / 3600
    if hours < 1:
        return hours, "az önce"
    if hours < 24:
        return hours, f"{int(hours)} saat önce"
    return hours, f"{int(hours // 24)} gün önce"


def _spoken_counts(v: dict) -> str:
    parts = [f"{v['views']} izlenme" if v.get("views") is not None else None,
             f"{v['likes']} beğeni" if v.get("likes") is not None else None,
             f"{v['comments']} yorum" if v.get("comments") is not None else None]
    return ", ".join(p for p in parts if p)


VOTE_AFTER_HOURS = 20  # oy sonucu sesli söylenmeden önce yayından geçmesi gereken süre (sayım 24 saatte)


def report(snap: dict | None = None, now: datetime | None = None) -> tuple[list[str], list[str]]:
    """(speak, display) satırları; verisi olmayan hesap için satır yok."""
    snap = snapshot() if snap is None else snap
    now = now or datetime.now().astimezone()
    speak, display = [], []
    for slug, acc in accounts().items():
        e = snap.get(slug)
        if not e or not e.get("video"):
            continue
        v = e["video"]
        hours, ago = _ago(v["published"], now)
        name = acc.get("name", slug)
        s = f"{name}: YouTube son videosu {_spoken_counts(v)}."
        d = (f"**{name}** · YouTube: [{v['title']}]({v['url']}) ({ago})\n"
             f"- {fmt_n(v.get('views'))} izlenme · {fmt_n(v.get('likes'))} beğeni · {fmt_n(v.get('comments'))} yorum")
        vt = e.get("votes")
        if vt and vt["a"] + vt["b"]:
            line = f"A %{vt['pct_a']} ({vt['a']}) · B %{vt['pct_b']} ({vt['b']})"
            line += " · berabere" if vt["winner"] is None else f" · önde: {vt['winner']}"
            if hours < 24:
                line += " _(sayım yayından 24 saat sonra)_"
            d += f"\n- Oy: {line}"
            if hours >= VOTE_AFTER_HOURS:
                s += (" Oylar berabere." if vt["winner"] is None
                      else f" Oylarda {vt['winner']} önde, yüzde {max(vt['pct_a'], vt['pct_b'])}.")
            for q in vt.get("quotes") or []:
                d += f"\n  > “{q['text']}” — {q['author']} ({q['vote']})"
        speak.append(s)
        display.append(d)
    return speak, display


# ── Yükleme (V5; şimdilik yalnız private, gece denenmedi) ──────────────────

def upload(slug: str, video: Path, title: str, description: str = "", tags: list[str] | None = None,
           privacy: str = "private", thumbnail: Path | None = None, synthetic: bool = False,
           made_for_kids: bool = False) -> str:
    """Videoyu yükler, video kimliğini döner. Kota: yükleme pahalı (günlük kotanın büyük kısmı)."""
    if privacy not in ALLOWED_PRIVACY:
        raise YouTubeError(f"'{privacy}' yüklemeye henüz izin yok (V5'e kadar sadece private).")
    if len(title) > 100:
        raise YouTubeError("Başlık 100 karakteri geçiyor.")
    meta = {"snippet": {"title": title, "description": description, "tags": tags or [], "categoryId": "24"},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": made_for_kids,
                       "containsSyntheticMedia": synthetic}}
    size = video.stat().st_size
    auth = {"Authorization": f"Bearer {_access_token(slug)}"}
    status, headers, body = _http(
        "POST", UPLOAD_API + "videos?uploadType=resumable&part=snippet,status",
        json.dumps(meta).encode("utf-8"),
        {**auth, "Content-Type": "application/json; charset=UTF-8",
         "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)})
    _json_or_error(status, body, "yükleme başlatma")
    location = next((v for k, v in headers.items() if k.lower() == "location"), None)
    if not location:
        raise YouTubeError("Yükleme adresi (Location) gelmedi.")
    status, _, body = _http("PUT", location, video.read_bytes(), {**auth, "Content-Type": "video/mp4"},
                            timeout=600)
    vid = _json_or_error(status, body, "yükleme")["id"]
    if thumbnail:
        ctype = "image/png" if thumbnail.suffix.lower() == ".png" else "image/jpeg"
        status, _, body = _http("POST", UPLOAD_API + f"thumbnails/set?videoId={vid}", thumbnail.read_bytes(),
                                {**auth, "Content-Type": ctype}, timeout=120)
        try:
            _json_or_error(status, body, "kapak")
        except YouTubeError as e:  # kapak için kanalın telefonla doğrulanmış olması gerekir
            log.warning("Video yüklendi (%s) ama kapak yüklenemedi: %s", vid, e)
    log.info("YouTube'a yüklendi: %s (%s)", vid, privacy)
    return vid
