"""TikTok hesapları: son videonun izlenme/beğeni/yorum sayısı ve yorumları (video hattı V1–V2).

TikTok'un açık bir okuma API'si yok → TikTok Studio, Playwright + hesap başına KALICI tarayıcı profili
(`%LOCALAPPDATA%\\Jarvis\\tiktok_profiles\\<hesap>`), sistem Chrome'u (`[tiktok] channel`, indirme yok).
- Giriş (Deniz yapar): `uv run --no-sync python -m jarvis.tiktok_cli giris <hesap>` → otomasyonsuz, düz bir Chrome penceresi
  açılır (Google/TikTok otomasyonlu tarayıcıda girişi engelleyebiliyor), Deniz girer ve pencereyi kapatır.
  Şifre/CAPTCHA'yı Jarvis ASLA girmez/çözmez. Oturum çerezleri profilde kalır.
- Okuma: Studio sayfaları açılır, sayfanın kendi yaptığı JSON istekleri dinlenir (DOM'dan daha sağlam).
  Adresler/anahtarlar tek yerde: `SEL`. Bot tespiti riski: günde birkaç kontrol, insan hızında bekleme.
- Hata olursa ekran görüntüsü + log: `%LOCALAPPDATA%\\Jarvis\\debug\\tiktok`.

Anlık görüntü KV `tiktok_stats` (hesap → son video + yorumlar). Kırılgan modül: TikTok arayüzü değişirse
`SEL` güncellenir; hata `school.checked("tiktok")` ile üst üste 3 kez olursa tek bildirim atar.
"""

from __future__ import annotations

import json
import logging
import random
import subprocess
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from jarvis.config import LOCAL_DIR, load_config
from jarvis.storage.db import kv_get, kv_set

log = logging.getLogger("jarvis.tiktok")

PROFILES_DIR = LOCAL_DIR / "tiktok_profiles"
DEBUG_DIR = LOCAL_DIR / "debug" / "tiktok"
SNAPSHOT_KEY = "tiktok_stats"

# Adresler, ağ istekleri ve alan adları TEK YERDE (TikTok değiştirirse sadece burası).
SEL = {
    "login_url": "https://www.tiktok.com/login",
    "studio_url": "https://www.tiktok.com/tiktokstudio",
    "content_url": "https://www.tiktok.com/tiktokstudio/content",
    "comments_url": "https://www.tiktok.com/tiktokstudio/comment",
    # Giriş yapılmamışsa Studio bu adrese yönlendirir
    "login_redirect": "/login",
    # "Gönderiler" sayfasının kendi yaptığı istek (imzalı; biz yapmayız, yanıtını dinleriz)
    "item_list_api": "/tiktok/creator/manage/item_list/v1/",
    # Hesap bilgisi (GET, imzasız): {userId, userBaseInfo.UserProfile.UserBase.{NickName, UniqId}}
    "user_api": "/tiktokstudio/api/web/user",
    # Yorumlar (POST JSON, imzasız; Studio'nun "Yorumlar → video" sayfasıyla aynı gövde, 50'şer)
    "comments_api": "/tiktokstudio/api/web/commentsV2",
    # item_list alanları: herkese açık + yayında
    "public_visibility": 1,
    "published_status": 102,
    "video_url": "https://www.tiktok.com/@{user}/video/{id}",
}

# Studio'da (aynı köken, oturum çerezleriyle) çalışan yorum okuyucu: insan hızında, sayfa başı 50.
_COMMENTS_JS = """
async ([path, itemId, start, end, max]) => {
  const out = []; let cursor = null;
  for (let i = 0; i < 20 && out.length < max; i++) {
    const range = {startDate: String(start), endDate: String(end)};
    const body = {count: "50", query: {sortOrders: [{fieldName: "create_time", order: 2}], searchConditions: [],
                  filterConditions: [{fieldName: "item_id", op: 0, field: itemId}], dateRange: range}, dateRange: range};
    if (cursor) body.cursor = cursor;
    const r = await fetch(path, {method: "POST", headers: {"content-type": "application/json"},
                                 body: JSON.stringify(body), credentials: "include"});
    if (!r.ok) throw new Error("yorumlar HTTP " + r.status);
    const j = await r.json();
    for (const c of (j.comments || [])) out.push(c);
    if (!j.hasMore || !j.cursor) break;
    cursor = j.cursor;
    await new Promise(s => setTimeout(s, 1500 + Math.random() * 2500));
  }
  return out;
}
"""

CHROME_PATHS = {
    "chrome": [Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
               Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")],
    "msedge": [Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
               Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")],
}


class TikTokError(Exception):
    pass


class TikTokAuthError(TikTokError):
    """Profilde oturum yok ya da düşmüş: Deniz `giris` komutunu yeniden çalıştırmalı."""


def accounts() -> dict[str, dict]:
    cfg = load_config()
    return cfg.tiktok.accounts or cfg.youtube.accounts


def profile_dir(slug: str) -> Path:
    return PROFILES_DIR / slug


def _pause(lo: float = 1.5, hi: float = 4.0) -> None:
    """İnsan hızı."""
    time.sleep(random.uniform(lo, hi))


def _browser_exe() -> Path:
    ch = load_config().tiktok.channel
    for p in CHROME_PATHS.get(ch, []):
        if p.exists():
            return p
    raise TikTokError(f"Tarayıcı bulunamadı ({ch}).")


# ── Giriş ───────────────────────────────────────────────────────────────────

def login(slug: str, wait: bool = True) -> subprocess.Popen:
    """Hesabın profiliyle DÜZ (otomasyonsuz) bir tarayıcı penceresi açar; Deniz giriş yapıp kapatır."""
    if slug not in accounts():
        raise TikTokError(f"Bilinmeyen hesap: {slug}. Geçerli: {', '.join(accounts())}")
    prof = profile_dir(slug)
    prof.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen([str(_browser_exe()), f"--user-data-dir={prof}", "--no-first-run",
                             "--no-default-browser-check", "--new-window", SEL["login_url"]])
    if wait:
        proc.wait()
    return proc


def has_profile(slug: str) -> bool:
    return (profile_dir(slug) / "Default").exists()


def connected() -> list[str]:
    """Girişi yapılmış (KV'de doğrulanmış) hesaplar, config sırasıyla."""
    ok = json.loads(kv_get("tiktok_connected") or "{}")
    return [s for s in accounts() if ok.get(s) and has_profile(s)]


def _mark_connected(slug: str, value: bool) -> None:
    ok = json.loads(kv_get("tiktok_connected") or "{}")
    ok[slug] = value
    kv_set("tiktok_connected", json.dumps(ok))


# ── Tarayıcı ────────────────────────────────────────────────────────────────

def _user_agent() -> str | None:
    """Gizli (headless) modda "HeadlessChrome" yazmasın: kurulu sürümle normal Chrome kimliği."""
    try:
        exe = _browser_exe()
        majors = [int(d.name.split(".")[0]) for d in exe.parent.iterdir()
                  if d.is_dir() and d.name.split(".")[0].isdigit()]
    except (TikTokError, OSError):
        return None
    if not majors:
        return None
    return (f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
            f"Chrome/{max(majors)}.0.0.0 Safari/537.36")


@contextmanager
def _browser(slug: str, headless: bool | None = None):
    """Hesabın kalıcı profiliyle Playwright bağlamı (sistem Chrome'u)."""
    from playwright.sync_api import Error as PwError, sync_playwright

    if not has_profile(slug):
        raise TikTokAuthError(f"{slug}: TikTok profili yok (giris komutunu çalıştır).")
    cfg = load_config().tiktok
    headless = cfg.headless if headless is None else headless
    extra = {"user_agent": ua} if headless and (ua := _user_agent()) else {}
    with sync_playwright() as p:
        try:
            ctx = p.chromium.launch_persistent_context(
                str(profile_dir(slug)), channel=cfg.channel, headless=headless,
                ignore_default_args=["--enable-automation"],
                args=["--disable-blink-features=AutomationControlled", "--no-first-run"],
                viewport={"width": 1366, "height": 860}, locale="tr-TR", **extra)
        except PwError as e:  # ör. profil başka bir pencerede açık
            raise TikTokError(f"{slug}: tarayıcı açılamadı (giriş penceresi açık mı?): {str(e)[:200]}") from e
        try:
            yield ctx
        finally:
            ctx.close()


def _shot(page, slug: str, what: str) -> Path | None:
    try:
        DEBUG_DIR.mkdir(parents=True, exist_ok=True)
        path = DEBUG_DIR / f"{datetime.now():%Y%m%d-%H%M%S}-{slug}-{what}.png"
        page.screenshot(path=str(path))
        log.warning("TikTok %s: %s, ekran görüntüsü %s", slug, what, path)
        return path
    except Exception as e:  # noqa: BLE001
        log.warning("Ekran görüntüsü alınamadı: %s", e)
        return None


# ── Ayrıştırma (saf, testlerde sahte JSON) ──────────────────────────────────

def parse_user(data: dict) -> dict:
    base = (((data.get("userBaseInfo") or {}).get("UserProfile") or {}).get("UserBase") or {})
    return {"uid": str(data.get("userId") or base.get("Id") or ""), "nickname": base.get("NickName") or "",
            "unique_id": base.get("UniqId") or ""}


def _iso(epoch) -> str:
    return datetime.fromtimestamp(int(epoch), timezone.utc).isoformat().replace("+00:00", "Z")


def _n(v) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def parse_latest(items_json: dict, unique_id: str = "") -> dict | None:
    """item_list yanıtından son herkese açık ve yayında video (youtube.latest_video ile aynı biçim)."""
    items = [i for i in items_json.get("item_list") or []
             if i.get("visibility") == SEL["public_visibility"] and i.get("status") == SEL["published_status"]]
    if not items:
        return None
    v = max(items, key=lambda i: int(i.get("post_time") or i.get("create_time") or 0))
    desc = (v.get("desc") or "").strip()
    title = desc.split("\n")[0]
    if len(title) > 80:
        title = title[:77].rstrip() + "…"
    return {"id": str(v["item_id"]), "title": title or "(açıklamasız video)",
            "published": _iso(v.get("post_time") or v.get("create_time")),
            "views": _n(v.get("play_count")), "likes": _n(v.get("like_count")),
            "comments": _n(v.get("comment_count")), "shares": _n(v.get("share_count")),
            "url": SEL["video_url"].format(user=unique_id, id=v["item_id"]) if unique_id
            else f"https://www.tiktok.com/video/{v['item_id']}"}


def parse_comments(raw: list[dict], owner_uid: str = "") -> list[dict]:
    """commentsV2 yorumları → votes.py biçimi (platform "tiktok")."""
    out = []
    for c in raw:
        u = c.get("user") or {}
        uid = str(u.get("uid") or "")
        out.append({"platform": "tiktok", "id": str(c.get("commentId") or ""), "author_id": uid or None,
                    "author": u.get("nickname") or u.get("uniqueId"), "text": c.get("text") or "",
                    "likes": _n(c.get("likeCount")) or 0,
                    "published": _iso(c["createTime"]) if c.get("createTime") else None,
                    "is_owner": bool(owner_uid and uid == owner_uid)})
    return out


# ── Studio'dan okuma ────────────────────────────────────────────────────────

def _open_studio(ctx, slug: str):
    """İçerik sayfasını açar; (sayfa, item_list yanıtı) döner. Girişe yönlenirse TikTokAuthError."""
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    got: dict = {}

    def on_response(r):
        if SEL["item_list_api"] in r.url and "items" not in got:
            try:
                got["items"] = r.json()
            except Exception:  # noqa: BLE001
                pass

    page.on("response", on_response)
    page.goto(SEL["content_url"], wait_until="domcontentloaded")
    for _ in range(40):  # en çok ~20 sn
        if "items" in got or SEL["login_redirect"] in page.url:
            break
        page.wait_for_timeout(500)
    if SEL["login_redirect"] in page.url:
        _mark_connected(slug, False)
        _shot(page, slug, "giris-yok")
        raise TikTokAuthError(f"{slug}: TikTok girişi yok ya da düşmüş (giris komutunu çalıştır).")
    if "items" not in got:
        _shot(page, slug, "liste-yok")
        raise TikTokError(f"{slug}: Studio video listesi gelmedi (arayüz değişmiş olabilir).")
    return page, got["items"]


def _user(page) -> dict:
    return parse_user(page.evaluate("async p => (await fetch(p, {credentials: 'include'})).json()", SEL["user_api"]))


def verify(slug: str) -> dict:
    """Profilde oturum var mı? Studio açılır; girişe yönlenirse TikTokAuthError. Döner: hesap bilgisi."""
    with _browser(slug) as ctx:
        page, _ = _open_studio(ctx, slug)
        info = _user(page)
    _mark_connected(slug, True)
    return info


def check_account(slug: str, with_comments: bool | None = None) -> dict:
    """Son herkese açık video + (hikâye hesabıysa ya da istenirse) yorumları."""
    acc = accounts()[slug]
    with_comments = acc.get("votes") if with_comments is None else with_comments
    with _browser(slug) as ctx:
        page, items = _open_studio(ctx, slug)
        _pause()
        try:
            user = _user(page)
        except Exception as e:  # noqa: BLE001
            _shot(page, slug, "kullanici")
            raise TikTokError(f"{slug}: hesap bilgisi okunamadı: {e}") from e
        video = parse_latest(items, user["unique_id"])
        cl: list[dict] = []
        if video and with_comments and video.get("comments"):
            _pause()
            pub = datetime.fromisoformat(video["published"].replace("Z", "+00:00"))
            start = int(pub.timestamp()) - 86400
            end = int(time.time()) + 86400
            try:
                raw = page.evaluate(_COMMENTS_JS, [SEL["comments_api"], video["id"], start, end,
                                                   load_config().tiktok.max_comments])
            except Exception as e:  # noqa: BLE001
                _shot(page, slug, "yorumlar")
                raise TikTokError(f"{slug}: yorumlar okunamadı: {str(e)[:200]}") from e
            cl = parse_comments(raw, user["uid"])
    _mark_connected(slug, True)
    entry = {"name": acc.get("name", slug), "user": user["unique_id"], "nickname": user["nickname"],
             "video": video, "comment_list": cl, "checked": datetime.now().isoformat(timespec="seconds")}
    if cl:
        from jarvis.modules import social

        entry["votes"] = social.vote_dict(cl, ["tiktok"])
    return entry


# ── Anlık görüntü ───────────────────────────────────────────────────────────

def snapshot() -> dict:
    raw = kv_get(SNAPSHOT_KEY)
    return json.loads(raw) if raw else {}


def refresh() -> dict:
    """Bağlı hesapları sırayla okur (aralarında bekleyerek), KV'ye yazar. Hata olursa eski veri kalır ve
    hata yükseltilir (zamanlayıcıda `school.checked("tiktok")` üst üste hatada tek bildirim atar)."""
    snap = snapshot()
    errors = []
    for i, slug in enumerate(connected()):
        if i:
            _pause(5, 12)
        try:
            snap[slug] = check_account(slug)
        except TikTokError as e:
            errors.append(str(e))
            log.warning("TikTok %s okunamadı: %s", slug, e)
    for slug in list(snap):
        if slug not in accounts():
            snap.pop(slug)
    kv_set(SNAPSHOT_KEY, json.dumps(snap, ensure_ascii=False))
    if errors:
        raise TikTokError("; ".join(errors))
    return snap


def stats(max_age_min: int = 180) -> dict:
    """Kayıtlı görüntü; eskiyse tazeler. Tarayıcı açmak pahalı/riskli: varsayılan 3 saat."""
    snap = snapshot()
    now = datetime.now()
    stale = [s for s in connected() if s not in snap or
             (now - datetime.fromisoformat(snap[s]["checked"])).total_seconds() > max_age_min * 60]
    if stale:
        try:
            snap = refresh()
        except TikTokError as e:
            log.warning("TikTok tazelenemedi: %s", e)
            snap = snapshot()
    return snap


def logout(slug: str) -> None:
    import shutil

    shutil.rmtree(profile_dir(slug), ignore_errors=True)
    _mark_connected(slug, False)


def probe(slug: str, headless: bool = False, urls: list[str] | None = None, seconds: float = 12) -> Path:
    """Keşif: Studio sayfalarını açar, JSON yanıtlarını (adres + ilk 3000 karakter) bir dosyaya yazar."""
    DEBUG_DIR.mkdir(parents=True, exist_ok=True)
    out = DEBUG_DIR / f"probe-{slug}-{datetime.now():%Y%m%d-%H%M%S}.jsonl"
    rows = []

    def on_response(r):
        try:
            if "json" in (r.headers.get("content-type") or ""):
                rows.append({"url": r.url, "status": r.status, "body": r.text()[:3000]})
        except Exception:  # noqa: BLE001
            pass

    with _browser(slug, headless=headless) as ctx:
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.on("response", on_response)
        for u in urls or [SEL["content_url"], SEL["comments_url"]]:
            page.goto(u, wait_until="domcontentloaded")
            page.wait_for_timeout(seconds * 1000)
            _shot(page, slug, "probe")
            rows.append({"url": "PAGE " + page.url, "status": 0, "body": page.inner_text("body")[:3000]})
    out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    return out
