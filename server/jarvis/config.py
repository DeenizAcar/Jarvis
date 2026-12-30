"""Ayarları config.toml'dan okur (yoksa varsayılanlar kullanılır).

Şifre ve token'lar burada DEĞİL, keyring'de tutulur (brief §8).
"""

from __future__ import annotations

import copy
import logging
import os
import threading
import tomllib
from dataclasses import dataclass, field, fields
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = SERVER_DIR / "config.toml"
# JARVIS_DATA_DIR: testlerde gerçek veritabanına dokunmamak için.
DATA_DIR = Path(os.environ.get("JARVIS_DATA_DIR") or SERVER_DIR / "data")
# claude -p bu boş klasörde çalışır. Repo DIŞINDA olmalı: Claude üst klasörlerdeki
# CLAUDE.md dosyalarını da okur; repo'daki geliştirme notları beyne sızmasın.
LOCAL_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Jarvis"
BRAIN_WORKDIR = LOCAL_DIR / "brain_workspace"
# Gizli dosyalar (Firebase hizmet hesabı anahtarı vb.) repo dışında durur.
SECRETS_DIR = LOCAL_DIR / "secrets"


@dataclass
class ServerConfig:
    host: str = "tailscale"
    port: int = 8765


@dataclass
class BrainConfig:
    claude_path: str = ""
    model: str = ""
    fallback_model: str = ""
    effort: str = ""
    timeout_seconds: int = 120
    # Kalıcı claude süreci (stream-json): her soruda süreç başlatma (~2 sn) yok. False = eski tek seferlik çağrı.
    persistent: bool = True
    # Sabah bu saatte Claude'a kısa selam: 5 saatlik kullanım penceresi erken başlar. "" = kapalı.
    warmup_time: str = "07:30"
    warmup_model: str = "haiku"


@dataclass
class NotifyConfig:
    # Firebase Admin SDK hizmet hesabı JSON'u. Boş = SECRETS_DIR/firebase-adminsdk.json
    service_account: str = ""

    def service_account_path(self) -> Path:
        return Path(self.service_account) if self.service_account else SECRETS_DIR / "firebase-adminsdk.json"


@dataclass
class SchoolConfig:
    # OBS/IEULearn kontrol saatleri (gece yok, brief §5.1: 2-3 saatte bir)
    check_hours: str = "8,11,14,17,20,23"
    # IEULearn (yeni ödev/test/not) active_hours içinde N dakikada bir; 0 = check_hours'a uy.
    # 16 Ara, Deniz: ödev bildirimi 3 saate kadar geç geliyordu (check_hours sadece OBS'de kaldı).
    learn_minutes: int = 15
    # Hatırlatma ve OBS "canlı tut" isteklerinin çalıştığı saatler
    active_hours: str = "8-23"
    keepalive_minutes: int = 10
    # Devamsızlık, sınırın bu oranına ulaşınca uyar
    absence_warn_ratio: float = 0.8
    # Ders başına gerçek devamsızlık sınırları (saat): {"MBP 205": [teorik, uygulama], "ING 101": "yok"}.
    # Burada olmayan derslerde OBS'nin kendi hesapladığı sınır kullanılır.
    absence_limits: dict = field(default_factory=dict)
    # Deniz'in ders takma adları: sesli cevaplarda kod yerine bunlar söylenir. {"MBP 205": "Java"}
    course_names: dict = field(default_factory=dict)
    # "Ödevlerim ne durumda" PC'deki HUD'dan sorulunca ödev sayfalarını tarayıcıda da aç
    open_homework_on_pc: bool = True


@dataclass
class VoiceConfig:
    # faster-whisper modeli. large-v3-turbo: RTX 5060'ta ~1,6 GB VRAM, Türkçe'de iyi ve hızlı.
    stt_model: str = "large-v3-turbo"
    stt_device: str = "auto"  # "auto" (cuda, olmazsa cpu) | "cuda" | "cpu"
    # Ekran kartındaki hesap türü: "float16" | "int8_float16" (~1 GB az yer). Ölçüm: docs/bellek-olcum.md
    stt_compute: str = "float16"
    # "elevenlabs" (anahtar yoksa/kota dolunca/hata verince edge'e düşer) | "edge" (yedeği zorla)
    tts_engine: str = "elevenlabs"
    elevenlabs_voice_id: str = "j82ax9yhzfYwq9lDvRWL"
    # eleven_flash_v2_5: karakter başı 0,5 kredi, hızlı. eleven_multilingual_v2: 1 kredi, daha doğal.
    elevenlabs_model: str = "eleven_flash_v2_5"
    elevenlabs_speed: float = 1.0
    # Aylık kredinin bu oranına gelince yedek sese geç (brief §6)
    quota_switch_ratio: float = 0.9
    edge_voice: str = "tr-TR-AhmetNeural"
    edge_rate: str = "+0%"
    # Teşhis: gelen SON ses kaydını %LOCALAPPDATA%\Jarvis\debug altında tutar. Normalde kapalı (ses saklanmaz).
    debug_keep_audio: bool = False
    # Bu kadar dakika ses işi olmazsa Whisper ekran kartından iner (~2 GB boşalır), konuşmaya başlayınca ~1,6 sn'de geri yüklenir. 0 = hiç inmesin.
    stt_bosalt_dakika: int = 10


@dataclass
class BriefingConfig:
    # Sabah özeti bildirimi (brief §5.3). Boş = kapalı.
    morning_time: str = "08:00"
    # PC sabah kapalıysa o günün özeti ilk açılışta, en geç bu saatte gönderilir. Boş = özet saatinden 3 saat sonrasına kadar.
    catch_up_until: str = "18:00"
    # Telefon takvimi bu saatlerde (ve sabah özetinden 10 dk önce) sessiz FCM isteğiyle tazelenir.
    calendar_sync_hours: str = "9-22/3"
    # PC'de oturum açılınca HUD penceresini aç ve sesli açılış özeti ver.
    hud_on_login: bool = True
    # Günaydın/sabah/açılış özetinin arkasında çalan müzik (mp3). Boş = LOCAL_DIR/music/gunaydin.mp3.
    # Dosya yoksa özet müziksiz okunur.
    music_file: str = ""

    def music_path(self) -> Path:
        """Ayarlı dosya; yoksa music klasöründeki ses dosyası (adı önemli değil: Windows gizli uzantı
        yüzünden "gunaydin.mp3.MP3" gibi adlar oluşabiliyor). Önce adı "gunaydin" ile başlayan."""
        if self.music_file:
            return Path(self.music_file)
        folder = LOCAL_DIR / "music"
        exts = (".mp3", ".m4a", ".ogg", ".wav")
        files = sorted(p for p in folder.glob("*") if p.is_file() and p.suffix.lower() in exts) if folder.is_dir() else []
        files.sort(key=lambda p: not p.name.lower().startswith("gunaydin"))
        return files[0] if files else folder / "gunaydin.mp3"


@dataclass
class PcConfig:
    # Kilitle/uyut bu kadar saniye sonra yapılır (cevap önce seslendirilsin).
    power_delay_seconds: int = 8
    # Kapat/yeniden başlat için Windows sayacı; bu sürede "iptal" denebilir.
    shutdown_delay_seconds: int = 30
    # Onay sorulacak güç işlemleri ("Emin misin?"): kilitle | uyut | kapat | yeniden_baslat
    confirm: list = field(default_factory=lambda: ["kapat", "yeniden_baslat"])
    # Control Center profili tepsi menüsünden değiştirilsin mi (modların "profile" adımı)
    control_center: bool = True
    # Hava durumu konumu (Open-Meteo, ücretsiz/anahtarsız; sadece koordinat gider)
    weather_city: str = "İzmir"
    weather_lat: float = 38.42
    weather_lon: float = 27.14


@dataclass
class SpotifyConfig:
    # Spotify masaüstü uygulaması arayüzden yönetilir (API yok). Liste takma adları: {"chill": "Chill Guy"}
    aliases: dict = field(default_factory=dict)


def _default_yt_accounts() -> dict:
    return {
        "secim_sende": {"name": "Seçim Sende", "votes": True},
        "nedenmis": {"name": "Nedenmiş", "votes": False},
    }


@dataclass
class YouTubeConfig:
    # Hesaplar: {kısa_ad: {name, votes}}. votes = seçimli hikâye kanalı (son videonun A/B oyu sayılır).
    # Bir hesap ancak `python -m jarvis.youtube_cli giris <kısa_ad>` ile bağlanınca kullanılır.
    accounts: dict = field(default_factory=_default_yt_accounts)
    # false = hiç kontrol yok, özette video satırı yok (16 Ara: Deniz video işine ara verdi)
    enabled: bool = True
    # İstatistik + yorum kontrol saatleri (kota: kontrol başına hesap başına ~5 birim; günlük 10.000)
    check_hours: str = "7,12,17,21"
    # OAuth istemci dosyası (Google Cloud → Kimlik bilgileri → "Masaüstü uygulaması" JSON'u).
    # Boş = SECRETS_DIR/youtube-client.json
    client_file: str = ""
    # Oy sayımında en çok bakılacak yorum sayısı (100'lük sayfalar, sayfa başı 1 kota birimi)
    max_comments: int = 500

    def client_path(self) -> Path:
        return Path(self.client_file) if self.client_file else SECRETS_DIR / "youtube-client.json"


@dataclass
class TikTokConfig:
    # Hesaplar: YouTube'la aynı kısa adlar ({kısa_ad: {name, votes}}). Boş = [youtube.accounts].
    # Bir hesap ancak `python -m jarvis.tiktok_cli giris <kısa_ad>` ile giriş yapılınca kullanılır.
    accounts: dict = field(default_factory=dict)
    # false = hiç kontrol yok (tarayıcı açılmaz), özette TikTok satırı yok
    enabled: bool = True
    # Kontrol saatleri (dakika 50). Bot tespiti riski: günde birkaç kez, yavaş.
    check_hours: str = "7,17"
    # Sistem tarayıcısı (indirme yok): "chrome" | "msedge"
    channel: str = "chrome"
    # Zamanlanmış okumada pencere görünmesin (yeni headless). TikTok engellerse false yap.
    headless: bool = True
    # Oy sayımında en çok okunacak yorum
    max_comments: int = 300


@dataclass
class ProductionConfig:
    # Video hattı V4: onaylanan konu / kazanan oy → SecimliTiktok'ta kısıtlı `claude -p` ile bölüm üretimi.
    # Kapalıyken onay ve oylar birikir, hiçbir şey üretilmez (Deniz ilk gerçek denemeyi onaylayınca açılır).
    enabled: bool = False
    repo: str = r"C:\GitHub\SecimliTiktok"
    model: str = "sonnet"
    effort: str = "medium"
    # Bir üretimin en uzun süresi (yazma + TTS + render + kare kontrolü) ve en çok tur
    timeout_minutes: int = 75
    max_turns: int = 150
    # Sıradaki işe bakma saatleri (dakika 50); günde hesap başına en çok 1 video
    check_hours: str = "9-22"
    daily_per_account: int = 1


@dataclass
class PublishConfig:
    # Video hattı V5: üretim bitince otomatik paylaşım (Deniz'in kararı, brief §2.3 bu akış için kalktı).
    # Kapalıyken üretilen video klasörde kalır; elle: `python -m jarvis.modules.publish ...`.
    enabled: bool = False
    # Üretim bitince "N dk sonra paylaşılacak · İptal" bildirimi, iptal edilmezse yükleme
    delay_minutes: int = 15
    platforms: list = field(default_factory=lambda: ["youtube", "tiktok"])
    # YouTube "değiştirilmiş/yapay içerik" beyanı (status.containsSyntheticMedia); sesler yapay zekâ
    youtube_synthetic: bool = True
    # TikTok yükleme penceresi görünsün mü (bot tespiti görünür pencerede daha az); kapak yüklemeyi dene
    tiktok_headless: bool = False
    tiktok_cover: bool = True
    # İlk yorum (yazılır + sabitlenir). {next} = sonraki bölüm numarası
    comment_story: str = "A mı B mi? Kazanan seçenekle {next}. bölüm geliyor 👇"
    comment_neden: str = "Sıradaki soruyu yorumlara yaz 👇"


@dataclass
class AgentConfig:
    # Bilgisayar ajanı (kuyruk 6b): ekran → Gemini (ücretsiz AI Studio anahtarı) → fare/klavye.
    enabled: bool = True
    # Sırayla denenir (yoğunluk/kota olursa sıradaki). Ücretsiz kota model başına.
    models: list = field(default_factory=lambda: ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"])
    max_steps: int = 20
    # Riskli adım onayı (PC şeridi + telefon + sesli evet/hayır); cevap gelmezse yapılmaz
    confirm_timeout: int = 120
    # Gemini'ye giden ekran görüntüsünün genişliği (px)
    max_width: int = 1280
    step_delay: float = 0.8
    # Bankalar ve şifre pencereleri dışında gizli sayılacaklar (başlık, adres ya da program adında geçen kelime)
    private_words: list = field(default_factory=list)


@dataclass
class BekciConfig:
    otomatik_uyari: bool = False


@dataclass
class Config:
    bekci: BekciConfig = field(default_factory=BekciConfig)
    agent: AgentConfig = field(default_factory=AgentConfig)
    production: ProductionConfig = field(default_factory=ProductionConfig)
    publish: PublishConfig = field(default_factory=PublishConfig)
    youtube: YouTubeConfig = field(default_factory=YouTubeConfig)
    tiktok: TikTokConfig = field(default_factory=TikTokConfig)
    pc: PcConfig = field(default_factory=PcConfig)
    spotify: SpotifyConfig = field(default_factory=SpotifyConfig)
    # Modlar: {"oyun": {"say": "...", "steps": [{"profile": "performance"}, {"app": "steam", "monitor": "ana"}]}}
    modes: dict = field(default_factory=dict)
    voice: VoiceConfig = field(default_factory=VoiceConfig)
    server: ServerConfig = field(default_factory=ServerConfig)
    brain: BrainConfig = field(default_factory=BrainConfig)
    notify: NotifyConfig = field(default_factory=NotifyConfig)
    school: SchoolConfig = field(default_factory=SchoolConfig)
    briefing: BriefingConfig = field(default_factory=BriefingConfig)


log = logging.getLogger("jarvis.config")
_SECTIONS = {"bekci": BekciConfig, "server": ServerConfig, "brain": BrainConfig, "notify": NotifyConfig, "school": SchoolConfig,
             "voice": VoiceConfig, "briefing": BriefingConfig, "pc": PcConfig,
             "spotify": SpotifyConfig, "youtube": YouTubeConfig, "tiktok": TikTokConfig,
             "production": ProductionConfig, "publish": PublishConfig, "agent": AgentConfig}
# Ayar okunamazsa bunlar açık kalmasın: dışarıya bir şey yapan ya da fareyi alan parçalar
_OFF_WHEN_BROKEN = ("production", "publish", "youtube", "tiktok", "agent")
LAST_GOOD = DATA_DIR / "config.last-good.toml"
_cache: dict[Path, tuple[tuple, Config]] = {}
_cache_lock = threading.Lock()
_warned: set[str] = set()


def _warn_once(msg: str) -> None:
    if msg not in _warned:
        _warned.add(msg)
        log.error("%s", msg)


def _build(raw: dict) -> Config:
    if os.environ.get("JARVIS_NO_SCHEDULER") == "1":
        # Test ortamı: yerel config'te açık olsa da gerçek üretim (claude -p) ve paylaşım ASLA başlamasın
        # (14 Kas: test_router onayı gerçek bir üretimi tetikledi). Testler kendi sahte cfg'lerini verir.
        for sec in ("production", "publish", "agent"):
            raw[sec] = {**(raw.get(sec) or {}), "enabled": False}
    parts = {}
    for name, cls in _SECTIONS.items():
        values = raw.get(name) or {}
        if not isinstance(values, dict):
            _warn_once(f"config.toml: [{name}] bölüm olmalı; varsayılanlar kullanılıyor.")
            values = {}
        known = {f.name for f in fields(cls)}
        for k in values.keys() - known:  # yanlış yazılmış ayar servisi çökertmesin
            _warn_once(f"config.toml: [{name}] {k} diye bir ayar yok, yok sayıldı.")
        parts[name] = cls(**{k: v for k, v in values.items() if k in known})
    return Config(modes=raw.get("modes") or {}, **parts)


def _read(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8-sig"))  # Not Defteri BOM ekleyebilir


def load_config(path: Path = CONFIG_PATH) -> Config:
    """Ayarlar. Dosya değişmedikçe bellekten gelir (her komutta 5-10 kez çağrılıyor). Dosya bozuksa (yarım kayıt,
    yazım hatası) servis çökmez: son okunabilen ayarlar kullanılır, o da yoksa güvenli varsayılanlar."""
    try:
        st = path.stat()
    except OSError:
        return _build({})
    stamp = (st.st_mtime_ns, st.st_size, os.environ.get("JARVIS_NO_SCHEDULER"))
    with _cache_lock:
        hit = _cache.get(path)
        if hit and hit[0] == stamp:
            return copy.deepcopy(hit[1])  # çağıran (testler) değiştirirse ortak kopya bozulmasın
        try:
            cfg = _build(_read(path))
        except (OSError, ValueError, TypeError) as e:  # TOMLDecodeError ve UnicodeDecodeError da ValueError
            _warn_once(f"config.toml okunamadı, son çalışan ayarlar kullanılıyor: {e}")
            if hit:
                cfg = hit[1]
            else:
                try:
                    raw = _read(LAST_GOOD) if path == CONFIG_PATH else {}
                except (OSError, ValueError):
                    raw = {}
                if not raw:
                    raw = {sec: {"enabled": False} for sec in _OFF_WHEN_BROKEN}
                cfg = _build(raw)
        else:
            if path == CONFIG_PATH and not os.environ.get("JARVIS_NO_SCHEDULER"):
                _keep_good(path)
        _cache[path] = (stamp, cfg)
        return copy.deepcopy(cfg)


def _keep_good(path: Path) -> None:
    """Çalışan ayarların kopyası (veri klasöründe, git dışında): açılışta dosya bozuksa buradan devam edilir."""
    try:
        data = path.read_bytes()
        if not LAST_GOOD.is_file() or LAST_GOOD.read_bytes() != data:
            LAST_GOOD.parent.mkdir(parents=True, exist_ok=True)
            LAST_GOOD.write_bytes(data)
    except OSError as e:
        log.warning("Ayar kopyası saklanamadı: %s", e)
