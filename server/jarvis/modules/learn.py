"""IEULearn istemcisi (brief §5.2).

IEULearn Moodle değil (kendi platformu); resmi API yok. Normal form girişiyle oturum açılır,
sayfa bölümleri `/student/.../overview-fragment` adreslerinden HTML parçası olarak gelir.
Tarayıcı otomasyonu gerekmez.

Çerezler (oturum + "beni hatırla") repo dışında saklanır; oturum düşerse keyring'deki
bilgilerle kendiliğinden yeniden giriş yapılır.
"""

from __future__ import annotations

import http.cookiejar
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

from bs4 import BeautifulSoup

from jarvis.config import LOCAL_DIR
from jarvis.secrets import get_secret

BASE = "https://learn.ieu.edu.tr"
COOKIE_FILE = LOCAL_DIR / "storage_state" / "learn_cookies.txt"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Jarvis/0.1 (kisisel asistan)"


class LearnError(RuntimeError):
    pass


class LearnClient:
    def __init__(self) -> None:
        COOKIE_FILE.parent.mkdir(parents=True, exist_ok=True)
        self.jar = http.cookiejar.MozillaCookieJar(str(COOKIE_FILE))
        if COOKIE_FILE.exists():
            try:
                self.jar.load(ignore_discard=True, ignore_expires=False)
            except (http.cookiejar.LoadError, OSError):
                pass
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.opener.addheaders = [("User-Agent", USER_AGENT), ("Accept-Language", "tr,en;q=0.8")]
        self._lock = threading.Lock()

    # ── düşük seviye ───────────────────────────────────────────────────────
    def _open(self, path: str, data: bytes | None = None, headers: dict | None = None):
        req = urllib.request.Request(BASE + path, data=data, headers=headers or {})
        try:
            resp = self.opener.open(req, timeout=30)
            return resp.status, resp.geturl(), resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, BASE + path, e.read().decode("utf-8", "replace")
        except urllib.error.URLError as e:
            raise LearnError(f"IEULearn'e ulaşılamadı: {e.reason}") from e

    def _save(self) -> None:
        self.jar.save(ignore_discard=True, ignore_expires=False)

    @staticmethod
    def _is_login_page(url: str, body: str) -> bool:
        return url.rstrip("/").endswith("/login") or 'id="loginForm"' in body

    # ── giriş ──────────────────────────────────────────────────────────────
    def login(self) -> None:
        email, password = get_secret("learn_email"), get_secret("learn_password")
        if not email or not password:
            raise LearnError("IEULearn bilgileri keyring'de yok (setup_credentials learn_email learn_password).")
        _, _, html = self._open("/login")
        m = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html) or \
            re.search(r'value="([^"]+)"[^>]*name="csrf_token"', html)
        if not m:
            raise LearnError("IEULearn giriş sayfası değişmiş: csrf_token bulunamadı.")
        data = urllib.parse.urlencode({"csrf_token": m.group(1), "email": email,
                                       "password": password, "remember": "1"}).encode()
        _, url, body = self._open("/login", data, {"Content-Type": "application/x-www-form-urlencoded",
                                                   "Referer": BASE + "/login"})
        if self._is_login_page(url, body):
            raise LearnError("IEULearn girişi başarısız (EkoID veya şifre yanlış olabilir).")
        self._save()

    def get(self, path: str) -> str:
        """Oturum gerektiren sayfayı getirir; oturum düşmüşse bir kez yeniden giriş yapar."""
        with self._lock:
            status, url, body = self._open(path)
            if self._is_login_page(url, body) or status in (401, 419):
                self.login()
                status, url, body = self._open(path)
                if self._is_login_page(url, body):
                    raise LearnError("IEULearn oturumu açılamadı.")
            if status >= 400:
                raise LearnError(f"IEULearn {path}: HTTP {status}")
            self._save()
            return body


# ── Ayrıştırma ───────────────────────────────────────────────────────────────
AY = {"oca": 1, "şub": 2, "mar": 3, "nis": 4, "may": 5, "haz": 6, "tem": 7, "ağu": 8,
      "eyl": 9, "eki": 10, "kas": 11, "ara": 12}


def course_name(raw: str) -> str:
    """'2026-1 MBP 207 Görsel Programlama II 2' → 'MBP 207 Görsel Programlama II'."""
    s = re.sub(r"\s+", " ", raw).strip()
    s = re.sub(r"^\d{4}-\d+\s+", "", s)
    return re.sub(r"\s+\d+$", "", s)


def _tr_date(text: str) -> str | None:
    """'08 Kas 2026, 14:09' → ISO; '15.11.2026 23:59' → ISO."""
    m = re.search(r"(\d{1,2})\s+([A-Za-zÇĞİÖŞÜçğıöşü]{3})\w*\s+(\d{4}),?\s+(\d{1,2}):(\d{2})", text)
    if m:
        mon = AY.get(m.group(2).lower().replace("i̇", "i")[:3])
        if mon:
            return datetime(int(m.group(3)), mon, int(m.group(1)), int(m.group(4)), int(m.group(5))).isoformat()
    m = re.search(r"(\d{2})\.(\d{2})\.(\d{4})\s+(\d{2}):(\d{2})", text)
    if m:
        d, mo, y, h, mi = map(int, m.groups())
        return datetime(y, mo, d, h, mi).isoformat()
    return None


def _txt(el) -> str:
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip() if el else ""


def parse_assignments(html: str) -> list[dict]:
    """group: pending (teslim bekliyor) | submitted | expired (gecikti) | graded."""
    out = []
    for art in BeautifulSoup(html, "html.parser").select("article.st-assign[data-sa-id]"):
        meta = _txt(art.select_one(".st-assign-meta"))
        course = meta.split("·")[0] if "·" in meta else meta
        link = art.select_one("a[href]")
        out.append({
            "id": art["data-sa-id"],
            "url": urllib.parse.urljoin(BASE + "/", link["href"]) if link else None,
            "title": _txt(art.select_one(".st-assign-title")),
            "course": course_name(course),
            "due": _tr_date(meta),
            "group": art.get("data-sa-group", ""),
            "status": _txt(art.select_one(".st-assign-chip")),
        })
    return out


def parse_tests(html: str) -> list[dict]:
    """status: open | scheduled | closed. Aynı test birden çok tabloda görünebilir: id ile tekilleştirilir."""
    seen: dict[str, dict] = {}
    for tr in BeautifulSoup(html, "html.parser").select("tr[data-qz-row]"):
        a = tr.select_one(".exam-qz-name a")
        m = re.search(r"[?&]id=(\d+)", a["href"]) if a else None
        if not m:
            continue
        when = [_txt(s) for s in tr.select(".exam-qz-when .nowrap")]
        status = tr.get("data-qz-status", "")
        rank = {"open": 2, "scheduled": 1}
        if m.group(1) in seen and rank.get(seen[m.group(1)]["status"], 0) >= rank.get(status, 0):
            continue
        seen[m.group(1)] = {
            "id": m.group(1),
            "url": urllib.parse.urljoin(BASE + "/", a["href"]),
            "title": _txt(a),
            "course": course_name(_txt(tr.select_one(".exam-qz-coursename"))),
            "status": status,
            "opens": _tr_date(when[0]) if when else None,
            "closes": _tr_date(when[1]) if len(when) > 1 else None,
        }
    return list(seen.values())


def parse_grades(html: str) -> list[dict]:
    """IEULearn not defteri. key: 'exam:<id>' / 'assignment:<id>' (testlerle eşleştirmek için)."""
    out = []
    for tr in BeautifulSoup(html, "html.parser").select("tr.mg-tr"):
        a = tr.select_one(".mg-item-link")
        href = a["href"] if a else ""
        m = re.search(r"exam-view\?id=(\d+)", href) or re.search(r"/assignment/(\d+)", href)
        kind = tr.get("data-mg-type", "")
        title = _txt(a) or _txt(tr.select_one(".mg-col-item"))
        course = course_name(_txt(tr.select_one(".mg-col-course")))
        t = tr.select_one(".mg-col-date time")
        score, mx = _txt(tr.select_one(".mg-score")), _txt(tr.select_one(".mg-max")).lstrip("/ ").strip()
        out.append({
            "key": f"{kind}:{m.group(1)}" if m else f"{kind}:{course}:{title}",
            "title": title,
            "course": course,
            "kind": kind,
            "status": tr.get("data-mg-status", ""),
            "score": score if re.match(r"^[\d.,]+$", score) else None,
            "max": mx or None,
            "date": t["datetime"].replace(" ", "T") if t and t.has_attr("datetime") else None,
        })
    # Aynı satır "Tümü" ve tür sekmelerinde tekrar edebilir
    return list({g["key"]: g for g in out}.values())


def fetch_snapshot(client: LearnClient | None = None) -> dict:
    c = client or LearnClient()
    return {
        "assignments": parse_assignments(c.get("/student/assignments/overview-fragment")),
        "tests": parse_tests(c.get("/student/exam-list?embed=1")),
        "grades": parse_grades(c.get("/student/mygrades/overview-fragment")),
        "fetched_at": datetime.now().isoformat(timespec="seconds"),
    }
