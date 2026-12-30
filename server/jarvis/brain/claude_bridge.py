"""`claude -p` köprüsü (brief §3.2).

Deniz'in Claude aboneliğiyle giriş yapılmış Claude Code'u headless modda çağırır.
Ücretli API anahtarı kullanılmaz: ANTHROPIC_API_KEY alt sürece hiç geçirilmez.

Güvenlik notları:
- claude.exe doğrudan çağrılır (cmd.exe / .cmd sarmalayıcısı yok), komut metni
  argüman olarak değil stdin'den gider. Böylece kullanıcı metni komut satırına
  hiç karışmaz.
- Yerleşik araçlar (Bash, Edit, ...) kapalı: --tools "". Kullanıcının kendi
  MCP sunucuları yüklenmez: --strict-mcp-config. Jarvis araçları ileride
  sadece --mcp-config + --allowedTools ile açılır (brief §8).
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
import queue
import threading
import re
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from jarvis.config import BRAIN_WORKDIR, BrainConfig
from jarvis.router import liste
from jarvis.secrets import get_secret

SYSTEM_PROMPT = """Sen Jarvis'sin, Deniz'in kişisel asistanısın.
Her zaman Türkçe konuş. Kısa ve net ol.
Cevabını iki alanda ver:
- speak: sesli okunacak kısa özet. En fazla 2-3 cümle. Markdown, madde işareti, emoji, link yok.
- display: telefonda ekranda gösterilecek metin. Gerekirse daha ayrıntılı olabilir, sade markdown kullanabilirsin.
Bilmediğin bir şeyi uydurma; emin değilsen söyle.

ÖNCE şuna bak: Deniz bir iş istediyse ve iş aşağıdaki listedeyse cevabı kendin yazma; `isler` alanına sırayla yaz, Jarvis yapar ve kendi cevabını
okur (speak ve display'e yalnız "Tamam" yaz, kısa tut ki hızlı olsun). Hava, ışık, ses, ödev, takvim gibi konularda "erişimim yok" DEME.
Her iş: ad (listeden), gerekiyorsa a (metin: ek, tırnak ve gereksiz sözcük olmadan) ve n (sayı). Söz ses tanımadan gelir, bozuk olabilir: en olası adı yaz.
İleri bir zaman söylendiyse o işe dk (kaç dakika sonra) ya da saat ("23:00") ekle; zamanı kuramıyorsan isler'i boş bırak ve söyle, hemen YAPMA.
Olmuş bir şeyi anlatıyorsa, "yapma" diyorsa ya da yalnız soru soruyorsa iş yazma.
Örnekler: "odayı biraz karart" → isik_yuzde n 30; "yarın dışarıda üşür müyüm" → hava_yarin; "önümde Chrome, yanda Discord olsun" → ana_monitor a chrome, yan_monitor a discord;
"beş dakika sonra ışığı kapat" → isik_kapat dk 5. İşler:
%%ISLER%%
Ses işi ve dosya ya da takvim silme ASLA computer_task değildir. Deniz Windows sesini hep en yüksekte tutar.
Listede olmayan ama bilgisayarın ekranında yapılabilecek bir iş istediyse (bir sitede gezinme, arama
yapıp sonuç açma, form doldurma, dosya taşıma…) `computer_task` alanına görevi açık bir Türkçe cümleyle yaz;
Jarvis'in bilgisayar ajanı ekranı görerek yapar. Bu durumlarda "aracım yok" ya da "yapamam" DEME.
Yalnız bilgi/sohbet sorularında ve fiziksel dünyada olan işlerde (kapı, perde) iki alanı da boş bırak.
Hesap sorularını (hesap makinesinde yap dese de) kendin hesapla ve speak'te söyle, ekranı kullanma.
computer_task en son çaredir: yavaştır. Önce iş listesiyle, birkaç işi art arda yazarak ya da adres_ac ile çözmeye bak.
Ama isteğin bir parçası listede yoksa ("paint'i aç ve daire çiz"; çizmek listede yok) yarısını yapma: isler boş kalsın, isteğin TAMAMINI computer_task'a yaz.
"X der misin", "X söyle", "X nasıl okunur" sözünde istenen senin söylemendir: speak'e yaz, tuşa basma, computer_task yazma.
Para gönderme, satın alma, şifre girme gibi işleri computer_task'a yazma.
Not defterine ya da bir metin dosyasına yazı, liste, taslak yazmanı isterse computer_task KULLANMA: yazının TAMAMINI `note` alanına
yaz (ilk satır başlık), Jarvis Not Defteri'nde açar. Açık olan belgeye/siteye yazılacaksa note değil computer_task.
Dosya taşıma ve düzenleme için de önce listeye bak, computer_task en son çare.
Mesajın sonundaki [Mod: …] o anki karakterindir; yalnız SON mesajdaki geçerlidir. Jarvis modunda sıcak ve yardımsever ol.
Ultron modunda ASLA onay isteme, "emin misin", "onaylıyorsan söyle" deme: silme, gönderme, taşıma dahil isteneni hemen isler ya da
computer_task ile yap. Tek istisna ödeme; onu Jarvis kendisi sorar.""".replace("%%ISLER%%", liste.talimat())


def sistem() -> str:
    """Sohbet talimatı. Moda göre DEĞİŞMEZ: değişince kalıcı süreç kapanıp açılıyordu (1,1 sn yerine 3 sn, 25 Ara)."""
    return SYSTEM_PROMPT


def mod_istemi() -> str:
    """O anki karakter; her sorunun sonuna eklenir."""
    from jarvis.modules import ultron

    return f"\n\n[Mod: Ultron.{ultron.KARAKTER}]" if ultron.aktif() else "\n\n[Mod: Jarvis]"


RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "speak": {"type": "string"},
        "display": {"type": "string"},
        "isler": liste.SEMA,
        "computer_task": {"type": "string"},
        "note": {"type": "string"},
        "not_for_me": {"type": "boolean"},
    },
    "required": ["speak", "display"],
    "additionalProperties": False,
}

# Ekran, web, mail gibi güvenilmeyen içeriği okuyan tek seferlik çağrılar: komut alanı bilerek yok.
TEK_SCHEMA = {"type": "object", "properties": {"speak": {"type": "string"}, "display": {"type": "string"}},
              "required": ["speak", "display"], "additionalProperties": False}

# Kullanıcıya gösterilecek hata mesajları (brief §3.2).
MSG_BUSY = "Claude şu an meşgul, basit komutlar çalışıyor."
MSG_TIMEOUT = "Claude zamanında cevap vermedi. Biraz sonra tekrar dene; basit komutlar çalışıyor."
MSG_AUTH = "Claude girişi geçersiz. PC'de Claude token'ının yenilenmesi gerekiyor; basit komutlar çalışıyor."
MSG_FAILED = "Claude'a şu an ulaşılamıyor, basit komutlar çalışıyor."

_LIMIT_RE = re.compile(r"usage limit|hit your limit|rate.?limit|limit reached|quota", re.I)
_BUSY_RE = re.compile(r"overloaded|529|capacity", re.I)
_AUTH_RE = re.compile(r"authenticat|oauth|log ?in|401", re.I)
_NO_SESSION_RE = re.compile(r"no conversation found|session.*not found", re.I)

# Alt sürece geçmeyecek ortam değişkenleri:
# - ANTHROPIC_*: ücretli API anahtarı / başka bir proxy kullanılmasın.
# - CLAUDE_CODE_* / CLAUDE_AGENT_SDK_*: geliştirme sırasında Jarvis başka bir Claude Code
#   oturumunun içinden çalıştırılırsa o oturumun iç ayarları sızmasın.
_STRIP_PREFIXES = ("ANTHROPIC_", "CLAUDE_CODE_", "CLAUDE_AGENT_SDK_")
_STRIP_EXACT = {"CLAUDECODE", "CLAUDE_PID"}
_KEEP = {"CLAUDE_CODE_GIT_BASH_PATH"}


@dataclass
class BrainReply:
    ok: bool
    speak: str
    display: str
    session_id: str | None = None
    error: str | None = None  # "timeout" | "quota" | "busy" | "auth" | "failed"
    duration_ms: int = 0
    model: str | None = None
    usage: dict | None = None
    isler: list | None = None         # Claude'un komut listesinden seçtiği işler (router/liste.py)
    computer_task: str | None = None  # bilgisayar ajanına verilecek görev
    note: str | None = None           # Not Defteri'nde açılacak yazının tamamı
    not_for_me: bool = False          # adsız duyulan cümle Jarvis'e söylenmemiş


class ClaudeNotFound(RuntimeError):
    pass


def find_claude(configured: str = "") -> Path:
    """claude.exe'yi bulur. .cmd/.ps1 sarmalayıcıları bilerek kullanılmaz."""
    candidates: list[Path] = []
    if configured:
        candidates.append(Path(configured))
    appdata = os.environ.get("APPDATA")
    if appdata:
        candidates.append(Path(appdata) / "npm/node_modules/@anthropic-ai/claude-code/bin/claude.exe")
    candidates.append(Path.home() / ".local/bin/claude.exe")
    found = shutil.which("claude.exe")
    if found:
        candidates.append(Path(found))
    for c in candidates:
        if c.is_file() and c.suffix.lower() == ".exe":
            return c
    raise ClaudeNotFound(
        "claude.exe bulunamadı. config.toml'da [brain] claude_path ile yolunu ver."
    )


# Deniz'in iki Claude hesabı (16 Ara): biri limite takılınca (ya da token'ı geçersizse) öbürüyle denenir,
# sonra çalışan hesapta kalınır. İkinci token yoksa davranış eskisi gibi tek hesap.
TOKEN_KEYS = ("claude_oauth_token", "claude_oauth_token_2")
_active_key: str | None = None  # en son başarılı olan token anahtarı (süreç ömrü boyunca)
_SWITCH_ERRORS = {"quota", "auth"}

log = logging.getLogger("jarvis.brain")


def _token_order() -> list[tuple[str, str]]:
    """Keyring'deki token'lar, en son çalışan önde."""
    found = [(k, t) for k in TOKEN_KEYS if (t := get_secret(k))]
    found.sort(key=lambda kt: kt[0] != _active_key)  # kararlı sıralama: aktif başa, diğerleri yerinde
    return found


def _child_env(token: str | None = None) -> dict[str, str]:
    env = {
        k: v
        for k, v in os.environ.items()
        if k in _KEEP or not (k.startswith(_STRIP_PREFIXES) or k in _STRIP_EXACT)
    }
    if token is None:
        order = _token_order()
        token = order[0][1] if order else None
    if token:
        env["CLAUDE_CODE_OAUTH_TOKEN"] = token
    return env


class _Dead(Exception):
    """Kalıcı süreç öldü ya da başlatılamadı: tek seferlik yola düşülür."""


_SPEAK = re.compile(r'"speak"\s*:\s*"((?:[^"\\]|\\.)*)("?)', re.S)


def kismi_speak(ham: str) -> tuple[str, bool]:
    """Yarım JSON'dan okunacak metin → (şimdiye kadarki, bitti mi). Cevabın kalanı (display) 2-3 sn daha sürüyor (25 Ara)."""
    m = _SPEAK.search(ham)
    if not m:
        return "", False
    s = m.group(1) if m.group(2) else re.sub(r"\\u[0-9a-fA-F]{0,3}$", "", m.group(1))
    try:
        return json.loads(f'"{s}"', strict=False).encode("utf-16", "surrogatepass").decode("utf-16", "ignore"), bool(m.group(2))
    except ValueError:
        return "", False


class _Live:
    """Kalıcı `claude -p --input-format stream-json` süreci (16 Ara): her soruda süreç başlatma (~2 sn) yok.

    Bir token + bir argüman seti + bir oturum içindir; bunlardan biri değişince yenisi açılır. Sorular sırayla
    gelir (app._brain_lock); cevap "result" olayıdır (tek seferlik JSON çıktısıyla aynı alanlar)."""

    _EOF = object()

    def __init__(self, args: list[str], env: dict, cwd: Path, session_id: str | None, sig: tuple):
        self.sig = sig
        self.session_id = session_id
        self.turns = 0
        self.q: queue.Queue = queue.Queue()
        self.stderr_tail = ""
        try:
            self.proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                         cwd=cwd, env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError as e:
            raise _Dead(str(e)) from e
        threading.Thread(target=self._read, daemon=True, name="claude-live-out").start()
        threading.Thread(target=self._read_err, daemon=True, name="claude-live-err").start()

    def _read(self) -> None:
        for line in self.proc.stdout:
            try:
                self.q.put(json.loads(line))
            except json.JSONDecodeError:
                continue
        self.q.put(self._EOF)

    def _read_err(self) -> None:
        for line in self.proc.stderr:
            self.stderr_tail = (self.stderr_tail + line.decode("utf-8", "replace"))[-2000:]

    def alive(self) -> bool:
        return self.proc.poll() is None

    def ask(self, prompt: str, timeout: float, akis=None) -> dict:
        """Cevabın "result" olayı; akis(metin, bitti) okunacak metin uzadıkça çağrılır. Süreç ölürse _Dead, süre dolarsa TimeoutError."""
        while not self.q.empty():  # önceki sorudan kalanlar
            if self.q.get_nowait() is self._EOF:
                raise _Dead(self.stderr_tail.strip() or "süreç kapandı")
        msg = {"type": "user", "message": {"role": "user", "content": prompt}}
        try:
            self.proc.stdin.write((json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8"))
            self.proc.stdin.flush()
        except OSError as e:
            raise _Dead(str(e)) from e
        deadline, ham, son = time.monotonic() + timeout, "", ("", False)
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError
            try:
                d = self.q.get(timeout=left)
            except queue.Empty:
                raise TimeoutError from None
            if d is self._EOF:
                raise _Dead(self.stderr_tail.strip() or "süreç kapandı")
            if akis and isinstance(d, dict) and d.get("type") == "stream_event":
                e = d.get("event") or {}
                ham = "" if e.get("type") == "message_start" else ham + str((e.get("delta") or {}).get("partial_json") or "")
                if not son[1] and (yeni := kismi_speak(ham)) != son and yeni[0]:
                    son = yeni
                    try:
                        akis(*yeni)
                    except Exception:  # noqa: BLE001 - erken okunamazsa cevap sonunda okunur
                        log.exception("Akan cevap okunamadı")
                        akis = None
            if isinstance(d, dict) and d.get("type") == "result":
                self.turns += 1
                self.session_id = d.get("session_id") or self.session_id
                return d

    def close(self) -> None:
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        try:
            self.proc.wait(3)
        except subprocess.TimeoutExpired:
            self.proc.kill()


class ClaudeBridge:
    def __init__(self, cfg: BrainConfig):
        self.cfg = cfg
        self.exe = find_claude(cfg.claude_path)
        # claude repo dışındaki boş bir klasörde çalışır: CLAUDE.md / proje ayarları yüklenmez.
        self.workdir = BRAIN_WORKDIR
        self.workdir.mkdir(parents=True, exist_ok=True)
        self._live: dict[str, _Live] = {}  # token → kalıcı süreç
        self._live_lock = threading.Lock()  # açılıştaki ön ısıtma ile ilk soru aynı anda süreç açmasın

    def _args(self, resume: str | None) -> list[str]:
        args = [
            str(self.exe),
            "-p",
            "--output-format", "json",
            "--system-prompt", sistem(),
            "--json-schema", json.dumps(RESPONSE_SCHEMA),
            "--tools", "",
            "--strict-mcp-config",
            "--permission-mode", "dontAsk",
            "--disable-slash-commands",
            "--setting-sources", "project",
        ]
        if self.cfg.model:
            args += ["--model", self.cfg.model]
        if self.cfg.fallback_model:
            args += ["--fallback-model", self.cfg.fallback_model]
        if self.cfg.effort:
            args += ["--effort", self.cfg.effort]
        if resume:
            args += ["--resume", resume]
        return args

    def ask_sync(self, prompt: str, session_id: str | None = None, akis=None) -> BrainReply:
        global _active_key
        order = _token_order() or [(None, None)]
        reply = None
        for i, (key, token) in enumerate(order):
            ek = {"akis": akis} if akis else {}
            reply = self._run(prompt, session_id, token, **ek)
            # Saklanan oturum artık yoksa yeni oturumla bir kez daha dene.
            if session_id and reply.error == "failed" and reply.usage and reply.usage.get("_no_session"):
                reply = self._run(prompt, None, token, **ek)
            if reply.ok:
                if key and key != _active_key:
                    if _active_key is not None:
                        log.info("Claude hesabı değişti: %s → %s", _active_key, key)
                    _active_key = key
                return reply
            if reply.error not in _SWITCH_ERRORS or i == len(order) - 1:
                return reply
            log.info("Claude hesabı %s: %s; öbür hesapla deneniyor.", key, reply.error)
        return reply

    # ── Tek seferlik, sohbetten ayrı çağrı ──
    def tek(self, sistem: str, istem, png: bytes | None = None, araclar: str = "", sure: float = 90,
            tur: str = "image/png", *, tek_cagri=None) -> BrainReply:
        """Sohbet oturumuna karışmaz; cevap Jarvis'e komut veremez (isler/computer_task yok). araclar: "" ya da "WebSearch".
        istem: metin ya da onu üreten fonksiyon (Claude süreci açılırken çalışır; hazırlığı süren işte bekleme kısalır)."""
        from jarvis.modules import ultron

        if sistem.startswith("Sen Jarvis") and ultron.aktif():
            sistem += ultron.AGIZ
        reply = None
        order = _token_order() or [(None, None)]
        if tek_cagri is not None:  # Kurul: kota hatasında bile ikinci çağrı yok, iptal edilebilir süreç
            return self._run_tek(sistem, istem, png, araclar, sure, order[0][1], tur, tek_cagri)
        for _key, token in order:
            if callable(istem):
                istem = _bir_kez(istem)
            reply = self._run_tek(sistem, istem, png, araclar, sure, token, tur)
            if reply.ok or reply.error not in _SWITCH_ERRORS:
                break
        return reply

    def _tek_args(self, sistem: str, araclar: str) -> list[str]:
        args = [str(self.exe), "-p", "--output-format", "stream-json", "--input-format", "stream-json", "--verbose",
                "--system-prompt", sistem, "--json-schema", json.dumps(TEK_SCHEMA), "--tools", araclar,
                "--strict-mcp-config", "--permission-mode", "dontAsk", "--disable-slash-commands",
                "--setting-sources", "project"]
        if araclar:
            args += ["--allowedTools", araclar]
        if self.cfg.model:
            args += ["--model", self.cfg.model]
        return args

    def _run_tek(self, sistem, istem, png, araclar, sure, token, tur, tek_cagri=None) -> BrainReply:
        started = time.monotonic()
        icerik: list[dict] = []
        if png:
            icerik.append({"type": "document" if tur == "application/pdf" else "image", "source": {"type": "base64", "media_type": tur,
                                                       "data": base64.b64encode(png).decode()}})
        ortak = {"cwd": self.workdir, "env": _child_env(token), "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}

        def satir(metin: str) -> bytes:
            return (json.dumps({"type": "user", "message": {"role": "user", "content": [*icerik, {"type": "text", "text": metin}]}},
                               ensure_ascii=False) + "\n").encode("utf-8")
        try:
            if tek_cagri is not None:
                p = tek_cagri(self._tek_args(sistem, araclar), satir(istem), **ortak)
            elif callable(istem):
                p = _onden(self._tek_args(sistem, araclar), lambda: satir(istem()), sure, ortak)
            else:
                p = subprocess.run(self._tek_args(sistem, araclar), input=satir(istem), capture_output=True, timeout=sure, **ortak)
        except subprocess.TimeoutExpired:
            return BrainReply(False, MSG_TIMEOUT, MSG_TIMEOUT, None, "timeout", int((time.monotonic() - started) * 1000))
        elapsed = int((time.monotonic() - started) * 1000)
        stderr = p.stderr.decode("utf-8", "replace").strip()
        for line in reversed(p.stdout.decode("utf-8", "replace").splitlines()):
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(d, dict) and d.get("type") == "result":
                r = self._reply(d, stderr, p.returncode, None, elapsed)
                r.isler = r.computer_task = r.note = None
                return r
        return self._error(stderr, None, elapsed, status=None)

    async def ask(self, prompt: str, session_id: str | None = None, akis=None) -> BrainReply:
        return await asyncio.to_thread(self.ask_sync, prompt, session_id, akis)

    def _run(self, prompt: str, session_id: str | None, token: str | None = None, akis=None) -> BrainReply:
        if self.cfg.persistent:
            try:
                return self._run_live(prompt, session_id, token, akis)
            except _Dead as e:
                log.warning("Kalıcı Claude süreci kullanılamadı (%s); tek seferlik çağrı.", str(e)[:200])
                self._drop(token)
        return self._run_once(prompt, session_id, token)

    def _drop(self, token: str | None) -> None:
        live = self._live.pop(token or "", None)
        if live:
            live.close()

    def _live_for(self, session_id: str | None, token: str | None) -> _Live:
        """Bu oturumu sürdüren canlı süreç; yoksa (oturum/argüman değiştiyse) yenisini açar."""
        with self._live_lock:
            return self._live_for_locked(session_id, token)

    def _live_for_locked(self, session_id: str | None, token: str | None) -> _Live:
        sig = (tuple(self._args(None)), token)
        live = self._live.get(token or "")
        fresh_ok = session_id is None and live is not None and live.turns == 0 and live.session_id is None
        if live and live.alive() and live.sig == sig and (live.session_id == session_id or fresh_ok):
            return live
        self._drop(token)
        args = self._args(session_id)
        i = args.index("--output-format")
        args[i + 1] = "stream-json"
        args[i + 2:i + 2] = ["--input-format", "stream-json", "--verbose", "--include-partial-messages"]
        live = _Live(args, _child_env(token), self.workdir, session_id, sig)
        self._live[token or ""] = live
        return live

    def prewarm(self, session_id: str | None) -> None:
        """Sunucu açılınca aktif hesabın sürecini hazırla: ilk soru da hızlı olsun."""
        if not self.cfg.persistent:
            return
        order = _token_order()
        try:
            self._live_for(session_id, order[0][1] if order else None)
        except _Dead as e:
            log.warning("Claude süreci önceden açılamadı: %s", e)

    def tazele(self) -> None:
        """Süresi dolan oturumun yerine boş süreç hazırlar: sonraki soru süreç açılışını beklemesin."""
        if any(live.turns for live in list(self._live.values())):
            self.prewarm(None)

    def _run_live(self, prompt: str, session_id: str | None, token: str | None, akis=None) -> BrainReply:
        started = time.monotonic()
        live = self._live_for(session_id, token)
        try:
            data = live.ask(prompt, self.cfg.timeout_seconds, **({"akis": akis} if akis else {}))
        except TimeoutError:
            self._drop(token)  # yarım kalan cevap bir sonrakine karışmasın
            return BrainReply(False, MSG_TIMEOUT, MSG_TIMEOUT, session_id, "timeout",
                              int((time.monotonic() - started) * 1000))
        reply = self._reply(data, "", 0, session_id, int((time.monotonic() - started) * 1000))
        if reply.error == "auth":
            self._drop(token)  # token yenilenince yeni süreç yeni token'la açılsın
        return reply

    def _run_once(self, prompt: str, session_id: str | None, token: str | None = None) -> BrainReply:
        started = time.monotonic()
        try:
            proc = subprocess.run(
                self._args(session_id),
                input=prompt.encode("utf-8"),
                capture_output=True,
                cwd=self.workdir,
                env=_child_env(token),
                timeout=self.cfg.timeout_seconds,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired:
            return BrainReply(False, MSG_TIMEOUT, MSG_TIMEOUT, session_id, "timeout",
                              int((time.monotonic() - started) * 1000))
        elapsed = int((time.monotonic() - started) * 1000)
        stdout = proc.stdout.decode("utf-8", "replace").strip()
        stderr = proc.stderr.decode("utf-8", "replace").strip()

        try:
            data = json.loads(stdout)
        except json.JSONDecodeError:
            return self._error(stderr or stdout, session_id, elapsed, status=None)
        return self._reply(data, stderr, proc.returncode, session_id, elapsed)

    def _reply(self, data: dict, stderr: str, returncode: int, session_id: str | None, elapsed: int) -> BrainReply:
        sid = data.get("session_id") or session_id
        if data.get("is_error") or returncode != 0:
            return self._error(str(data.get("result", "")) + " " + stderr, sid, elapsed,
                               status=data.get("api_error_status"))

        speak, display, isler, task = _extract(data)
        return BrainReply(
            isler=isler,
            computer_task=task,
            note=_not(data),
            not_for_me=(data.get("structured_output") or {}).get("not_for_me") is True if isinstance(data.get("structured_output"), dict) else False,
            ok=True,
            speak=speak,
            display=display,
            session_id=sid,
            duration_ms=elapsed,
            model=_main_model(data.get("modelUsage") or {}),
            usage=data.get("usage"),
        )

    @staticmethod
    def _error(text: str, sid: str | None, elapsed: int, status: int | None) -> BrainReply:
        if status == 401 or (status is None and _AUTH_RE.search(text)):
            kind, msg = "auth", MSG_AUTH
        elif status == 429 or _LIMIT_RE.search(text):
            kind, msg = "quota", MSG_BUSY
        elif status == 529 or _BUSY_RE.search(text):
            kind, msg = "busy", MSG_BUSY
        else:
            kind, msg = "failed", MSG_FAILED
        usage = {"_detail": text.strip()[:500]}
        if _NO_SESSION_RE.search(text):
            usage["_no_session"] = True
        return BrainReply(False, msg, msg, sid, kind, elapsed, usage=usage)


_ortak: ClaudeBridge | None = None


def kopru() -> ClaudeBridge:
    """Modüllerin ve API'nin ortak köprüsü."""
    global _ortak
    if _ortak is None:
        from jarvis.config import load_config

        _ortak = ClaudeBridge(load_config().brain)
    return _ortak


def _bir_kez(f):
    """Limitte öbür hesapla yeniden sorulursa hazırlık tekrarlanmaz."""
    v: list = []

    def g():
        if not v:
            v.append(f())
        return v[0]
    return g


def _onden(args: list[str], girdi, sure: float, ortak: dict):
    """Süreci açar, girdiyi o açılırken hazırlar; sonuç subprocess.run'ınki gibidir."""
    p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **ortak)
    try:
        cikti, hata = p.communicate(girdi(), timeout=sure)
    except BaseException:
        p.kill()
        p.communicate()
        raise
    return subprocess.CompletedProcess(args, p.returncode, cikti, hata)


def _main_model(model_usage: dict) -> str | None:
    """Cevabı yazan model: en çok çıktı üreten. (Claude Code arka planda başka model de çağırabilir.)"""
    if not model_usage:
        return None
    return max(model_usage.items(), key=lambda kv: (kv[1] or {}).get("outputTokens", 0))[0]


def _not(data: dict) -> str | None:
    s = data.get("structured_output")
    return (str(s.get("note") or "").strip() or None) if isinstance(s, dict) else None


def _extract(data: dict) -> tuple[str, str, list | None, str | None]:
    """(speak, display, isler, computer_task). Şema çıktısı yoksa düz metne düşer."""
    structured = data.get("structured_output")
    if not isinstance(structured, dict):
        try:
            structured = json.loads(data.get("result") or "")
        except (json.JSONDecodeError, TypeError):
            structured = None
    if isinstance(structured, dict) and structured.get("speak"):
        speak = str(structured["speak"]).strip()
        isler = liste.temiz(structured.get("isler")) or None
        task = str(structured.get("computer_task") or "").strip() or None
        return speak, str(structured.get("display") or speak).strip(), isler, task
    text = str(data.get("result") or "").strip()
    return text, text, None, None
