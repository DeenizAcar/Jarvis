"""OBS (OİBS, Proliz) istemcisi (brief §5.1).

Giriş sayfasında resimli güvenlik kodu (CAPTCHA) var. Jarvis kodu ÇÖZMEZ: resmi telefona
getirir, kodu Deniz yazar (Deniz'in kararı, 13 Kasım 2026). Oturum açıldıktan sonra gün içinde
hafif "canlı tut" istekleriyle korunur; düşerse Deniz'e bildirim gider.

Giriş formu normal bir ASP.NET WebForms postback'i: öğrenci no (txtParamT01), şifre
(txtParamT02, sayfa JS'i aynısını txtParamT1'e kopyalar), güvenlik kodu (txtSecCode).
"""

from __future__ import annotations

import html as htmllib
import http.cookiejar
import json
import re
import threading
import urllib.error
import urllib.parse
import urllib.request

from jarvis.config import LOCAL_DIR
from jarvis.secrets import get_secret

BASE = "https://obs.izmirekonomi.edu.tr/oibs/std/"
STATE_DIR = LOCAL_DIR / "storage_state"
COOKIE_FILE = STATE_DIR / "obs_cookies.txt"
PENDING_FILE = STATE_DIR / "obs_pending.json"  # giriş formunun gizli alanları (kod beklenirken)
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"


class ObsError(RuntimeError):
    pass


class ObsSessionExpired(ObsError):
    """Oturum yok/düştü: Deniz'in güvenlik kodunu girmesi gerekiyor."""


def _hidden_fields(page: str) -> dict[str, str]:
    fields = {}
    for tag in re.findall(r"<input[^>]*>", page):
        name = re.search(r'name="([^"]+)"', tag)
        typ = re.search(r'type="([^"]+)"', tag)
        if name and typ and typ.group(1).lower() == "hidden":
            val = re.search(r'value="([^"]*)"', tag)
            fields[name.group(1)] = htmllib.unescape(val.group(1)) if val else ""
    return fields


class ObsClient:
    def __init__(self) -> None:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        self.jar = http.cookiejar.MozillaCookieJar(str(COOKIE_FILE))
        if COOKIE_FILE.exists():
            try:
                self.jar.load(ignore_discard=True, ignore_expires=True)
            except (http.cookiejar.LoadError, OSError):
                pass
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.opener.addheaders = [("User-Agent", USER_AGENT), ("Accept-Language", "tr-TR,tr;q=0.9")]
        self.lock = threading.Lock()

    def _open(self, path: str, data: bytes | None = None, referer: str | None = None):
        url = path if path.startswith("http") else urllib.parse.urljoin(BASE, path)
        headers = {"Referer": referer} if referer else {}
        if data is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        try:
            r = self.opener.open(urllib.request.Request(url, data=data, headers=headers), timeout=30)
            return r.status, r.geturl(), r.read(), r.headers.get("Content-Type", "")
        except urllib.error.HTTPError as e:
            return e.code, url, e.read(), e.headers.get("Content-Type", "")
        except urllib.error.URLError as e:
            raise ObsError(f"OBS'ye ulaşılamadı: {e.reason}") from e

    def _save(self) -> None:
        self.jar.save(ignore_discard=True, ignore_expires=True)

    @staticmethod
    def _is_login(url: str, page: str) -> bool:
        # 14 Kas: oturum düşünce OBS artık login.aspx yerine "Yönlendirme Yapılıyor" (redirect.aspx) sayfası döndürüyor
        u = url.lower()
        return ("login.aspx" in u or "redirect.aspx" in u or 'id="txtSecCode"' in page
                or "<title>Yönlendirme Yapılıyor" in page)

    # ── giriş (iki adım) ───────────────────────────────────────────────────
    def start_login(self) -> tuple[bytes, str]:
        """Yeni giriş başlatır; güvenlik kodu resmini (bayt, içerik türü) döndürür."""
        with self.lock:
            self.jar.clear()
            _, url, body, _ = self._open("login.aspx")
            page = body.decode("utf-8", "replace")
            fields = _hidden_fields(page)
            if "__VIEWSTATE" not in fields:
                raise ObsError("OBS giriş sayfası beklenen biçimde değil.")
            img_src = re.search(r'id="imgCaptchaImg"[^>]*src="([^"]+)"|src="([^"]+)"[^>]*id="imgCaptchaImg"', page)
            src = htmllib.unescape(next(g for g in img_src.groups() if g)) if img_src else "../captcha/CaptchaImg.aspx"
            _, _, img, ctype = self._open(urllib.parse.urljoin(url, src), referer=url)
            PENDING_FILE.write_text(json.dumps({"fields": fields, "url": url}), encoding="utf-8")
            self._save()
            return img, ctype or "image/jpeg"

    def finish_login(self, code: str) -> None:
        """Deniz'in yazdığı güvenlik koduyla girişi tamamlar."""
        student_no, password = get_secret("obs_student_no"), get_secret("obs_password")
        if not student_no or not password:
            raise ObsError("OBS bilgileri keyring'de yok (setup_credentials obs_student_no obs_password).")
        if not PENDING_FILE.exists():
            raise ObsError("Önce güvenlik kodu istenmeli (giriş başlatılmadı).")
        with self.lock:
            pending = json.loads(PENDING_FILE.read_text(encoding="utf-8"))
            form = dict(pending["fields"])
            form.update({
                "__EVENTTARGET": "btnLogin", "__EVENTARGUMENT": "",
                "txtParamT01": student_no, "txtParamT02": password, "txtParamT1": password,
                "txtSecCode": code.strip(), "txt_scrWidth": "1920", "txt_scrHeight": "1080",
            })
            data = urllib.parse.urlencode(form).encode("utf-8")
            _, url, body, _ = self._open(pending["url"], data, referer=pending["url"])
            PENDING_FILE.unlink(missing_ok=True)
            page = body.decode("utf-8", "replace")
            if self._is_login(url, page):
                msg = re.search(r"swal\([^)]*?['\"]([^'\"]{5,160})['\"]", page) or \
                      re.search(r'id="lbl(?:Msg|Message|Hata|Error)[^"]*"[^>]*>([^<]{3,160})<', page)
                raise ObsError("OBS girişi başarısız" + (f": {msg.group(1)}" if msg else " (kod yanlış olabilir)."))
            self._save()
            self.last_page_url, self.last_page = url, page

    # ── oturumlu sayfalar ──────────────────────────────────────────────────
    def get(self, path: str) -> tuple[str, str]:
        """(son url, html). Oturum yoksa ObsSessionExpired fırlatır."""
        with self.lock:
            _, url, body, _ = self._open(path, referer=BASE + "index.aspx")
            page = body.decode("utf-8", "replace")
            if self._is_login(url, page):
                raise ObsSessionExpired("OBS oturumu kapalı.")
            self._save()
            return url, page


    # ── menü, sayfalar, canlı tut ──────────────────────────────────────────
    def _menu_url(self, text: str) -> str:
        """Menü linkleri oturuma özel (gkm=...): her seferinde ana sayfadan okunur."""
        _, page = self.get("index.aspx?curOp=0")
        m = re.search(r"menu_close\(this,'(/oibs/start\.aspx\?gkm=[^']+)'\)[^>]*>(?:\s*<[^>]+>)*\s*"
                      + re.escape(text), page)
        if not m:
            if "menu_close(" not in page:  # hiç menü yok: büyük ihtimalle oturum düşmüş, yeni bir ara sayfa
                raise ObsSessionExpired("OBS ana sayfasında menü yok (oturum kapalı olabilir).")
            raise ObsError(f"OBS menüsünde '{text}' bulunamadı (sayfa yapısı değişmiş olabilir).")
        return "https://obs.izmirekonomi.edu.tr" + htmllib.unescape(m.group(1))

    def keep_alive(self) -> None:
        """Oturum süresini uzatır (hafif bir ana sayfa isteği). Oturum yoksa ObsSessionExpired."""
        self.get("index.aspx?curOp=0")

    def fetch_grades(self) -> list[dict]:
        _, page = self.get(self._menu_url("Not Listesi"))
        return parse_grades(page)

    def fetch_attendance(self) -> list[dict]:
        _, page = self.get(self._menu_url("Devamsızlık Durumu"))
        return parse_attendance(page)


def _cells(tr) -> list:
    return tr.find_all("td", recursive=False)


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", htmllib.unescape(s).replace("\xa0", " ")).strip()


def parse_grades(page: str) -> list[dict]:
    """Not Listesi: her ders için bileşenler {'Ara Sınav': '--' | '75', ...}, ortalama, harf/durum."""
    from bs4 import BeautifulSoup

    out = []
    for tr in BeautifulSoup(page, "html.parser").select("tr"):
        code = tr.select_one("span[id*=lblDersKod]")
        tds = _cells(tr)
        if not code or len(tds) < 8:
            continue
        comps = {}
        for span in tds[4].find_all("span"):
            t = _clean(span.get_text())
            if ":" in t:
                k, v = t.split(":", 1)
                comps[k.strip().rstrip("_").strip()] = v.strip()
        out.append({
            "code": _clean(code.get_text()),
            "name": _clean(tds[2].get_text()),
            "result": _clean(tds[3].get_text()),
            "components": comps,
            "average": _clean(tds[5].get_text()) or None,
            "letter": _clean(tds[6].get_text()) or None,
            "status": _clean(tds[7].get_text()),
        })
    return out


def parse_attendance(page: str) -> list[dict]:
    """Devamsızlık: saatler ve OBS'nin kendi hesapladığı sınırlar (bilgi ikonunun title'ından)."""
    from bs4 import BeautifulSoup

    out = []
    for tr in BeautifulSoup(page, "html.parser").select("tr"):
        tds = _cells(tr)
        if len(tds) < 8 or not re.match(r"^[A-ZÇĞİÖŞÜ]{2,5}\s*\d{3}", _clean(tds[1].get_text())):
            continue
        absent = _clean(tds[7].get_text())
        th = re.search(r"Teorik:(\d+)", absent)
        pr = re.search(r"Uygulama:(\d+)", absent)
        info = tr.select_one("a[id*=imgInfo]")
        title = htmllib.unescape(info["title"]) if info and info.has_attr("title") else ""
        tl = re.search(r"Teorik Toplamı (\d+) Saat, Devamsızlık Oranı \(%(\d+)\)/(\d+) Saat", title)
        pl = re.search(r"Uygulama Toplamı (\d+) Saat, Devamsızlık Oranı \(%(\d+)\)/(\d+) Saat", title)
        out.append({
            "code": _clean(tds[1].get_text()),
            "name": _clean(tds[2].get_text()),
            "hours": _clean(tds[3].get_text()),
            "entered": bool(th or pr),  # "Yoklama Girişi Yapılmamış" ise False
            "theory_absent": int(th.group(1)) if th else 0,
            "practice_absent": int(pr.group(1)) if pr else 0,
            "theory_total": int(tl.group(1)) if tl else None,
            "theory_limit": int(tl.group(3)) if tl else None,
            "practice_total": int(pl.group(1)) if pl else None,
            "practice_limit": int(pl.group(3)) if pl else None,
        })
    return out


def _cli() -> int:
    """Geliştirme: `python -m jarvis.modules.obs captcha <dosya>` / `login <kod>`."""
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    c = ObsClient()
    if sys.argv[1] == "captcha":
        img, ctype = c.start_login()
        open(sys.argv[2], "wb").write(img)
        print(f"Güvenlik kodu resmi kaydedildi ({ctype}, {len(img)} bayt).")
    elif sys.argv[1] == "login":
        c.finish_login(sys.argv[2])
        print("Giriş başarılı:", c.last_page_url)
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
