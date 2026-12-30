"""FastAPI uygulaması.

Açık uç noktalar: / ve /health (bilgi sızdırmaz), /api/pair (tek kullanımlık kodla).
Diğer her şey 'Authorization: Bearer <token>' ister. Servis zaten sadece Tailscale
IP'sini dinler (brief §7-8).
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import logging
import socket
import re
import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from jarvis import __version__
from jarvis.auth import LOCAL_TOKEN, is_loopback, pair, require_device
from jarvis.brain.claude_bridge import BrainReply, ClaudeBridge, mod_istemi
from jarvis.config import SERVER_DIR, load_config
from jarvis.router.intents import route
from jarvis.storage.db import Device, Message, kv_get, kv_set, select, session

_timing = logging.getLogger("jarvis.timing")

@asynccontextmanager
async def lifespan(_app: FastAPI):
    scheduler = None
    if not os.environ.get("JARVIS_NO_SCHEDULER"):
        from jarvis.modules import commands
        from jarvis.scheduler.jobs import start_scheduler
        scheduler = start_scheduler()
        threading.Thread(target=commands.restore_timers, daemon=True, name="timers-restore").start()
        # Whisper modelini arka planda yükle: ilk sesli komut model yüklenmesini beklemesin.
        from jarvis.voice import stt
        threading.Thread(target=stt.warmup, daemon=True, name="whisper-warmup").start()
        threading.Thread(target=_brain_prewarm, daemon=True, name="claude-prewarm").start()
        from jarvis.agent import apps
        threading.Thread(target=apps.start_apps, daemon=True, name="apps-warmup").start()
        _wol()
        from jarvis.modules import kisayol, kure
        threading.Thread(target=kisayol.isit, daemon=True, name="uia-warmup").start()
        from jarvis.voice import kulak
        kulak.baslat(asyncio.get_running_loop())
        threading.Thread(target=kure.acilis, daemon=True, name="kure-acilis").start()
    yield
    if scheduler:
        from jarvis.modules import kure
        kure.kapat()
    if scheduler:
        scheduler.shutdown(wait=False)
    if _bridge is not None:
        for token in list(_bridge._live):
            _bridge._drop(token or None)


def _brain_prewarm() -> None:
    """Kalıcı Claude sürecini açılışta başlat (sürdürülecek oturumla): ilk soru da süreç başlatmayı beklemesin."""
    try:
        bridge().prewarm(_brain_session())
    except Exception as e:  # noqa: BLE001
        logging.getLogger("jarvis.chat").warning("Claude süreci önceden açılamadı: %s", e)


def brain_tazele() -> None:
    """Zamanlayıcı, dakikada bir: oturum bittiyse yenisini önceden aç."""
    if _bridge is not None and not _brain_lock.locked() and _brain_session() is None:
        try:
            _bridge.tazele()
        except Exception as e:  # noqa: BLE001
            logging.getLogger("jarvis.chat").warning("Claude süreci tazelenemedi: %s", e)


# Oturum sınırı (16 Ara test raporu, hata 21): --resume hep aynı oturumu sürdürünce geçmiş büyüyor, cevap
# yavaşlıyor ve kota daha çok gidiyordu. 30 dk sessizlikten ya da 20 turdan sonra yeni oturum.
BRAIN_IDLE_MIN = 30
BRAIN_MAX_TURNS = 20


def _brain_prompt_id() -> str:
    from jarvis.brain.claude_bridge import sistem

    return hashlib.sha1(sistem().encode()).hexdigest()[:10]


def _brain_session(now: float | None = None) -> str | None:
    """Sürdürülecek Claude oturumu: talimat değiştiyse, uzun süre konuşulmadıysa ya da çok uzadıysa yok."""
    if kv_get("brain_prompt_id") != _brain_prompt_id():
        return None
    try:
        meta = json.loads(kv_get("brain_session_meta") or "{}")
    except ValueError:
        meta = {}
    now = time.time() if now is None else now
    if now - meta.get("at", 0) > BRAIN_IDLE_MIN * 60 or meta.get("turns", 0) >= BRAIN_MAX_TURNS:
        return None
    return kv_get(BRAIN_SESSION_KEY)


def _brain_session_used(sid: str, prev: str | None) -> None:
    try:
        meta = json.loads(kv_get("brain_session_meta") or "{}")
    except ValueError:
        meta = {}
    turns = meta.get("turns", 0) + 1 if sid == prev else 1
    kv_set(BRAIN_SESSION_KEY, sid)
    kv_set("brain_prompt_id", _brain_prompt_id())
    kv_set("brain_session_meta", json.dumps({"at": time.time(), "turns": turns}))


app = FastAPI(title="Jarvis", version=__version__, docs_url=None, redoc_url=None, openapi_url=None,
              lifespan=lifespan)



class _BodyLimit:
    """Gövde sınırı, kimlik denetiminden ÖNCE: FastAPI gövdeyi token'a bakmadan belleğe alıyor; sınırsız bir istek
    belleği doldurabilirdi. Ses 10 MB, diğer her şey 2 MB (takvim senkronu ~300 KB)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD"):
            return await self.app(scope, receive, send)
        limit = (MAX_DERS_BYTES if scope["path"] == "/api/ders" else
                 MAX_AUDIO_BYTES if scope["path"].startswith(("/api/voice", "/api/stt")) else MAX_JSON_BYTES)
        declared = dict(scope["headers"]).get(b"content-length", b"0")
        if declared.isdigit() and int(declared) > limit:
            return await JSONResponse({"detail": "İstek çok büyük."}, 413)(scope, receive, send)
        seen = 0

        async def limited():
            nonlocal seen
            msg = await receive()
            seen += len(msg.get("body") or b"")
            if seen > limit:  # content-length yalan söylediyse ya da parça parça geliyorsa
                raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "İstek çok büyük.")
            return msg

        await self.app(scope, limited, send)


MAX_AUDIO_BYTES = 10 * 1024 * 1024  # ~10 dk AAC; bas-konuş için fazlasıyla yeter
MAX_JSON_BYTES = 2 * 1024 * 1024
MAX_DERS_BYTES = 150 * 1024 * 1024  # 4 saat ders, 48 kbps ≈ 85 MB; belleğe alınmaz, dosyaya akar
app.add_middleware(_BodyLimit)

_bridge: ClaudeBridge | None = None
_brain_lock = asyncio.Lock()  # aynı anda tek claude -p süreci
BRAIN_SESSION_KEY = "brain_session_id"


def bridge() -> ClaudeBridge:
    global _bridge
    if _bridge is None:
        from jarvis.brain.claude_bridge import kopru

        _bridge = kopru()
    return _bridge


# ── Modeller ─────────────────────────────────────────────────────────────────
class PairIn(BaseModel):
    code: str = Field(min_length=6, max_length=7)
    device_name: str = Field(default="telefon", max_length=60)


class PairOut(BaseModel):
    token: str


class ChatIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class ChatOut(BaseModel):
    id: int
    ok: bool
    speak: str
    display: str
    source: str  # "router" | "claude" | "error"
    intent: str | None = None
    error: str | None = None
    created_at: datetime
    heard: str | None = None  # sesli komutta Whisper'ın duyduğu metin
    phone_task: str | None = None  # telefonun kendisi yapacak (WhatsApp, Instagram…); APK 0.8.1+


class MessageOut(BaseModel):
    id: int
    role: str
    text: str
    source: str | None
    created_at: datetime


class FcmIn(BaseModel):
    fcm_token: str = Field(min_length=10, max_length=4096)


# ── Açık uç noktalar ────────────────────────────────────────────────────────
@app.get("/")
def hello() -> dict:
    return {
        "jarvis": "Merhaba Deniz, buradayım.",
        "status": "ok",
        "pc": socket.gethostname(),
        "server_time": datetime.now().astimezone().isoformat(timespec="seconds"),
        "version": __version__,
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/apk")
def apk() -> FileResponse:
    """Son derlenen uygulamayı telefona indirmek için (sadece Tailscale'den erişilir)."""
    from jarvis.modules.app_update import APK_PATH

    if not APK_PATH.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "APK henüz derlenmedi.")
    return FileResponse(APK_PATH, media_type="application/vnd.android.package-archive",
                        filename="jarvis.apk")


@app.get("/apk/latest")
def apk_latest() -> dict:
    """Uygulamanın kendi kendini güncellemesi için: son derlenen sürüm."""
    from jarvis.modules.app_update import latest

    info = latest()
    if not info:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "APK henüz derlenmedi.")
    return info


@app.post("/api/pair", response_model=PairOut)
def api_pair(body: PairIn) -> PairOut:
    token = pair(body.code.replace(" ", ""), body.device_name)
    if token is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                            "Kod yanlış veya süresi dolmuş. PC'de 'uv run jarvis-pair' ile yeni kod al.")
    return PairOut(token=token)


# ── Kimlik doğrulamalı uç noktalar ──────────────────────────────────────────
_wol_cache: dict = {"at": -1e9, "info": None, "busy": False}
WOL_TTL = 3600


def _wol() -> dict | None:
    """Ethernet MAC + yayın adresi (telefon saklar, PC uyurken sihirli paketi kendisi yollar).
    PowerShell'le okunuyor (yoğun PC'de 8-11 sn): istek bunu beklemez, arka planda tazelenir."""
    if time.monotonic() - _wol_cache["at"] > WOL_TTL and not _wol_cache["busy"]:
        _wol_cache["busy"] = True
        threading.Thread(target=_wol_refresh, daemon=True, name="wol-info").start()
    return _wol_cache["info"]


def _wol_refresh() -> None:
    from jarvis.modules import pc

    try:
        info = pc.wol_info()
        _wol_cache["info"] = info or _wol_cache["info"]
        # Bulunamadıysa (kablo takılı değil) 5 dakika sonra yeniden bak
        _wol_cache["at"] = time.monotonic() - (0 if info else WOL_TTL - 300)
    except Exception:  # noqa: BLE001
        logging.getLogger("jarvis").exception("WoL bilgisi okunamadı")
        _wol_cache["at"] = time.monotonic() - WOL_TTL + 300
    finally:
        _wol_cache["busy"] = False


_hud = {"kim": "", "on": False, "son": -1e9}


def _hud_sec(kim: str, on: bool) -> bool:
    """Birden çok HUD açıksa yalnız biri dinler (25 Ara: 7 pencere aynı cümleyi 7 kez Whisper'a yolladı). Görünen pencere öne geçer."""
    simdi = time.monotonic()
    if _hud["kim"] != kim and simdi - _hud["son"] < 9 and (_hud["on"] or not on):
        return False
    _hud.update(kim=kim, on=on, son=simdi)
    return True


@app.get("/api/mod")
def api_mod(dinle: int = 0, kim: str = "", on: int = 1, device: Device = Depends(require_device)) -> dict:
    """Ultron modu ve renkler: HUD birkaç saniyede bir bakar."""
    from jarvis.modules import ultron

    if dinle and device.id is None:  # HUD dinliyor: kulak aynı cümleyi ikinci kez işlemesin
        from jarvis.voice.kulak import kulak

        kulak.hud(dinle, kim[:40])
        _hud_sec(kim[:40], bool(on))
    return ultron.durum()


# ── HUD, kulağın ekranı (25 Ara): PC'de tek dinleme ve konuşma yolu `voice/kulak.py` ──
def _yalniz_pc(device: Device) -> None:
    if device.id is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Yalnız bu bilgisayarda.")


@app.get("/api/kulak")
def api_kulak(dinle: int = 0, kim: str = "", device: Device = Depends(require_device)) -> dict:
    """dinle=1: HUD açık, sürekli dinleme ayarı kapalı olsa da o açıkken kulak dinlesin."""
    from jarvis.modules import haber, kure, kurul
    from jarvis.voice import kulak, stt

    _yalniz_pc(device)
    kulak.kulak.istek(bool(dinle), kim[:40])
    if dinle:
        stt.hazirla()
    return {"haber": haber.sahne(), "kurul": kurul.kart(), "canli": kulak.kulak.saglikli(), "acik": kulak.acik(), **kure.anlik()}


@app.get("/api/haber/resim/{mid}")
def haber_resim(mid: int, device: Device = Depends(require_device)):
    from jarvis.modules import haber

    _yalniz_pc(device)
    if not (image := haber.kare(mid)):
        raise HTTPException(404)
    return Response(image, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@app.get("/api/haber/telefon/{mid}")
def haber_telefon(mid: int, device: Device = Depends(require_device)):
    from jarvis.modules import haber

    if device.id is None or not (data := haber.telefon(mid, device.id)):
        raise HTTPException(404)
    return JSONResponse(data, headers={"Cache-Control": "no-store"})


@app.post("/api/haber/{mid}/{action}")
def haber_islem(mid: int, action: str, device: Device = Depends(require_device)):
    from jarvis.modules import haber

    _yalniz_pc(device)
    if action not in ("next", "back", "auto"):
        info = haber.islem(action, mid)
        return dict(scene=haber.sahne(), voice=None, info=info)
    info, scene, changed = haber.ilerle(action, mid)
    voice = None
    if changed and scene:
        voice = _save(Message(role="jarvis", text=info, speak=info, source="router", intent="haber")).id
    return dict(scene=scene, voice=voice, info=info)


@app.post("/api/kulak/{is_}")
def api_kulak_is(is_: str, id: int = 0, device: Device = Depends(require_device)) -> dict:
    """bas/birak: bas-konuş (Tab gibi). vazgec, kes, ac, kapat. soyle: mesajı PC hoparlöründen oku."""
    from jarvis.voice import kulak

    _yalniz_pc(device)
    k = kulak.kulak
    if is_ == "bas":
        k.tab_bas()
    elif is_ in ("birak", "vazgec"):
        k.tab_birak(iptal=is_ == "vazgec")
    elif is_ == "kes":
        kulak.ses.kes()
    elif is_ in ("ac", "kapat"):
        kulak.acik(is_ == "ac")
    elif is_ == "soyle":
        with session() as s:
            m = s.get(Message, id)
        if m is None or m.role != "jarvis":
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Mesaj bulunamadı.")

        def oku() -> None:
            kulak.ses.soyle(m.speak or m.text)
            k.takip_son = time.monotonic() + kulak.TAKIP

        threading.Thread(target=oku, daemon=True, name="hud-soyle").start()
    else:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Böyle bir iş yok.")
    return {"ok": True}


@app.get("/api/status")
def api_status(device: Device = Depends(require_device)) -> dict:
    from jarvis.modules import ultron

    return {
        **ultron.durum(),
        "status": "ok",
        "pc": socket.gethostname(),
        "version": __version__,
        "device": device.name,
        "claude_session": kv_get(BRAIN_SESSION_KEY) is not None,
        "wol": _wol(),
        "watch": [],  # APK 0.5.5 ve öncesi: izlenecek kimse yok ("Güzin yazdı" uyarısı 23 Ara'da kaldırıldı)
        # False: PC'de bu telefonun bildirim kaydı yok (düşmüş) → uygulama yeniden kaydolur (APK 0.5.5+)
        "push": bool(device.fcm_token) if device.id is not None else None,
    }


@app.post("/api/watch/message")
def api_watch_message(device: Device = Depends(require_device)) -> dict:
    """APK 0.5.5 ve öncesi için: cevap alamazsa "Güzin yazdı"yı telefon kendisi söylüyordu. 0.5.6 kurulunca silinebilir."""
    return {"alert": False, "spoken_on": None}


class PublishCancelIn(BaseModel):
    publish_id: str | None = Field(default=None, max_length=80)


@app.post("/api/publish/cancel")
def api_publish_cancel(body: PublishCancelIn, device: Device = Depends(require_device)) -> dict:
    """Telefon: "N dk sonra paylaşılacak" bildirimindeki İptal düğmesi (V5)."""
    from jarvis.modules import publish
    ok, message = publish.cancel(body.publish_id)
    return {"cancelled": ok, "message": message}


class AgentConfirmIn(BaseModel):
    confirm_id: str = Field(min_length=1, max_length=40)  # zorunlu: eski bildirim yeni soruyu onaylamasın
    answer: bool


@app.post("/api/agent/confirm")
def api_agent_confirm(body: AgentConfirmIn, device: Device = Depends(require_device)) -> dict:
    """Telefon: bilgisayar ajanının "onay istiyor" bildirimindeki Evet/Hayır düğmesi (kuyruk 6b)."""
    from jarvis.agent import core as agent
    return {"message": agent.answer_confirm(body.confirm_id, body.answer)}


@app.get("/api/publish")
def api_publish(device: Device = Depends(require_device)) -> dict:
    from jarvis.modules import publish
    speak, display = publish.status_text()
    return {"speak": speak, "display": display, "jobs": publish.jobs()[-5:]}


@app.post("/api/chat", response_model=ChatOut)
async def api_chat(body: ChatIn, device: Device = Depends(require_device)) -> ChatOut:
    return await _answer(body.text.strip(), device)


ADSIZ = ("\n\n[Mikrofon bu cümleyi adın söylenmeden, sen az önce konuştuktan sonra duydu. Soru, bilgi isteği, iş ya da önceki konuya cevapsa sana "
         "söylenmiştir: normal cevapla (şüphedeysen de cevapla). Açıkça başka bir insana söyleniyorsa (\"kanka\", \"abi\", \"sen dün neredeydin\", "
         "birine anlatılan anı, telefon/oyun sohbeti, yanındakine bir şey gösterme: \"bak bak şuna\", \"vay be\", \"gördün mü\") not_for_me: true yaz, diğer alanları boş metin bırak.]")


def _gorev_baglami() -> str:
    from jarvis.agent import core

    r = core.running()
    return f"\n\n[Şu an bir bilgisayar görevi sürüyor: \"{r.task[:200]}\". Söz ona düzeltmeyse goreve_ekle; ayrı bir istekse görevden bağımsız cevapla.]" if r else ""


async def _answer(text: str, device: Device, akis=None) -> ChatOut:
    """Yazılı ve sesli komutların ortak yolu: yönlendirici, eşleşmezse Claude. akis(metin, bitti): Claude yazarken okunacak metin."""
    from jarvis.modules import geri, kurul
    from jarvis.router import benzer, liste
    from jarvis.voice import wake

    adsiz = device.id is None and wake.adsiz(text)
    kayit = "[Kurul sorusu]" if kurul.soru(text) is not None else text
    soru = _save(Message(device_id=device.id, role="user", text=kayit))

    phone = device.id is not None
    t0 = time.perf_counter()
    geri.yeni()
    r = await asyncio.to_thread(route, text, phone)  # okul komutları ağa çıkabilir
    if r is None and not adsiz and (v := liste.hatirla(text)):  # Claude bunu daha önce çevirmişti: bekleme
        r = await asyncio.to_thread(liste.yap, v, phone)
    if r is None:  # ses tanıma bir harfi yanlış yazmış olabilir: "sesi kız" (router/benzer.py)
        r = await asyncio.to_thread(benzer.dene, text, phone, adsiz)
    if r is not None:
        if r.intent == "gunaydin" and not phone:
            from jarvis.modules import haber
            await asyncio.to_thread(haber.sabah, True)
        if r.intent != "kurul":
            _ogren(text, r.intent not in ("anlamadim", "bos"))
        _timing.info("yönlendirici %s: %d ms", r.intent, (time.perf_counter() - t0) * 1000)
        geri.bitti(r.intent, r.speak)
        if r.action == "reset_session":
            kv_set(BRAIN_SESSION_KEY, None)
        if r.urls and device.id is None and load_config().school.open_homework_on_pc:
            # PC'deki HUD'dan soruldu: Deniz bilgisayar başında, ödev sayfalarını da aç.
            from jarvis.modules import school
            await asyncio.to_thread(school.open_on_pc, r.urls)
        msg = _save(Message(device_id=device.id, role="jarvis", text=r.display, speak=r.speak,
                            source="router", intent=r.intent))
        return ChatOut(id=msg.id, ok=True, speak=r.speak, display=r.display, source="router",
                       intent=r.intent, created_at=msg.created_at)

    from jarvis.modules import canli, kisisel, muzik_yorum, tarz

    if not phone and canli.acik() and (g := await asyncio.to_thread(canli.sor, text)):  # canlı kamera: soru o anki kareyle
        ok, soz, yazi = g
        kaynak = "claude" if ok else "error"
        msg = _save(Message(device_id=device.id, role="jarvis", text=yazi, speak=soz, source=kaynak, intent="kamera"))
        return ChatOut(id=msg.id, ok=ok, speak=soz, display=yazi, source=kaynak, intent="kamera", created_at=msg.created_at)
    istem, dogrudan = await asyncio.to_thread(kisisel.claude_istemi, text)
    if dogrudan:
        msg = _save(Message(device_id=device.id, role="jarvis", text=dogrudan, speak=dogrudan, source="router", intent="pano"))
        return ChatOut(id=msg.id, ok=True, speak=dogrudan, display=dogrudan, source="router", intent="pano",
                       created_at=msg.created_at)

    # Talimat değiştiyse, 30 dk konuşulmadıysa ya da 20 tur olduysa eski oturum sürdürülmez
    if akis and (adsiz or await asyncio.to_thread(kisisel.misafir)):  # belki bana değildi / misafir varken sesli okunmaz: cevabın tamamını bekle
        akis = None
    async with _brain_lock:
        sid = _brain_session()
        t1 = time.perf_counter()
        try:
            reply = await bridge().ask(istem + await asyncio.to_thread(tarz.istem) + await asyncio.to_thread(mod_istemi) + await asyncio.to_thread(muzik_yorum.baglam) + _gorev_baglami() + await asyncio.to_thread(benzer.ipucu, text) + (ADSIZ if adsiz else ""), sid, **({"akis": akis} if akis else {}))
        except Exception as e:  # noqa: BLE001 - claude.exe yok/bozuk: 500 yerine anlaşılır cevap
            logging.getLogger("jarvis.chat").exception("Claude köprüsü hatası")
            reply = BrainReply(ok=False, speak="Claude'a şu an ulaşamıyorum. Basit komutlar çalışıyor.",
                               display=f"Claude'a ulaşılamadı ({type(e).__name__}). Basit komutlar çalışıyor.",
                               error="bridge")
        _timing.info("Claude: %d ms (%s)", (time.perf_counter() - t1) * 1000, "ok" if reply.ok else reply.error)
        if reply.ok and reply.session_id:
            _brain_session_used(reply.session_id, sid)
    log = logging.getLogger("jarvis.chat")
    if adsiz and reply.ok and reply.not_for_me:  # odadaki biriyle konuşuyor: sus, cümleyi de saklama
        with session() as s:
            if (m := s.get(Message, soru.id)) is not None:
                s.delete(m)
                s.commit()
        log.info("Adsız cümle Jarvis'e söylenmemiş, sustum")
        return ChatOut(id=0, ok=True, speak="", display="", source="claude", intent="bana_degil", created_at=soru.created_at)
    if reply.ok and reply.isler:
        # Claude listeden iş seçti. Güç gibi ağır işler Deniz'in ağzından çıkmadı → Jarvis önce sorar
        r2 = await asyncio.to_thread(liste.yap, reply.isler, phone)
        log.info("Claude → işler %s: %s", reply.isler, r2.intent if r2 else "olmadı")
        if r2 is not None:
            _ogren(text, None, " ve ".join(liste.cumle(i) for i in reply.isler) if len(reply.isler) == 1 else "")
            if not adsiz and "Şunu yapamadım" not in r2.speak:
                liste.ezberle(text, reply.isler)
            return _is_cevabi(r2, device, "claude")
        if not reply.computer_task:  # "Tamam" deyip hiçbir şey yapmamış olma
            said = f"Bunu yapamadım: {', '.join(map(liste.cumle, reply.isler))}."
            msg = _save(Message(device_id=device.id, role="jarvis", text=said, speak=said, source="claude"))
            return ChatOut(id=msg.id, ok=True, speak=said, display=said, source="claude", created_at=msg.created_at)
    if reply.ok and reply.note:
        from jarvis.modules import yazi

        said = await asyncio.to_thread(yazi.ac, reply.note)
        msg = _save(Message(device_id=device.id, role="jarvis", text=f"{said}\n\n{reply.note}", speak=said, source="claude", intent="yazi"))
        return ChatOut(id=msg.id, ok=True, speak=said, display=msg.text, source="claude", intent="yazi", created_at=msg.created_at)
    if reply.ok and reply.computer_task:
        from jarvis.agent import core as agent
        from jarvis.modules import telefon

        if phone and telefon.telefon_isi(text, reply.computer_task):
            log.info("Claude → telefon görevi")
            said = "Bunu telefonda yapabilmem için Jarvis uygulamasını güncellemen gerek."  # yeni uygulama bunu göstermez, işi yapar
            msg = _save(Message(device_id=device.id, role="jarvis", text="Bunu telefonda yapıyorum.", speak=said, source="claude", intent="telefon"))
            return ChatOut(id=msg.id, ok=True, speak=said, display=said, source="claude", intent="telefon",
                           phone_task=reply.computer_task, created_at=msg.created_at)
        log.info("Claude → bilgisayar görevi: %s", reply.computer_task)
        from jarvis.modules import ultron

        if phone or ultron.aktif():  # telefondan yazılan istek bilinçli, Ultron sormaz: doğrudan başla
            said = await asyncio.to_thread(agent.start, reply.computer_task, phone)
        else:
            # PC'de (sürekli dinleme, yanlış duyuş olabilir) fare/klavyeyi almadan önce sor (16 Ara, hata 6).
            # "evet" intents._onay → agent.start; başka bir cümle soruyu düşürür.
            from jarvis.router import pending

            pending.ask("agent_task", task=reply.computer_task, phone=phone)
            said = f"Bunu ekranda yapayım mı: {reply.computer_task}?"
        msg = _save(Message(device_id=device.id, role="jarvis", text=said, speak=said, source="claude", intent="ajan"))
        return ChatOut(id=msg.id, ok=True, speak=said, display=said, source="claude", intent="ajan",
                       created_at=msg.created_at)
    if reply.ok:
        _ogren(text, False)
        from jarvis.router.intents import ekler

        threading.Thread(target=lambda: [e.sonra(text, reply.speak) for e in ekler()], daemon=True, name="sonra").start()
    source = "claude" if reply.ok else "error"
    if reply.ok and istem != text and not phone and kisisel.misafir():
        reply.speak = "Ekrana yazdım."
    msg = _save(Message(device_id=device.id, role="jarvis", text=reply.display, speak=reply.speak,
                        source=source))
    return ChatOut(id=msg.id, ok=reply.ok, speak=reply.speak, display=reply.display, source=source,
                   error=reply.error, created_at=msg.created_at)


def _is_cevabi(r, device: Device, kaynak: str) -> ChatOut:
    from jarvis.modules import geri

    geri.bitti(r.intent, r.speak)
    msg = _save(Message(device_id=device.id, role="jarvis", text=r.display, speak=r.speak, source=kaynak, intent=r.intent))
    return ChatOut(id=msg.id, ok=True, speak=r.speak, display=r.display, source=kaynak, intent=r.intent, created_at=msg.created_at)


def _ogren(metin: str, anlasildi: bool | None, dogru: str = "") -> None:
    """Yanlış duyulan sözü öğrenme (modules/sozluk.py); hatası cevabı bozmaz."""
    from jarvis.modules import sozluk

    try:
        if dogru:
            sozluk.ogren(metin, dogru)
        else:
            sozluk.sohbet(metin, bool(anlasildi))
    except Exception:  # noqa: BLE001
        logging.getLogger("jarvis.chat").exception("Ses düzeltmesi öğrenilemedi")


# ── Ses (Aşama 3) ────────────────────────────────────────────────────────────
async def _hear(request: Request, device: Device, vad: bool = True):
    """İstek gövdesindeki sesi yazıya çevirir (stt.Transcript)."""
    from jarvis.voice import stt

    declared = int(request.headers.get("content-length") or 0)
    if declared > MAX_AUDIO_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Ses kaydı çok uzun.")
    stt.hazirla()  # ses gelirken yüklensin
    data = await request.body()
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Ses kaydı çok uzun.")
    if len(data) < 1000:
        raise HTTPException(422, "Kayıt çok kısa, tekrar dener misin?")
    try:
        heard = await asyncio.to_thread(stt.transcribe, data, vad)
    except stt.SttError as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(e))
    logging.getLogger("jarvis.stt").info(
        "Ses (%s): %.1f sn, tepe %.2f, ortalama %.0f dB → %d ms (%s), %d karakter, güven %.2f%s",
        device.name, heard.audio_seconds, heard.peak, heard.rms_db, heard.took_ms, heard.device,
        len(heard.text), heard.confidence, " (emin değil)" if heard.unsure else "")
    if load_config().voice.debug_keep_audio:  # teşhis: sadece SON kayıt tutulur, varsayılan kapalı
        from jarvis.config import LOCAL_DIR
        (LOCAL_DIR / "debug").mkdir(parents=True, exist_ok=True)
        (LOCAL_DIR / "debug" / ("son_ses_pc.bin" if device.id is None else "son_ses_telefon.bin")).write_bytes(data)
    return heard


@app.post("/api/stt")
async def api_stt(request: Request, device: Device = Depends(require_device)) -> dict:
    """Sadece yazıya çevirir, komut çalıştırmaz (teşhis ve ileride dikte için)."""
    heard = await _hear(request, device)
    return {"text": heard.text, "seconds": round(heard.audio_seconds, 2), "peak": round(heard.peak, 3),
            "rms_db": round(heard.rms_db, 1), "confidence": round(heard.confidence, 2), "unsure": heard.unsure}


@app.post("/api/voice", response_model=ChatOut)
async def api_voice(request: Request, device: Device = Depends(require_device)) -> ChatOut:
    """Gövde: ham ses dosyası (m4a/mp3/wav/ogg/webm). Whisper → aynı komut yolu. Ses saklanmaz."""
    heard = await _hear(request, device)
    if heard.unsure:
        raise HTTPException(422, f"Tam anlayamadım (“{heard.text[:60]}” gibi duydum). Tekrar söyler misin?")
    if not heard.text:
        raise HTTPException(422, "Seni duyamadım, tekrar söyler misin?")
    out = await _answer(heard.text[:4000], device)
    out.heard = heard.text
    return out


class LookIn(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    image: str = Field(min_length=100, max_length=MAX_JSON_BYTES)  # base64 JPEG


@app.post("/api/look", response_model=ChatOut)
async def api_look(body: LookIn, device: Device = Depends(require_device)) -> ChatOut:
    """Telefonun kamerası: fotoğraf + soru. Fotoğraf saklanmaz, geçmişe yalnız soru ve cevap yazılır."""
    import base64
    import binascii

    from jarvis.modules import telefon

    try:
        jpeg = base64.b64decode(body.image, validate=True)
    except (binascii.Error, ValueError):
        jpeg = b""
    if jpeg[:3] != b"\xff\xd8\xff":
        raise HTTPException(422, "Fotoğraf okunamadı, tekrar çeker misin?")
    _save(Message(device_id=device.id, role="user", text="📷 " + body.question))
    r = await asyncio.to_thread(telefon.foto, body.question, jpeg)
    kaynak = "claude" if r.ok else "error"
    msg = _save(Message(device_id=device.id, role="jarvis", text=r.display, speak=r.speak, source=kaynak, intent="kamera"))
    return ChatOut(id=msg.id, ok=r.ok, speak=r.speak, display=r.display, source=kaynak, intent="kamera", error=r.error,
                   created_at=msg.created_at)


@app.post("/api/ders")
async def api_ders(request: Request, device: Device = Depends(require_device)) -> dict:
    """Telefonda kaydedilen ders (ham ADTS). Başlıklar: X-Ders-Id, X-Ders-Ad (yüzde kodlu), X-Ders-Baslangic (epoch ms), X-Ders-Sn.
    Aynı kimlik ikinci kez gelirse yeniden işlenmez: telefon cevabı alamayıp tekrar gönderebilir."""
    from urllib.parse import unquote

    from jarvis.modules import ders
    from jarvis.voice import stt

    h = request.headers
    try:
        kimlik = "t" + h.get("x-ders-id", "")
        yol = ders.ses_yolu(kimlik)
        bas, sn = datetime.fromtimestamp(int(h.get("x-ders-baslangic", "")) / 1000), int(h.get("x-ders-sn", "0"))
    except (ValueError, OSError, OverflowError):
        raise HTTPException(422, "Ders bilgisi eksik.")
    if any(x["id"] == kimlik for x in ders.liste()):
        return {"ok": True}
    stt.hazirla()
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_suffix(".part")
    boy = 0
    try:
        with open(gecici, "wb") as f:
            async for parca in request.stream():
                boy += len(parca)
                await asyncio.to_thread(f.write, parca)
        beklenen = h.get("content-length")
        if boy < 1000 or beklenen and int(beklenen) != boy:
            raise HTTPException(422, "Ses eksik geldi.")
        gecici.replace(yol)
    finally:
        gecici.unlink(missing_ok=True)
    x = await asyncio.to_thread(ders.telefondan, kimlik, unquote(h.get("x-ders-ad", ""))[:60], bas, sn)
    return {"ok": True, "ad": x["ad"]}


class PilotIn(BaseModel):
    request: str = Field(min_length=1, max_length=1000)
    done: list[str] = Field(default_factory=list, max_length=40)
    screen: str = Field(max_length=12000)
    first: bool = False


@app.post("/api/pilot")
async def api_pilot(body: PilotIn, device: Device = Depends(require_device)) -> dict:
    """Telefondaki Pilot'un bir adımı: ekranın yazılı özeti → komut satırları. Ekran metni loglanmaz, saklanmaz."""
    from jarvis.modules import telefon

    t0 = time.perf_counter()
    try:
        metin = await asyncio.to_thread(telefon.pilot, body.request, body.done, body.screen, body.first)
    except telefon.PilotHata as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(e))
    _timing.info("Pilot adımı: %d ms", (time.perf_counter() - t0) * 1000)
    return {"text": metin}


@app.post("/api/pilot/stop")
async def api_pilot_stop(device: Device = Depends(require_device)) -> dict:
    from jarvis.modules import telefon

    await asyncio.to_thread(telefon._bosta)
    return {"ok": True}


@app.post("/api/voice/listen")
async def api_voice_listen(request: Request, follow: bool = False, kes: int = 0, kim: str = "", on: int = 1, gecen: int = 0,
                           device: Device = Depends(require_device)) -> dict:
    """HUD sürekli dinleme: bir konuşma parçası → Jarvis'e mi söylendi? Komutu ÇALIŞTIRMAZ (HUD /api/chat'e yollar).
    Jarvis'e söylenmeyen konuşmanın metni döndürülmez, loglanmaz, saklanmaz."""
    from jarvis.voice import kulak, wake
    from jarvis.voice.kulak import _hitapli

    if device.id is None and (kulak.kulak.tabda() or kulak.kulak.saglikli() and not kulak.kulak.hud_dinliyor()):
        return {"addressed": False}  # Tab basılı ya da kulak dinliyor: aynı cümleyi o işliyor
    if device.id is None and not _hud_sec(kim[:40], bool(on)):
        return {"addressed": False}  # başka bir HUD penceresi dinliyor
    try:
        heard = await _hear(request, device, vad=False)  # HUD konuşmayı zaten ayırdı
    except HTTPException as e:
        if e.status_code == 422:  # çok kısa kayıt
            return {"addressed": False}
        raise
    if not heard.text:
        return {"addressed": False}
    if device.id is None and kulak.ses.metin and not kes:  # PC hoparlörü konuşuyor (yorum, hatırlatma): kendi sesini komut sanma
        ok, command = wake.kes(heard.text, kulak.ses.metin, not heard.unsure)
        if ok:
            kulak.ses.kes()
        return {"addressed": bool(ok and command), "heard": heard.text if ok else "", "command": _hitapli(heard.text, command) if ok and command else ""}
    if device.id is None and not follow and (kalan := kulak.kulak.takip_son - time.monotonic()) > 0:  # yoruma karşılık: "sana ne"
        follow, gecen = True, max(1, int((kulak.TAKIP - kalan) * 1000))
    if kes:  # Jarvis o an bu mesajı okuyor: susturma sözü mü, kendi yankısı mı?
        with session() as s:
            msg = s.get(Message, kes)
        ok, command = wake.kes(heard.text, (msg.speak or msg.text) if msg else "", not heard.unsure)
        if ok and not command:
            from jarvis.agent import core as agent

            command = "dur" if agent.running() else ""  # iş sürerken "dur" işi de durdurur
        return {"addressed": ok, "heard": heard.text if ok else "",
                "command": _hitapli(heard.text, command) if command and command != "dur" else command}
    # Emin olunmayan duyuş sadece açık hitapla kabul (kısa komutlarda güven düşük çıkabiliyor; uydurma
    # duyuşlarda başta "Jarvis" olmaz). Takip penceresi emin olunmayanı kabul etmez.
    # gecen: Jarvis susalı kaç ms oldu (yeni HUD). Eski HUD yalnız follow yollar (ilk 8 sn).
    ok, command = (wake.takip(heard.text, gecen < 8000 if gecen else True) if follow and not heard.unsure
                   else wake.addressed(heard.text))
    if not ok:
        return {"addressed": False}
    return {"addressed": True, "heard": heard.text, "command": _hitapli(heard.text, command), "adsiz": wake.adsiz(command)}


@app.get("/api/tts/{message_id}")
async def api_tts(message_id: int, parca: int = -1, device: Device = Depends(require_device)) -> Response:
    """Jarvis'in bir cevabının sesli hali (speak alanı). Hangi motorun okuduğu X-Jarvis-TTS'te."""
    from jarvis.voice import tts

    with session() as s:
        msg = s.get(Message, message_id)
    if msg is None or msg.role != "jarvis":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mesaj bulunamadı.")
    if parca < 0:
        return await _speech_response(msg.speak or msg.text)
    p = tts.parcala(msg.speak or msg.text)  # HUD cümle cümle çalar: ilk cümle hazır olunca konuşma başlar
    if parca >= len(p):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Böyle bir parça yok.")
    if parca + 1 < len(p):
        threading.Thread(target=tts.hazirla, args=(p[parca + 1],), daemon=True, name="tts-sonraki").start()
    r = await _speech_response(p[parca])
    r.headers["X-Jarvis-Parca"] = str(len(p))
    return r


async def _speech_response(text: str) -> Response:
    from jarvis.voice import tts

    t0 = time.perf_counter()
    try:
        speech = await asyncio.to_thread(tts.synthesize, text)
    except tts.TtsError as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(e))
    _timing.info("TTS %s%s: %d ms", speech.engine, " (önbellek)" if speech.cached else "",
                 (time.perf_counter() - t0) * 1000)
    return Response(content=speech.audio, media_type=speech.mime,
                    headers={"X-Jarvis-TTS": speech.engine, "Cache-Control": "no-store"})


# Claude'a gidip cevap gecikince HUD'un hemen çaldığı kısa dolgu sesleri (16 Ara: algılanan gecikme ~8 sn → ~1 sn).
# Sabit liste: bir kez seslendirilir, sonra hep önbellekten gelir.
FILLERS = ("Bir bakayım.", "Hemen bakıyorum.", "Bir saniye.")
FILLERS_ULTRON = ("Bakıyorum.", "İnceliyorum.", "Bekle.")


@app.get("/api/tts/phrase/{n}")
async def api_tts_phrase(n: int, device: Device = Depends(require_device)) -> Response:
    if not 0 <= n < len(FILLERS):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Böyle bir dolgu sesi yok.")
    from jarvis.modules import ultron

    return await _speech_response((FILLERS_ULTRON if ultron.aktif() else FILLERS)[n])


@app.get("/api/tts/{message_id}/envelope")
async def api_tts_envelope(message_id: int, device: Device = Depends(require_device)) -> dict:
    """Cevap sesinin 30 fps ses yüksekliği zarfı: telefondaki HUD konuşurken buna göre atar."""
    from jarvis.voice import tts

    with session() as s:
        msg = s.get(Message, message_id)
    if msg is None or msg.role != "jarvis":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mesaj bulunamadı.")
    try:
        speech = await asyncio.to_thread(tts.synthesize, msg.speak or msg.text)  # önbellekten gelir
        levels = await asyncio.to_thread(tts.envelope, speech.audio)
    except tts.TtsError as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(e))
    return {"fps": tts.ENVELOPE_FPS, "levels": levels}


HUD_FILE = SERVER_DIR.parent / "hud" / "index.html"


@app.get("/hud")
def hud(request: Request) -> Response:
    """PC'deki HUD ekranı. Sadece bu bilgisayardan (127.0.0.1) açılır; sayfaya yerel token gömülür.

    Host başlığı da kontrol edilir: başka bir alan adını 127.0.0.1'e çözdürüp (DNS rebinding)
    sayfayı ve token'ı okumak mümkün olmasın.
    """
    return _yerel_sayfa(request, HUD_FILE)


def _yerel_sayfa(request: Request, dosya) -> Response:
    host = (request.headers.get("host") or "").rsplit(":", 1)[0]
    if not is_loopback(request) or host not in ("127.0.0.1", "localhost"):
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    if not dosya.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"hud/{dosya.name} bulunamadı.")
    html = dosya.read_text(encoding="utf-8").replace(
        "/*__JARVIS_BOOT__*/", f'window.JARVIS_TOKEN = "{LOCAL_TOKEN}";')
    return Response(html, media_type="text/html; charset=utf-8",
                    headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
                             "X-Frame-Options": "DENY"})


# ── Deniz sayfası: Jarvis'in öğrendikleri (yalnız bu PC) ──
def _yalniz_pc(device: Device) -> None:
    if device.id is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND)


@app.get("/deniz")
def deniz(request: Request) -> Response:
    return _yerel_sayfa(request, HUD_FILE.with_name("deniz.html"))


@app.get("/api/deniz")
def api_deniz(device: Device = Depends(require_device)) -> dict:
    from jarvis.modules import tanima

    _yalniz_pc(device)
    return tanima.sayfa()


class DenizIn(BaseModel):
    tur: str = Field(max_length=20)
    id: str = Field(default="", max_length=600)
    yeni: str = Field(default="", max_length=600)
    ac: bool = True


@app.post("/api/deniz/{is_}")
def api_deniz_is(is_: str, body: DenizIn, device: Device = Depends(require_device)) -> dict:
    """sil | duzelt | ekle | hep | ayar"""
    from jarvis.modules import aliskanlik, kisisel, tanima

    _yalniz_pc(device)
    hata = ""
    if is_ == "sil":
        hata = "" if tanima.sil(body.tur, body.id) else "Bulunamadı."
    elif is_ == "duzelt":
        hata = tanima.duzelt(body.id, body.yeni)
    elif is_ == "ekle":
        s = kisisel.ekle(body.yeni)
        hata = "" if s.startswith("Aklımda:") else s
    elif is_ == "hep":
        hata = "" if aliskanlik.hep(body.id) else "Bulunamadı."
    elif is_ == "ayar":
        hata = "" if tanima.ayar(body.tur, body.ac) else "Bilinmeyen ayar."
    else:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    return {"ok": not hata, "hata": hata, "sayfa": tanima.sayfa()}


class KureIn(BaseModel):
    durum: str = Field(max_length=20)


@app.post("/api/kure")
def api_kure(body: KureIn, device: Device = Depends(require_device)) -> dict:
    """HUD'un durumu (dinliyor/düşünüyor/konuşuyor) → masaüstü küresi. Sadece bu PC'den."""
    if device.id is None:
        from jarvis.modules import kure

        kure.durum(body.durum)
    return {"ok": True}


@app.get("/api/voice/status")
async def api_voice_status(device: Device = Depends(require_device)) -> dict:
    from jarvis.voice import stt, tts

    return {"stt": stt.status(), "tts": await asyncio.to_thread(tts.status)}


@app.get("/api/messages", response_model=list[MessageOut])
def api_messages(limit: int = 50, device: Device = Depends(require_device)) -> list[MessageOut]:
    limit = max(1, min(limit, 200))
    with session() as s:
        rows = s.exec(select(Message).order_by(Message.id.desc()).limit(limit)).all()
    return [MessageOut(id=m.id, role=m.role, text=m.text, source=m.source, created_at=m.created_at)
            for m in reversed(rows)]


@app.post("/api/devices/fcm")
def api_fcm(body: FcmIn, device: Device = Depends(require_device)) -> dict:
    if device.id is None:  # PC'deki HUD'un yerel anahtarı: kaydedilecek bir telefon yok
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Bildirim kaydı sadece telefondan yapılır.")
    with session() as s:
        row = s.get(Device, device.id)
        changed = row.fcm_token != body.fcm_token
        row.fcm_token = body.fcm_token
        s.add(row)
        s.commit()
    if changed:
        logging.getLogger("jarvis.fcm").info("Telefon bildirim kaydını yeniledi (%s)", device.name)
    from jarvis.notify import outbox

    if outbox.pending():  # ulaşamadığım bildirimler şimdi gitsin
        threading.Thread(target=outbox.flush, daemon=True, name="outbox-flush").start()
    return {"status": "ok"}


# ── Takvim + özet (Aşama 4) ──────────────────────────────────────────────────
class CalendarEventIn(BaseModel):
    title: str | None = Field(default=None, max_length=500)
    begin: int  # epoch ms
    end: int | None = None
    all_day: bool = False
    location: str | None = Field(default=None, max_length=500)
    calendar: str | None = Field(default=None, max_length=200)
    id: int = 0
    repeats: bool = False


class CalendarSyncIn(BaseModel):
    events: list[CalendarEventIn] = Field(max_length=2000)
    range_start: int | None = None
    range_end: int | None = None


class BriefingIn(BaseModel):
    kind: str = Field(default="startup", pattern="^(startup|morning|ask)$")


@app.post("/api/calendar/sync")
def api_calendar_sync(body: CalendarSyncIn, device: Device = Depends(require_device)) -> dict:
    """Telefon, CalendarContract'tan okuduğu etkinlikleri (tüm takvimler) gönderir."""
    from jarvis.modules import calendar as cal

    n = cal.store([e.model_dump() for e in body.events], body.range_start, body.range_end)
    return {"status": "ok", "events": n}


@app.post("/api/briefing", response_model=ChatOut)
async def api_briefing(body: BriefingIn, device: Device = Depends(require_device)) -> ChatOut:
    """Özet üretip mesaj olarak kaydeder (PC'de HUD açılınca seslendirir)."""
    from jarvis.modules import briefing

    msg = await asyncio.to_thread(briefing.save, body.kind)
    if body.kind == "startup":
        if device.id is None:
            from jarvis.modules import haber
            await asyncio.to_thread(haber.sabah)
        # Oturum açılışı = "günaydın" modu (Control Center → Entertainment). Tepsi simgeleri
        # yüklensin ve özet okunmaya başlasın diye biraz bekle.
        from jarvis.modules import pc
        threading.Timer(25, pc.run_mode_async, ("gunaydin",)).start()
    return ChatOut(id=msg.id, ok=True, speak=msg.speak or "", display=msg.text, source="router",
                   intent=msg.intent, created_at=msg.created_at)


@app.get("/api/music/briefing")
def api_music(device: Device = Depends(require_device)) -> FileResponse:
    """Günaydın özetinin arka plan müziği (Deniz'in koyduğu mp3). Yoksa 404: istemci müziksiz okur."""
    path = load_config().briefing.music_path()
    if not path.is_file() or path.suffix.lower() not in (".mp3", ".m4a", ".ogg", ".wav"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Müzik dosyası yok.")
    mime = {".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".ogg": "audio/ogg", ".wav": "audio/wav"}[path.suffix.lower()]
    return FileResponse(path, media_type=mime, headers={"Cache-Control": "no-store"})


@app.get("/api/messages/{message_id}", response_model=ChatOut)
def api_message(message_id: int, device: Device = Depends(require_device)) -> ChatOut:
    """Tek bir Jarvis mesajı (sabah özeti bildirimine dokununca telefon bunu açar)."""
    with session() as s:
        msg = s.get(Message, message_id)
    if msg is None or msg.role != "jarvis":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mesaj bulunamadı.")
    return ChatOut(id=msg.id, ok=msg.source != "error", speak=msg.speak or msg.text, display=msg.text,
                   source=msg.source or "router", intent=msg.intent, created_at=msg.created_at)


def _calendar_panel() -> dict | None:
    from datetime import timedelta

    from jarvis.modules import calendar as cal

    snap = cal.snapshot()
    if not snap:
        return None
    today = datetime.now().date()
    days = []
    for d in (today, today + timedelta(days=1)):
        days.append({"label": cal.fmt_day(d, today),
                     "events": [{"time": cal.clock(e, d), "title": e.title, "location": e.location}
                                for e in cal.events_on(d, snap)]})
    return {"fetched_at": snap["synced_at"], "days": days}


# ── Okul: panel, OBS güvenlik kodu, elle kontrol ────────────────────────────
class ObsLoginIn(BaseModel):
    code: str = Field(min_length=1, max_length=12)


def _panel() -> dict:
    from jarvis.modules import school

    learn = school._load("learn_snapshot")
    obs = school.obs_view()
    out: dict = {"learn": None, "obs": {"session": school.obs_session_state(), "fetched_at": None,
                                       "grades": [], "attendance": []},
                 "calendar": _calendar_panel()}
    if learn:
        graded = sorted((g for g in learn["grades"] if g.get("score")), key=lambda g: g.get("date") or "",
                        reverse=True)
        out["learn"] = {
            "fetched_at": learn["fetched_at"],
            "pending": [{**it, "due_text": school.fmt_due(it["due"]), "left": school.fmt_left(it["due"])}
                        for it in school.pending_work(learn)],
            "recent_grades": graded[:8],
        }
    if obs:
        out["obs"].update({
            "fetched_at": obs["fetched_at"],
            "grades": [{"code": g["code"], "name": g["name"], "letter": g.get("letter"),
                        "entered": {k: v for k, v in g["components"].items() if v not in ("--", "")}}
                       for g in obs["grades"]],
            "attendance": obs["attendance"],
        })
    return out


def _pano() -> dict:
    """PC'deki HUD'un kartları (5 sn'de bir). Misafir modunda kişisel olan hiçbir şey dönmez."""
    from jarvis.modules import commands, kisisel, school

    out: dict = {"misafir": kisisel.misafir(), "pc": kisisel.gosterge(), "hava": commands.hava_ozet()}
    if out["misafir"]:
        return out
    learn = school._load("learn_snapshot")
    out["gunler"] = (_calendar_panel() or {}).get("days", [])
    out["odev"] = [{"ad": i.get("title") or "", "ders": school.short_course(i.get("course") or ""), "kalan": school.fmt_left(i["due"]),
                    "acil": _saat_kaldi(i["due"]) < 24} for i in (school.pending_work(learn) if learn else [])]
    out["sayac"] = [{"ad": t.get("text") or "Zamanlayıcı", "at": t["at"].isoformat()} for t in commands.timers()]
    try:
        from jarvis.modules import sure

        out["sure"] = sure.bugun_ozet()
    except Exception:  # noqa: BLE001 - süre takibi kapalı ya da yok
        out["sure"] = []
    from jarvis.modules import ders, takip

    k = ders.suren()
    out["dersler"] = ([{"ad": k.ad, "durum": "kaydediliyor"}] if k else []) + [
        {"ad": x["ad"], "durum": x["durum"]} for x in reversed(ders.liste()[-4:]) if x["durum"] != "kayıt"][:3]
    out["takip"] = [{"ad": x["k"], "son": re.sub(r"[*#_`]|^- ", "", x.get("son") or "")[:160]} for x in takip.liste()][:4]
    return out


def _saat_kaldi(iso: str | None) -> float:
    try:
        t = datetime.fromisoformat(iso or "")
        return (t - datetime.now(t.tzinfo)).total_seconds() / 3600
    except ValueError:
        return 1e9


@app.get("/api/pano")
async def api_pano(device: Device = Depends(require_device)) -> dict:
    return await asyncio.to_thread(_pano)


@app.get("/api/panel")
async def api_panel(device: Device = Depends(require_device)) -> dict:
    return await asyncio.to_thread(_panel)


@app.post("/api/school/refresh")
async def api_school_refresh(device: Device = Depends(require_device)) -> dict:
    """Panel'deki "Şimdi kontrol et": IEULearn + (oturum açıksa) OBS."""
    from jarvis.modules import school

    errors = []
    for fn in (school.check_learn, school.check_obs):
        try:
            await asyncio.to_thread(fn)
        except Exception as e:
            errors.append(str(e))
    panel = await asyncio.to_thread(_panel)
    panel["errors"] = errors
    return panel


@app.get("/api/obs/captcha")
async def api_obs_captcha(device: Device = Depends(require_device)) -> Response:
    from jarvis.modules import school

    try:
        img, ctype = await asyncio.to_thread(school.obs_start_login)
    except Exception as e:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"OBS'ye ulaşılamadı: {e}")
    return Response(content=img, media_type=ctype.split(";")[0], headers={"Cache-Control": "no-store"})


@app.post("/api/obs/login")
async def api_obs_login(body: ObsLoginIn, device: Device = Depends(require_device)) -> dict:
    from jarvis.modules import school
    from jarvis.modules.obs import ObsError

    try:
        await asyncio.to_thread(school.obs_finish_login, body.code)
    except ObsError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    return {"status": "ok"}


def _save(msg: Message) -> Message:
    with session() as s:
        s.add(msg)
        s.commit()
        s.refresh(msg)
        return msg
