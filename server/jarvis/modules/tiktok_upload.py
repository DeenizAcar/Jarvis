"""TikTok Studio'ya video yükleme + ilk yorum (video hattı V5). Okuma tarafı `tiktok.py`'de.

TikTok'un yükleme API'si (Content Posting) uygulama onayı ister → Studio'nun yükleme sayfası, hesabın KALICI profiliyle
(Deniz bir kez giriş yaptı), sistem Chrome'u, varsayılan olarak GÖRÜNÜR pencere (`[publish] tiktok_headless`).
İnsan hızında: adımlar arası 1,5–4 sn, açıklama tuş tuş yazılır.

Kurallar (CLAUDE.md): şifre/CAPTCHA/şart kabulü Jarvis YAPMAZ. Girişe yönlenirse, doğrulama/CAPTCHA penceresi ya da
bilinmeyen bir onay penceresi çıkarsa DURUR, ekran görüntüsü alır, hata verir (paylaşım yapılmaz).

Arayüz metinleri/seçiciler tek yerde: `UP` (TR + EN). Prova (`rehearse=True`): her şeyi doldurur, Paylaş'a BASMAZ.
Ekran görüntüleri: `%LOCALAPPDATA%\\Jarvis\\debug\\tiktok\\*-upload-*.png`.
"""

from __future__ import annotations

import logging
import random
import re
import time
from pathlib import Path

from jarvis.modules import tiktok
from jarvis.modules.tiktok import SEL, TikTokAuthError, TikTokError, _pause, _shot

log = logging.getLogger("jarvis.tiktok.upload")

UP = {
    "upload_url": "https://www.tiktok.com/tiktokstudio/upload?from=webapp",
    "file_input": 'input[type="file"]',
    # Açıklama düzenleyicisi (DraftJS)
    "caption": ['[data-e2e="caption_container"] [contenteditable="true"]', '.public-DraftEditor-content',
                'div[contenteditable="true"]'],
    # Yükleme bitti göstergesi (biri yeter)
    "uploaded_text": ["Yüklendi", "Uploaded"],
    "post_button": ['button[data-e2e="post_video_button"]'],
    "post_text": ["Paylaş", "Gönder", "Post"],
    # Paylaştıktan sonra çıkabilen "yine de paylaş" penceresi (içerik kontrolü sürerken)
    "post_now_text": ["Şimdi paylaş", "Post now"],
    "more_options_text": ["Daha fazla seçenek", "Show more", "More options", "Daha fazla göster"],
    "ai_label_text": ["AI ile oluşturulmuş içerik", "Yapay zekâ ile oluşturulan içerik", "Yapay zeka ile oluşturulan içerik",
                      "AI-generated content"],
    # AI anahtarını açınca çıkan bilgi penceresinin onay düğmesi (bir beyan, şart kabulü değil)
    "ai_confirm_text": ["Aç", "Turn on"],
    "cover_edit_text": ["Kapağı düzenle", "Edit cover", "Kapak seç", "Select cover"],
    # 14 Kas: kapak penceresinin altında "Kapak yükleyin" düğmesi (sekme değil; dosya seçiciyi açar)
    "cover_upload_tab_text": ["Kapak yükleyin", "Upload cover", "Görsel yükle", "Upload image"],
    "cover_confirm_text": ["Onayla", "Confirm", "Kaydet", "Save"],
    "done_url": "/tiktokstudio/content",
    "done_text": ["Videon yüklendi", "Your video has been uploaded", "Gönderiler", "Posts"],
    # Video sayfasında yorum
    "comment_input": ['[data-e2e="comment-input"] [contenteditable="true"]', 'div[data-e2e="comment-input"]',
                      '[contenteditable="true"][role="textbox"]'],
    "comments_tab_text": ["Yorumlar", "Comments"],
    "comment_post": ['[data-e2e="comment-post"]'],
    "comment_post_text": ["Gönder", "Paylaş", "Post"],
    "comment_more": ['[data-e2e="comment-more-icon"]', '[aria-label*="Daha fazla"]', '[aria-label*="More"]'],
    "pin_text": ["Sabitle", "Pin"],
}


def _human_delay() -> int:
    return random.randint(35, 110)


def _first_visible(page, selectors: list[str], timeout: float = 0):
    """İlk görünür eleman (ya da None). timeout sn kadar bekler."""
    deadline = time.time() + timeout
    while True:
        for sel in selectors:
            loc = page.locator(sel)
            try:
                n = loc.count()
            except Exception:  # noqa: BLE001
                n = 0
            for i in range(min(n, 5)):
                el = loc.nth(i)
                try:
                    if el.is_visible():
                        return el
                except Exception:  # noqa: BLE001
                    pass
        if time.time() >= deadline:
            return None
        time.sleep(0.5)


def _by_text(page, texts: list[str], role: str | None = None, timeout: float = 0):
    sels = []
    for t in texts:
        if role:
            sels.append(f'{role}:has-text("{t}")')
        sels.append(f'text="{t}"')
    return _first_visible(page, sels, timeout)


def _visible_text(page) -> str:
    try:
        return page.inner_text("body")[:20000]
    except Exception:  # noqa: BLE001
        return ""


def _check_stop(page, slug: str, where: str) -> None:
    """Giriş/doğrulama/CAPTCHA görünürse dur (Jarvis bunları çözmez)."""
    if SEL["login_redirect"] in page.url:
        tiktok._mark_connected(slug, False)
        _shot(page, slug, f"upload-{where}-giris")
        raise TikTokAuthError(f"{slug}: TikTok girişi düşmüş (giris komutunu çalıştır). Paylaşım yapılmadı.")
    if _first_visible(page, ['iframe[src*="captcha"]', '#captcha-verify-image', '[class*="captcha_verify"]',
                             '[id*="captcha"][role="dialog"]']) is not None:
        _shot(page, slug, f"upload-{where}-captcha")
        raise TikTokError(f"{slug}: TikTok doğrulama (CAPTCHA) istedi; Jarvis çözmez. Paylaşım yapılmadı.")


_TOUR = "#react-joyride-portal"
# react-joyride'ın kendi düğmeleri (data-test-id sabit): atla/kapat önce, yoksa "ileri"yi tur bitene kadar
_TOUR_BUTTONS = [f'{_TOUR} [data-test-id="button-skip"]', f'{_TOUR} [data-test-id="button-close"]',
                 f'{_TOUR} [data-test-id="button-primary"]', '.react-joyride__tooltip button']


def _dismiss_tour(page, slug: str) -> bool:
    """TikTok Studio'nun ilk kullanım tanıtım turu (react-joyride) tıklamaları engelliyor (14 Kas, Mutfak 4 provası).
    Turun düğmeleriyle kapatır; olmazsa Esc; o da olmazsa yalnızca turun katmanını sayfadan kaldırır."""
    def present() -> bool:
        return _first_visible(page, [f"{_TOUR} .react-joyride__overlay", ".react-joyride__tooltip"]) is not None

    if not present():
        return False
    for _ in range(10):
        btn = _first_visible(page, _TOUR_BUTTONS)
        if btn is None:
            break
        try:
            btn.click(timeout=3000)
        except Exception:  # noqa: BLE001
            break
        _pause(0.6, 1.2)
        if not present():
            log.info("TikTok %s: tanıtım turu kapatıldı", slug)
            return True
    page.keyboard.press("Escape")
    _pause(0.5, 1)
    if present():
        page.evaluate(f"document.querySelector('{_TOUR}')?.remove()")
        log.info("TikTok %s: tanıtım turu katmanı kaldırıldı", slug)
    return True


def _type_caption(page, editor, text: str) -> None:
    editor.click()
    page.keyboard.press("Control+A")
    page.keyboard.press("Backspace")
    _pause(0.5, 1.2)
    lines = text.strip().splitlines()
    for i, line in enumerate(lines):
        # Etiket önerisi penceresi Enter'ı yutmasın: her #etiketten sonra boşluk, satır sonunda kısa bekleme
        for part in re.split(r"(\s+)", line):
            if part:
                page.keyboard.type(part, delay=_human_delay())
        if "#" in line:
            page.keyboard.type(" ", delay=_human_delay())
            page.wait_for_timeout(900)
            page.keyboard.press("Escape")
        if i < len(lines) - 1:
            page.keyboard.press("Enter")
        page.wait_for_timeout(random.randint(200, 600))


def _norm(t: str) -> str:
    return re.sub(r"\s+", " ", t or "").strip()


def _set_ai_label(page, slug: str) -> bool:
    """"AI-generated content" anahtarını açar. Döner: açık mı."""
    label = _by_text(page, UP["ai_label_text"])
    if label is None:
        more = _by_text(page, UP["more_options_text"], timeout=3)
        if more is not None:
            more.click()
            _pause(1, 2)
        label = _by_text(page, UP["ai_label_text"], timeout=5)
    if label is None:
        _shot(page, slug, "upload-ai-yok")
        return False
    label.scroll_into_view_if_needed()
    # Anahtar, metnin bulunduğu satırdaki switch/checkbox
    row = label.locator("xpath=ancestor::*[.//*[@role='switch'] or .//input[@type='checkbox']][1]")
    switch = row.locator("[role='switch'], input[type='checkbox']").first
    if not switch.count():
        _shot(page, slug, "upload-ai-anahtar-yok")
        return False

    def is_on() -> bool:
        try:
            v = switch.get_attribute("aria-checked")
            if v is not None:
                return v == "true"
            return switch.is_checked()
        except Exception:  # noqa: BLE001
            return False

    if not is_on():
        switch.click(force=True)
        _pause(1, 2)
        ok = _by_text(page, UP["ai_confirm_text"], role="button", timeout=3)
        if ok is not None:
            ok.click()
            _pause(1, 2)
    return is_on()


_DIALOG = '[role="dialog"][data-open="true"]'
_DIALOG_CLOSE = [f'{_DIALOG} [aria-label="Kapat"]', f'{_DIALOG} [aria-label="Close"]',
                 f'{_DIALOG} button:has-text("İptal")', f'{_DIALOG} button:has-text("Cancel")']


def _dialog_open(page) -> bool:
    return _first_visible(page, [_DIALOG]) is not None


def _dialog_buttons(page) -> list[str]:
    try:
        return [t.strip() for t in page.locator(f"{_DIALOG} button").all_inner_texts() if t.strip()][:15]
    except Exception:  # noqa: BLE001
        return []


def _close_dialog(page, slug: str, why: str) -> None:
    """Açık kalan pencereyi (kapak düzenleyici vb.) kapatır: Esc, sonra kendi Kapat/İptal düğmesi. Paylaş'a dokunmaz."""
    if not _dialog_open(page):
        return
    log.warning("TikTok %s: %s; açık pencere kapatılıyor (düğmeler: %s)", slug, why, _dialog_buttons(page))
    _shot(page, slug, f"upload-pencere-{why}")
    page.keyboard.press("Escape")
    _pause(0.8, 1.5)
    for _ in range(2):
        if not _dialog_open(page):
            return
        btn = _first_visible(page, _DIALOG_CLOSE)
        if btn is None:
            break
        btn.click(timeout=5000)
        _pause(0.8, 1.5)
    if _dialog_open(page):
        raise TikTokError(f"{slug}: açık pencere kapatılamadı ({why}); paylaşmadım.")


def _set_cover(page, slug: str, cover: Path) -> bool:
    """Kapak görselini yükler (en iyi çaba; olmazsa TikTok'un seçtiği kare kalır). Pencere açık kalmaz."""
    step = "kapak-dugmesi"
    try:
        edit = _by_text(page, UP["cover_edit_text"], timeout=3)
        if edit is None:
            log.info("TikTok %s: kapak düğmesi yok, TikTok'un karesi kalıyor", slug)
            return False
        edit.click()
        _pause(1.5, 3)
        step = "gorsel-sekmesi"
        tab = _by_text(page, UP["cover_upload_tab_text"], timeout=5)
        if tab is None:
            _close_dialog(page, slug, "kapak-sekme-yok")
            return False
        step = "dosya"
        inputs = page.locator(f'{_DIALOG} input[type="file"]')
        if inputs.count():
            inputs.last.set_input_files(str(cover))
        else:  # düğme işletim sisteminin dosya penceresini açıyor: Playwright onu yakalayıp dosyayı verir
            try:
                with page.expect_file_chooser(timeout=8000) as fc:
                    tab.click()
                fc.value.set_files(str(cover))
            except Exception:  # noqa: BLE001
                _close_dialog(page, slug, "kapak-dosya-secici-yok")
                return False
        _pause(3, 5)
        step = "onay"
        ok = _first_visible(page, [f'{_DIALOG} button:has-text("{t}")' for t in UP["cover_confirm_text"]], timeout=10)
        if ok is None:
            _close_dialog(page, slug, "kapak-onay-yok")
            return False
        ok.click()
        _pause(2, 3)
        if _dialog_open(page):
            _close_dialog(page, slug, "kapak-onay-sonrasi-acik")
            return False
        log.info("TikTok %s: kapak yüklendi", slug)
        return True
    except TikTokError:
        raise
    except Exception as e:  # noqa: BLE001
        log.warning("TikTok kapak yüklenemedi (%s): %s", step, e)
        _close_dialog(page, slug, f"kapak-hata-{step}")
        return False


def _find_posted(page, caption_first: str, since: float) -> dict | None:
    """İçerik sayfasının item_list yanıtından az önce paylaşılan video (açıklamanın ilk satırıyla)."""
    got: dict = {}

    def on_response(r):
        if SEL["item_list_api"] in r.url:
            try:
                got["items"] = r.json()
            except Exception:  # noqa: BLE001
                pass

    page.on("response", on_response)
    for _ in range(3):
        got.clear()
        page.goto(SEL["content_url"], wait_until="domcontentloaded")
        for _ in range(40):
            if "items" in got:
                break
            page.wait_for_timeout(500)
        items = (got.get("items") or {}).get("item_list") or []
        want = _norm(caption_first)[:40]
        for it in sorted(items, key=lambda i: -int(i.get("create_time") or 0)):
            if int(it.get("create_time") or 0) >= since - 300 and _norm(it.get("desc", "")).startswith(want):
                return it
        page.wait_for_timeout(15000)
    return None


def post_video(slug: str, video: Path, caption: str, cover: Path | None = None, rehearse: bool = False,
               headless: bool | None = None) -> dict:
    """Videoyu Studio'dan paylaşır. Döner: {item_id, url, ai_label, cover, rehearsal}. Hata → TikTokError
    (paylaşılmadı) ya da, Paylaş'a basıldıktan sonraki hatalarda, sonuçta `posted_unconfirmed=True`."""
    from jarvis.config import load_config

    pc = load_config().publish
    headless = pc.tiktok_headless if headless is None else headless
    if not video.is_file():
        raise TikTokError(f"Video yok: {video}")
    result: dict = {"rehearsal": rehearse}
    with tiktok._browser(slug, headless=headless) as ctx:
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(UP["upload_url"], wait_until="domcontentloaded")
        _pause(2.5, 4.5)
        _check_stop(page, slug, "acilis")
        inp = page.locator(UP["file_input"]).first
        try:
            inp.wait_for(state="attached", timeout=20000)
        except Exception as e:  # noqa: BLE001
            _shot(page, slug, "upload-dosya-girisi-yok")
            raise TikTokError(f"{slug}: yükleme sayfasında dosya seçici yok (arayüz değişmiş olabilir).") from e
        inp.set_input_files(str(video))
        log.info("TikTok %s: dosya seçildi, yükleniyor", slug)
        editor = _first_visible(page, UP["caption"], timeout=60)
        if editor is None:
            _check_stop(page, slug, "duzenleyici")
            _shot(page, slug, "upload-aciklama-yok")
            raise TikTokError(f"{slug}: açıklama kutusu çıkmadı.")
        # Yükleme bitene kadar bekle (en çok 5 dk)
        deadline = time.time() + 300
        while time.time() < deadline:
            body = _visible_text(page)
            if any(t in body for t in UP["uploaded_text"]):
                break
            page.wait_for_timeout(2000)
        else:
            _shot(page, slug, "upload-bitmedi")
            raise TikTokError(f"{slug}: video 5 dakikada yüklenemedi.")
        _pause(2, 4)
        _dismiss_tour(page, slug)
        _type_caption(page, editor, caption)
        _pause(1.5, 3)
        typed = _norm(editor.inner_text())
        first = _norm(caption.strip().splitlines()[0])
        if first[:30] not in typed:
            _shot(page, slug, "upload-aciklama-tutmadi")
            raise TikTokError(f"{slug}: açıklama yazılamadı (kutuda: {typed[:80]!r}).")
        if cover is not None and pc.tiktok_cover:
            _dismiss_tour(page, slug)
            result["cover"] = _set_cover(page, slug, cover)
            _pause(1.5, 3)
        _dismiss_tour(page, slug)
        result["ai_label"] = _set_ai_label(page, slug)
        _dismiss_tour(page, slug)
        if not result["ai_label"]:
            raise TikTokError(f"{slug}: \"AI-generated content\" anahtarı bulunamadı/açılamadı; paylaşmadım.")
        _check_stop(page, slug, "paylas-oncesi")
        _shot(page, slug, "upload-hazir" + ("-prova" if rehearse else ""))
        post = _first_visible(page, UP["post_button"], timeout=5) or _by_text(page, UP["post_text"], role="button")
        if post is None:
            raise TikTokError(f"{slug}: Paylaş düğmesi bulunamadı.")
        if rehearse:
            log.info("TikTok %s: PROVA, Paylaş'a basılmadı", slug)
            result["post_button"] = (post.inner_text() or "").strip()
            _pause(4, 6)
            return result
        started = time.time()
        post.click()
        try:
            result["posted_unconfirmed"] = True  # bundan sonra hata = "paylaşılmış olabilir"
            _pause(2, 4)
            now_btn = _by_text(page, UP["post_now_text"], role="button", timeout=6)
            if now_btn is not None:
                now_btn.click()
                _pause(2, 4)
            for _ in range(60):  # en çok ~2 dk
                if UP["done_url"] in page.url or any(t in _visible_text(page) for t in UP["done_text"][:2]):
                    break
                page.wait_for_timeout(2000)
            _shot(page, slug, "upload-sonrasi")
            _pause(3, 6)
            item = _find_posted(page, caption.strip().splitlines()[0], started)
            if item:
                user = tiktok._user(page)
                result.update(item_id=str(item["item_id"]), posted_unconfirmed=False,
                              url=SEL["video_url"].format(user=user["unique_id"], id=item["item_id"]),
                              status=item.get("status"), visibility=item.get("visibility"))
        except Exception as e:  # noqa: BLE001  Paylaş'a basıldı: "paylaşılmış olabilir"
            e.posted = True
            raise
    return result


def comment_and_pin(slug: str, video_url: str, text: str, headless: bool | None = None) -> dict:
    """Video sayfasında ilk yorumu yazar ve sabitlemeyi dener. Döner: {commented, pinned}."""
    from jarvis.config import load_config

    headless = load_config().publish.tiktok_headless if headless is None else headless
    out = {"commented": False, "pinned": False}
    with tiktok._browser(slug, headless=headless) as ctx:
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(video_url, wait_until="domcontentloaded")
        _pause(3, 5)
        _check_stop(page, slug, "yorum")
        # 14 Kas: sağ panel "Şunları beğenebilirsiniz" sekmesinde açılabiliyor → önce "Yorumlar" sekmesi
        tab = _by_text(page, UP["comments_tab_text"], timeout=8)
        if tab is not None:
            tab.click()
            _pause(1.5, 2.5)
        box = _first_visible(page, UP["comment_input"], timeout=20)
        if box is None:
            _shot(page, slug, "yorum-kutusu-yok")
            return out
        # "Yorum ekleyin..." yer tutucusu tıklamayı yakalıyor (14 Kas): yer tutucuya tıkla + düzenleyiciyi odakla
        ph = _first_visible(page, [".public-DraftEditorPlaceholder-inner"])
        (ph or box).click(force=True)
        box.focus()
        _pause(0.8, 1.5)
        page.keyboard.type(text, delay=_human_delay())
        _pause(1, 2)
        send = _first_visible(page, UP["comment_post"], timeout=3) or _by_text(page, UP["comment_post_text"])
        if send is None:
            page.keyboard.press("Enter")
        elif not send.is_enabled():
            _shot(page, slug, "yorum-yazilamadi")
            return out
        else:
            send.click()
        _pause(3, 5)
        mine = page.locator(f'text="{text}"')
        out["commented"] = mine.count() > 0
        if not out["commented"]:
            _shot(page, slug, "yorum-gorunmedi")
            return out
        try:
            item = mine.first.locator("xpath=ancestor::*[.//*[@data-e2e='comment-more-icon'] or "
                                      ".//*[contains(@aria-label,'More') or contains(@aria-label,'Daha fazla')]][1]")
            item.hover()
            _pause(0.8, 1.5)
            more = _first_visible(item, UP["comment_more"], timeout=3)
            if more is not None:
                more.click()
                _pause(0.8, 1.5)
                pin = _by_text(page, UP["pin_text"], timeout=3)
                if pin is not None:
                    pin.click()
                    _pause(2, 3)
                    out["pinned"] = True
        except Exception as e:  # noqa: BLE001
            log.warning("TikTok yorum sabitlenemedi: %s", e)
        if not out["pinned"]:
            _shot(page, slug, "yorum-sabitlenemedi")
    return out
