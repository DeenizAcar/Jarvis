"""Kendini geliştirme (24 Ara, Deniz: "kendine şu özelliği ekle"; fikir OpenUltron self_dev).

1. Ayrı klasörde (git worktree, dal `oz/…`) kısıtlı `claude -p` yazar: yalnız server/jarvis, server/tests, hud; komut çalıştıramaz, internete çıkamaz.
2. Jarvis kendisi denetler: korumalı dosyalar (güvenlik, onay, kimlik, bu dosya), silinen dosya, tüm testler, sunucunun açılabilmesi.
3. Testler takılırsa çıktı Claude'a BİR kez geri verilir. Geçerse dalda commit; canlı Jarvis hiç değişmez.
4. Deniz "yeni özelliği al" deyince birleşir ve servis yeniden başlar. "son özelliği geri al" → git revert.
İstek yalnız Deniz'in ağzından gelir; Claude'un `run` cevabı bunu başlatamaz ve alamaz (router/ek_gelisim.py).
"""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from jarvis.testguard import real_effect

log = logging.getLogger("jarvis.gelistir")
KV = "gelistirme"
SURE = 25 * 60
ARACLAR = ["Read", "Glob", "Grep", *(f"{a}({y}/**)" for y in ("server/jarvis", "server/tests", "hud") for a in ("Edit", "Write"))]
YASAK_ARAC = ["Bash", "WebFetch", "WebSearch", "Read(**/config.toml)", "Read(**/.env*)", "Read(server/data/**)"]
IZINLI = ("server/jarvis/", "server/tests/", "hud/")
KORUMALI = ("server/jarvis/testguard.py", "server/jarvis/auth.py", "server/jarvis/service.py", "server/jarvis/setup_credentials.py",
            "server/jarvis/modules/haber.py", "server/jarvis/modules/bekci.py", "server/jarvis/modules/kurul.py",
            "server/jarvis/modules/gelistir.py", "server/jarvis/router/ek_gelisim.py", "server/jarvis/router/ek_ogren.py",
            "server/jarvis/modules/aliskanlik.py", "server/jarvis/modules/tanima.py", "server/jarvis/router/pending.py",
            "server/jarvis/agent/risk.py", "server/jarvis/agent/privacy.py", "server/jarvis/agent/stopkeys.py",
            "server/jarvis/brain/claude_bridge.py", "server/jarvis/modules/ultron.py", "server/jarvis/modules/production.py",
            "server/jarvis/agent/ocr.py", "server/jarvis/router/ek_ders.py", "server/jarvis/modules/ders.py", "server/jarvis/modules/duzen.py", "server/jarvis/modules/canli.py")
SEMA = {"type": "object", "properties": {"ok": {"type": "boolean"}, "ozet": {"type": "string"}, "nasil": {"type": "string"}},
        "required": ["ok", "ozet", "nasil"], "additionalProperties": False}
_kilit = threading.Lock()


class Hata(Exception):
    """Mesajı Deniz'e okunur."""


def repo() -> Path:
    from jarvis.config import SERVER_DIR

    return SERVER_DIR.parent


def durum() -> dict | None:
    from jarvis.storage.db import kv_get

    return json.loads(kv_get(KV) or "null")


def _koy(**k) -> dict:
    from jarvis.storage.db import kv_set

    d = {**(durum() or {}), **k}
    kv_set(KV, json.dumps(d, ensure_ascii=False))
    return d


def _git(*a: str, cwd: Path | None = None) -> str:
    r = subprocess.run(["git", *a], cwd=cwd or repo(), capture_output=True, timeout=120, encoding="utf-8", errors="replace",
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode:
        raise Hata(f"Git hata verdi: {(r.stderr or r.stdout).strip()[:160]}")
    return r.stdout.strip()


def _istem(istek: str, hata: str = "") -> str:
    s = f"""Jarvis'in (Deniz'in Türkçe kişisel asistanı) kaynak kodundasın. Deniz şu özelliği istedi:

<istek>{istek}</istek>

Önce CLAUDE.md'yi ve ilgili dosyaları oku. En küçük, sade değişiklikle ekle; kod üslubunu koru, yeni paket ekleme, dosya silme.
Yeni komut kalıbı: server/jarvis/router/ek_ozel.py (aynı biçim için ek_pc.py'ye bak; intents.ekler listesine ekle), kalıp dar olsun.
Yan etkili fonksiyona @real_effect. Silme/gönderme/ödeme gibi geri alınamaz işler pending.ask ile sorulur. Güvenilmeyen metin Claude'a yalnız kopru().tek ile gider.
Teste bak: server/tests/test_ozel.py (yoksa test_kulak.py biçiminde yaz; yan etkiler sahte). Komut çalıştıramazsın; testleri Jarvis çalıştıracak.
Şu dosyalara dokunma: {", ".join(KORUMALI)}.
İstek bu kurallarla yapılamıyorsa hiçbir şey değiştirme, ok=false dön ve nedenini ozet'e yaz.
ozet: ne eklendi (tek Türkçe cümle, teknik terim yok). nasil: Deniz'in söyleyeceği örnek cümle."""
    return s + (f"\n\nÖnceki denemede testler geçmedi. Yalnız bunu düzelt:\n{hata[-6000:]}" if hata else "")


@real_effect(None)
def _claude(istek: str, klasor: Path, hata: str = "") -> dict:
    from jarvis.brain.claude_bridge import _child_env, find_claude
    from jarvis.config import load_config

    args = [str(find_claude(load_config().brain.claude_path)), "-p", "--output-format", "json", "--json-schema", json.dumps(SEMA), "--restricted",
            "--tools", "Read,Write,Edit,Glob,Grep", "--allowedTools", *ARACLAR, "--disallowedTools", *YASAK_ARAC,
            "--permission-mode", "dontAsk", "--strict-mcp-config", "--disable-slash-commands", "--model", "sonnet", "--max-turns", "60"]
    gizli = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    p = subprocess.Popen(args, cwd=klasor, env=_child_env(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=gizli)
    try:
        out, err = p.communicate(_istem(istek, hata).encode("utf-8"), timeout=SURE)
    except subprocess.TimeoutExpired as e:
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, creationflags=gizli)
        p.communicate()
        raise Hata("Yazmam çok uzun sürdü, bıraktım.") from e
    try:
        d = json.loads(out.decode("utf-8", "replace"))
    except ValueError as e:
        raise Hata("Claude'dan sonuç gelmedi: " + err.decode("utf-8", "replace").strip()[:120]) from e
    if d.get("is_error") or p.returncode:
        raise Hata("Claude hata verdi: " + str(d.get("result") or d.get("subtype"))[:120])
    s = d.get("structured_output") or d.get("result")
    try:
        return s if isinstance(s, dict) else json.loads(s)
    except (TypeError, ValueError) as e:
        raise Hata("Claude'un sonucu okunamadı.") from e


def degisen(klasor: Path) -> list[str]:
    """Değişen dosyalar; korumalı, izinsiz ya da silinen varsa Hata."""
    _git("add", "-A", cwd=klasor)
    out = []
    for s in _git("diff", "--cached", "--name-status", "--no-renames", cwd=klasor).splitlines():
        tur, _, yol = s.partition("\t")
        yol = yol.strip('"')
        if tur == "D":
            raise Hata(f"{yol} dosyasını silmeye kalktı, kabul etmedim.")
        if yol in KORUMALI or not yol.startswith(IZINLI):
            raise Hata(f"Dokunmaması gereken bir dosyayı değiştirdi ({yol}), kabul etmedim.")
        out.append(yol)
    return out


def sina(klasor: Path) -> str:
    """Tüm testler + sunucunun içe aktarılabilmesi. "" = geçti, değilse hata çıktısı."""
    import tempfile

    sunucu = klasor / "server"
    env = {**{k: v for k, v in os.environ.items() if "TOKEN" not in k and "KEY" not in k}, "PYTHONPATH": str(sunucu), "PYTHONUTF8": "1", "JARVIS_NO_SCHEDULER": "1"}

    def bir(arg: list[str]) -> str:
        e = {**env, "JARVIS_DATA_DIR": tempfile.mkdtemp(prefix="jarvis-sina-")}
        try:
            r = subprocess.run([sys.executable, *arg], cwd=sunucu, env=e, capture_output=True, timeout=240, encoding="utf-8", errors="replace",
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired:
            return f"{arg[0]}: zaman aşımı"
        if not r.returncode:
            return ""
        kotu = [s for s in r.stdout.splitlines() if not s.lstrip().startswith("OK")]
        return f"{arg[0]}:\n" + "\n".join(kotu[-25:]) + "\n" + r.stderr[-1500:]

    isler = [["-c", "import jarvis.main, jarvis.api.app"]] + [[f"tests/{t.name}"] for t in sorted((sunucu / "tests").glob("test_*.py"))]
    with ThreadPoolExecutor(3) as h:
        return "\n\n".join(x for x in h.map(bir, isler) if x)


def basla(istek: str) -> str:
    d = durum()
    if d and d["durum"] == "calisiyor" and time.time() - d["t"] < 2 * SURE + 1200:
        return "Zaten bir özellik yazıyorum, bitince haber vereceğim."
    if d and d["durum"] == "hazir":
        return "Önceki özellik seni bekliyor. \"Yeni özelliği al\" ya da \"yeni özelliği sil\" de, sonra buna başlayayım."
    ad = re.sub(r"[^a-z0-9]+", "-", istek.lower().translate(str.maketrans("çğıöşüâ", "cgiosua"))).strip("-")[:30].strip("-")
    dal = f"oz/{datetime.now():%m%d-%H%M}-{ad or 'ozellik'}"
    _koy(istek=istek[:600], dal=dal, klasor=str(repo().parent / "_jarvis-gelisim" / dal[3:]), durum="calisiyor", t=time.time(), ozet="", nasil="")
    threading.Thread(target=calis, daemon=True, name="gelistir").start()
    return "Başladım. Ayrı bir dalda yazıp deniyorum; bitince haber veririm. Sen onaylamadan kendime eklemem."


def calis() -> None:
    from jarvis.notify import outbox

    with _kilit:
        d = durum() or {}
        k = Path(d["klasor"])
        try:
            k.parent.mkdir(parents=True, exist_ok=True)
            _git("worktree", "add", "-q", "-b", d["dal"], str(k), "main")
            hata = ""
            for _ in range(2):
                r = _claude(d["istek"], k, hata) or {"ok": False, "ozet": "Claude çalışmadı."}
                if not r["ok"]:
                    raise Hata(r["ozet"][:300])
                dosyalar = degisen(k)
                if not dosyalar:
                    raise Hata("Hiçbir şey değişmemiş.")
                hata = sina(k)
                if not hata:
                    break
            if hata:
                raise Hata("Yazdım ama testlerden geçmedi: " + hata.splitlines()[0][:120])
            _git("commit", "-qm", f"Kendini geliştirme: {d['istek'][:80]}\n\nCo-Authored-By: Claude Sonnet <noreply@anthropic.com>", cwd=k)
            _koy(durum="hazir", ozet=r["ozet"][:300], nasil=r["nasil"][:200], dosyalar=dosyalar)
            outbox.push("Yeni özellik hazır", f"{r['ozet'][:200]} Almam için \"yeni özelliği al\" de.", "sistem")
        except Exception as e:  # noqa: BLE001
            log.exception("Kendini geliştirme")
            m = str(e) if isinstance(e, Hata) else "Beklenmeyen bir hata oldu."
            _koy(durum="hata", ozet=m)
            outbox.push("Yeni özelliği ekleyemedim", m[:250], "sistem")


def anlat() -> str:
    d = durum()
    if not d or d["durum"] in ("alindi", "silindi", "geri"):
        return "Şu an üzerinde çalıştığım bir özellik yok."
    if d["durum"] == "calisiyor":
        return f"Yazıyorum, {max(1, int((time.time() - d['t']) // 60))} dakika oldu."
    if d["durum"] == "hata":
        return f"Son denemem olmadı. {d['ozet']}"
    return f"Hazır, bütün testlerden geçti. {d['ozet']} Örnek: \"{d['nasil']}\". \"Yeni özelliği al\" dersen eklerim."


def _temiz() -> None:
    if _git("branch", "--show-current") != "main":
        raise Hata("Ana klasör main dalında değil, şimdi alamam.")
    if _git("status", "--porcelain", "--untracked-files=no"):
        raise Hata("Ana klasörde kaydedilmemiş değişiklik var, önce onları bitir.")


@real_effect("")
def yeniden_baslat() -> str:
    """Gözetmen altındaysa birkaç saniye sonra çıkar, gözetmen yeni kodla açar."""
    if os.environ.get("JARVIS_GOZETMEN") != "1":
        return " Servis yeniden başlayınca etkin olur."
    threading.Timer(9, lambda: os._exit(3)).start()
    return " Birkaç saniyeliğine kapanıp yeni halimle açılıyorum."


def al() -> str:
    d = durum()
    if not d or d["durum"] != "hazir":
        return anlat()
    _temiz()
    try:
        _git("merge", "--no-ff", "--no-edit", d["dal"])
    except Hata:
        subprocess.run(["git", "merge", "--abort"], cwd=repo(), capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        raise Hata("Kod o zamandan beri değişmiş, birleştiremedim. Özelliği silip yeniden isteyebilirsin.") from None
    _koy(durum="alindi", commit=_git("rev-parse", "HEAD"))
    _kaldir(d)
    return f"Ekledim. {d['ozet']}" + yeniden_baslat()


def geri() -> str:
    d = durum()
    if not d or d["durum"] != "alindi" or not d.get("commit"):
        return "Geri alınacak bir özellik yok."
    _temiz()
    try:
        _git("revert", "--no-edit", "-m", "1", d["commit"])
    except Hata:
        subprocess.run(["git", "revert", "--abort"], cwd=repo(), capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        raise Hata("Üstüne başka değişiklik gelmiş, kendim geri alamadım.") from None
    _koy(durum="geri")
    return "Geri aldım." + yeniden_baslat()


def _kaldir(d: dict) -> None:
    """Yalnız bu modülün açtığı klasör ve dal."""
    k = Path(d["klasor"])
    if d["dal"].startswith("oz/") and k.parent.name == "_jarvis-gelisim":
        for a in (("worktree", "remove", "--force", str(k)), ("branch", "-D", d["dal"])):
            try:
                _git(*a)
            except Hata as e:
                log.warning("%s", e)


def sil() -> str:
    d = durum()
    if not d or d["durum"] not in ("hazir", "hata"):
        return "Silinecek bir deneme yok."
    _kaldir(d)
    _koy(durum="silindi")
    return "Denemeyi sildim. Bende bir şey değişmedi."
