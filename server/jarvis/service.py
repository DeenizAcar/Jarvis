"""Pencere-siz servis başlatıcı (`jarvis-service.exe`, Görev Zamanlayıcı bunu çalıştırır).

Kendisi sunucu değildir, gözetmendir:
- Sunucuyu (`python -m jarvis.main --wait-tailscale`) konsol penceresi olmadan alt süreç
  olarak başlatır, çıktısını `%LOCALAPPDATA%\\Jarvis\\logs\\service.log` dosyasına yazar.
- Sunucu çökerse ya da açılamazsa (port dolu vb.) artan beklemeyle yeniden başlatır.
- `scripts\\jarvis-servis.ps1 durdur` adlandırılmış olayı (STOP_EVENT_NAME) tetikleyince
  sunucuyu alt süreçleriyle birlikte kapatır ve 0 koduyla çıkar.
- Aynı olay tek kopya kilididir: ikinci bir kopya hemen çıkar.
- `--hud` (kurulum dosyasının "Jarvis" kısayolu): servis kapalıysa başlatır, hazır olunca HUD'u açar; açıksa yalnız HUD'u açar.

pythonw altında sys.stdout/sys.stderr None'dır; burada print kullanılmaz.
"""

from __future__ import annotations

import ctypes
import logging
import os
import subprocess
import sys
import threading
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

from jarvis.config import LOCAL_DIR, SERVER_DIR

LOG_DIR = LOCAL_DIR / "logs"
LOG_FILE = LOG_DIR / "service.log"
STOP_EVENT_NAME = "Local\\JarvisServiceStop"

_ERROR_ALREADY_EXISTS = 183
_WAIT_OBJECT_0 = 0
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_BACKOFF_START = 5
_BACKOFF_MAX = 60
# Sunucu bu kadar ayakta kaldıysa "sağlıklı açılmıştı" sayılır, bekleme sıfırlanır.
_HEALTHY_SECONDS = 60


class _StopEvent:
    """Adlandırılmış Windows olayı: hem durdurma sinyali hem tek kopya kilidi."""

    def __init__(self) -> None:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateEventW.restype = ctypes.c_void_p
        k32.CreateEventW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]
        k32.WaitForSingleObject.restype = ctypes.c_uint32
        k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        self._k32 = k32
        # manual-reset, başlangıçta sönük
        self._handle = k32.CreateEventW(None, 1, 0, STOP_EVENT_NAME)
        err = ctypes.get_last_error()
        if not self._handle:
            raise OSError(err, "CreateEventW başarısız")
        self.already_running = err == _ERROR_ALREADY_EXISTS

    def wait(self, seconds: float) -> bool:
        """Durdurma istenirse True; süre dolarsa False."""
        return self._k32.WaitForSingleObject(self._handle, int(seconds * 1000)) == _WAIT_OBJECT_0


class _BasicLimits(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", ctypes.c_uint32),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", ctypes.c_uint32),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", ctypes.c_uint32),
        ("SchedulingClass", ctypes.c_uint32),
    ]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _BasicLimits),
        ("IoInfo", ctypes.c_uint64 * 6),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


def _enter_kill_on_close_job() -> int | None:
    """Gözetmeni "kapanınca hepsini öldür" Job nesnesine sokar.

    Alt süreçler Job'u miras alır. Gözetmen nasıl ölürse ölsün (Görev Yöneticisi, görevin
    sonlandırılması) Job'un tek tanıtıcısı kapanır ve Windows sunucuyu da öldürür; yetim
    sunucu portu tutmaz. (uv'nin exe başlatıcısının kendi Job'u torunları kapsamıyor.)
    Dönen tanıtıcı süreç boyunca açık kalmalı.
    """
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateJobObjectW.restype = ctypes.c_void_p
    k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
    k32.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
    k32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    job = k32.CreateJobObjectW(None, None)
    if not job:
        return None
    info = _ExtendedLimits()
    # KILL_ON_JOB_CLOSE | BREAKAWAY_OK (HUD'un Edge penceresi isteyerek Job dışında başlar)
    info.BasicLimitInformation.LimitFlags = 0x2000 | 0x800
    ok = k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))  # 9 = ExtendedLimitInformation
    ok = ok and k32.AssignProcessToJobObject(job, k32.GetCurrentProcess())
    return job if ok else None


def _setup_logging() -> logging.Logger:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(LOG_FILE, maxBytes=1_000_000, backupCount=5, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%Y-%m-%d %H:%M:%S"))
    log = logging.getLogger("jarvis.service")
    log.setLevel(logging.INFO)
    log.addHandler(handler)
    log.propagate = False
    return log


def _spawn() -> subprocess.Popen:
    # pythonw.exe (pencere-siz) ile aynı klasördeki python.exe: gizli konsolu olur,
    # böylece sunucunun kendi alt süreçleri (claude.exe, tailscale.exe) de pencere açmaz.
    python = Path(sys.executable).with_name("python.exe")
    env = dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1", JARVIS_GOZETMEN="1")
    return subprocess.Popen(
        [str(python), "-m", "jarvis.main", "--wait-tailscale"],
        cwd=SERVER_DIR,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        creationflags=_NO_WINDOW,
    )


def _pump(child: subprocess.Popen, log: logging.Logger) -> None:
    assert child.stdout is not None
    for raw in child.stdout:
        line = raw.decode("utf-8", "replace").rstrip()
        if line:
            log.info("| %s", line)


def _kill_tree(child: subprocess.Popen) -> None:
    """Sunucuyu ve onun başlattığı her şeyi (claude.exe vb.) kapatır."""
    try:
        subprocess.run(["taskkill", "/PID", str(child.pid), "/T", "/F"],
                       capture_output=True, timeout=15, creationflags=_NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired):
        child.kill()
    try:
        child.wait(10)
    except subprocess.TimeoutExpired:
        pass


HUD_PROFILE = LOCAL_DIR / "hud_profile"


def edge_path() -> str | None:
    import shutil

    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")):
        if base and (p := Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe").is_file():
            return str(p)
    return shutil.which("msedge")


def open_hud(greet: bool = False) -> bool:
    """HUD'u çerçevesiz Edge penceresinde açar.

    Ayrı profil (`hud_profile`): Edge zaten arka planda çalışıyorsa (başlangıç hızlandırma) komut
    satırı bayrakları yok sayılır; ayrı profil ayrı tarayıcı süreci demek, bayraklar uygulanır.
    `--autoplay-policy`: açılış özeti tıklama beklemeden seslendirilsin. Mikrofon izni bu profilde
    bir kez verilir. (scripts/jarvis-servis.ps1 hud aynı profili kullanır.)
    """
    edge = edge_path()
    if not edge:
        return False
    url = "http://127.0.0.1:8765/hud" + ("#greet" if greet else "")
    args = [edge, f"--app={url}", f"--user-data-dir={HUD_PROFILE}", "--window-size=1360,860", "--start-maximized",
            "--autoplay-policy=no-user-gesture-required", "--no-first-run", "--no-default-browser-check"]
    # Gözetmenin Job'undan ayrıl: servis durunca/yeniden başlayınca pencere kapanmasın.
    breakaway = 0x01000000  # CREATE_BREAKAWAY_FROM_JOB
    try:
        subprocess.Popen(args, close_fds=True, creationflags=breakaway)
    except OSError:
        subprocess.Popen(args, close_fds=True)
    return True


def _hud_when_ready(log: logging.Logger, stop: "_StopEvent", greet: bool = True) -> None:
    """Sunucu cevap verince HUD'u aç. greet: oturum açılışı (açılış özeti seslendirilir)."""
    import urllib.request

    deadline = time.monotonic() + 300  # Tailscale + Whisper ısınması uzun sürebilir
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen("http://127.0.0.1:8765/health", timeout=3) as r:
                if r.status == 200:
                    log.info("HUD açılıyor%s." % (" (açılış özeti)" if greet else "") if open_hud(greet) else "Edge bulunamadı, HUD açılamadı.")
                    return
        except OSError:
            pass
        if stop.wait(3):
            return
    log.warning("Sunucu 5 dk içinde hazır olmadı; HUD açılmadı.")


def main() -> int:
    log = _setup_logging()
    stop = _StopEvent()
    hud = "--hud" in sys.argv[1:]
    if stop.already_running:
        if hud:
            _hud_when_ready(log, stop, greet=False)
        log.info("Jarvis servisi zaten çalışıyor; bu kopya çıkıyor.")
        return 0

    log.info("=== Jarvis servisi başladı (gözetmen pid %s) ===", os.getpid())
    from jarvis.prio import normal_priority

    if not normal_priority():  # sunucu ve claude bunu miras alır
        log.warning("Süreç önceliği normale alınamadı; PC yoğunken Jarvis yavaş kalabilir.")
    job = _enter_kill_on_close_job()  # noqa: F841 — tanıtıcı süreç boyunca açık kalmalı
    if job is None:
        log.warning("Job nesnesi kurulamadı: gözetmen zorla öldürülürse sunucu yetim kalabilir.")
    # Görev Zamanlayıcı "--login" ile çalıştırır: sadece oturum açılışında HUD + açılış özeti
    # (elle "baslat"ta ve çökme sonrası yeniden başlatmada açılmaz).
    if hud:
        threading.Thread(target=_hud_when_ready, args=(log, stop, False), daemon=True, name="hud").start()
    elif "--login" in sys.argv[1:]:
        from jarvis.config import load_config

        try:
            wanted = load_config().briefing.hud_on_login
        except Exception as e:
            log.warning("config.toml okunamadı (%s); HUD açılmayacak.", e)
            wanted = False
        if wanted:
            threading.Thread(target=_hud_when_ready, args=(log, stop), daemon=True, name="hud").start()
        # Kapalıyken (8 Ara, Deniz: "ben açmadığım sürece hiçbir şey yapmasın") açılışta pencere, ses ve
        # Control Center profil geçişi olmaz; profil geçişi HUD'un /api/briefing startup çağrısına bağlı.
    backoff = _BACKOFF_START
    while True:
        started = time.monotonic()
        try:
            child = _spawn()
        except OSError as e:
            log.error("Sunucu başlatılamadı: %s", e)
        else:
            log.info("Sunucu başlatıldı (pid %s).", child.pid)
            pump = threading.Thread(target=_pump, args=(child, log), daemon=True)
            pump.start()
            while child.poll() is None:
                if stop.wait(1):
                    log.info("Durdurma isteği alındı; sunucu kapatılıyor.")
                    _kill_tree(child)
                    pump.join(5)
                    log.info("=== Jarvis servisi durdu ===")
                    return 0
            pump.join(5)
            lived = time.monotonic() - started
            if lived >= _HEALTHY_SECONDS:
                backoff = _BACKOFF_START
            log.warning("Sunucu kapandı (çıkış kodu %s, %d sn çalıştı).", child.returncode, lived)

        log.info("%d sn sonra yeniden başlatılacak.", backoff)
        if stop.wait(backoff):
            log.info("=== Jarvis servisi durdu ===")
            return 0
        backoff = min(backoff * 2, _BACKOFF_MAX)


if __name__ == "__main__":
    raise SystemExit(main())
