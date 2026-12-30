# Jarvis — Claude Code notları

Plan: [brief.md](brief.md). Kurulum ve doğrulamalar: [docs/kurulum.md](docs/kurulum.md).
**Hedef senaryo (1.0/2.0) ve sıralama:** [docs/yol-haritasi.md](docs/yol-haritasi.md): planlamayı buna göre yap.
Deniz'le **Türkçe** konuş.

## İki hesap arası devir (16 Ara)
Deniz'in iki Claude hesabı var. **"devir" / "devral" / "devir, devam et"** denirse: [docs/devir.md](docs/devir.md)
"Devralan oturum" adımlarını uygula (durum notu + git durumu + gerekirse `scripts/son-oturum.py` ile önceki oturumun
son mesajları) ve kaldığı yerden devam et. Çalışırken o dosyanın **"Şu anki durum"** bölümünü her anlamlı adımda
güncel tut (limit habersiz biter). Hafızadaki kurallar (gece ışık/ses testi yok; PowerShell aracı da sandbox,
LOCALAPPDATA/Masaüstü'ne yazma Terminal panelinden) bu dosyada da geçerli sayılır.

## Model kuralı (14 Kas, Deniz: yanlışlıkla Fable'la çalışıp limiti bitirdi)
- Her oturumda **hangi modelle çalıştığını bil** (sistem isteminde yazar) ve ilk cevabında bir satırla söyle.
- **Fable ise:** prompt gelince HİÇBİR araç çağırmadan dur ve sadece sor: "Fable ile çalışıyorum (pahalı,
  haftalık payın yarısı). Fable ile devam edeyim mi, yoksa `/model` ile Opus'a mı geçersin?" Deniz açıkça
  "Fable ile devam" demeden iş yapma. Onay o sohbet için geçerli.

## Çalışma şekli
- **"Devam":** Deniz sadece "devam" derse docs/yol-haritasi.md "İş kuyruğu"ndaki sıradaki ⏳ adıma başla
  (her adım yeni sohbette). Adım bitince test için dur; geçince kuyrukta ✅ yap.
- brief.md §9'daki aşamaları sırayla yap. Her aşamanın sonunda kabul kriterlerini kendin doğrula,
  sonra **Deniz test etsin diye dur**. Test geçince sormadan commit + push yap (23 Ara, Deniz).
- Durum: güncel iş ve bekleyenler [docs/devir.md](docs/devir.md) "Şu anki durum"da, adım sırası
  [docs/yol-haritasi.md](docs/yol-haritasi.md) "İş kuyruğu"nda, Deniz'in yapacağı testler `docs/test-listesi.md`'de.
  Video hattı (YouTube, TikTok, üretim, paylaşım) yazılı ama kapalı: Deniz 16 Ara'da TikTok/YouTube'dan şimdilik çekildi,
  yerel config'te `[production]`, `[publish]`, `[youtube]`, `[tiktok]` `enabled = false`. Video hattını önerme, test listesine koyma.
  GPU: RTX 5060 Laptop 8 GB.
- Telefonda ses `Player.kt`'de `USAGE_MEDIA` + ses odağı ile çalışıyor (`USAGE_ASSISTANT` sessizdi).
  PC mikrofonu (Realtek dizisi) kısık: tarayıcı gürültü bastırma kapalı, kazanç + güven eşiği
  (`stt.MIN_AVG_LOGPROB`, emin değilse "Tam anlayamadım"). Teşhis için `[voice] debug_keep_audio = true`
  son PC kaydını `%LOCALAPPDATA%\Jarvis\debug`'a yazar.

## HUD ve yönlendirici notları
**HUD görünümü:** referans [docs/tasarim/hud-referans.webp](docs/tasarim/hud-referans.webp) (Gemini üretimi: resim olarak
kullanılmaz, kodla çizilir). Tarayıcı mikrofonu (`getUserMedia`) sadece güvenli bağlamda çalışır; `http://100.x` güvenli
sayılmaz, bu yüzden PC'de HUD `127.0.0.1`'den açılır.

**Yönlendirici:** Claude limiti dolunca serbest sorular susar, basit komutlar çalışır. Claude'a giden soruları log'dan bakıp
tekrar edenleri `router/intents.py`'de yerel cevaba çevir. Kalıplar dar kalsın (yanlış eşleşme, Claude'a gitmemekten kötü).

**Deniz'in hazırlıkları (13 Kas, yapıldı):** telefonda Tailscale "Her zaman açık VPN" + pil "Kısıtlanmamış";
eski Firebase anahtarı silindi; kullanılmayan setup-token'lar iptal edildi.
**ElevenLabs (Aşama 3 için):** ses seçildi, `voice_id = "j82ax9yhzfYwq9lDvRWL"` (gizli değil, config'e girer).
Kota 39.088 kredi/ay (13 Kas: 2.937 kullanılmış); kalan kredi API'den okunur, sabit yazılmaz. API anahtarı
keyring'de (`elevenlabs_api_key`, 13 Kas'ta girildi).

## Güvenlik (brief §8'e ek, deneyerek öğrenildi)
- Gizli bilgiyi (şifre, token) sohbette, ekran görüntüsünde, dosyada, log'da isteme. Deniz
  **Windows Terminal**'de girer: `uv run --no-sync python -m jarvis.setup_credentials <anahtar> --pano`
  (değeri kopyalar, **yapıştırmaz**; araç panodan alıp keyring'e yazar ve panoyu temizler).
  Komut satırına yapıştırılan değer PowerShell geçmişine düşer. Eski konsol (conhost)
  penceresinde kopyala/yapıştır güvenilir değil.
- Sistem/güvenlik ayarlarını (güvenlik duvarı, WoL, Hızlı Başlatma, BIOS) Claude değiştirmez:
  tam komutu hazırla, Deniz **yönetici Terminal**'de çalıştırır. Yeni bir port açılacaksa yeni kural
  gerekir; mevcut kural sadece 8765 / Tailscale arayüzü / 100.64.0.0/10.

## PC servisi (`server/`, Python 3.12, uv)
- `uv run jarvis-server` → Tailscale IP'si + 127.0.0.1 dinler, 0.0.0.0 değil (PC: 100.119.168.10:8765,
  telefon S24 FE: 100.101.51.1). `--host 127.0.0.1` yerel test için.
- **Otomatik başlatma:** Görev Zamanlayıcı görevi "Jarvis" → pencere-siz `jarvis-service.exe`
  (`jarvis/service.py`, gözetmen: sunucuyu alt süreç olarak başlatır, çökünce yeniden başlatır).
  Yönetim: `scripts\jarvis-servis.ps1 kur|kaldir|baslat|durdur|durum|log` (kur/kaldir yönetici ister).
  Log: `%LOCALAPPDATA%\Jarvis\logs\service.log`. Kod değişince: `durdur` + `baslat` (reload yok).
  `baslat` görev kuruluysa `Start-ScheduledTask` kullanır: `Start-Process`'le başlayan servis Claude oturumunun alt
  süreci oluyor, oturum kapanınca ölüyordu (16 Ara, hesap değişiminde Jarvis kapandı).
- Uzun süre çalışacak diğer süreçleri **Terminal panelinde** başlat; Bash arka plan işi
  Claude Code oturumu yeniden başlayınca ölüyor.
- `server/config.toml` git'e girmez; `[brain] model = "sonnet"` (16 Ara, Deniz: Opus yerine hız için; ilk ölçüm 3,6–5,5 sn).
- Servis çalışırken `uv sync` başarısız olur (exe kilitli): önce `scripts\jarvis-servis.ps1 durdur`. Çıplak `uv run` da eşitlemeye kalkabilir: `uv run --no-sync` kullan.
- venv'deki `python.exe`/`pythonw.exe` de uv başlatıcısıdır (asıl yorumlayıcıyı alt süreç olarak açar);
  uv başlatıcısının Job'u torunları kapsamaz, o yüzden gözetmen kendi Job nesnesini kurar.
- Veritabanı `server/data/jarvis.db`. Testlerde `JARVIS_DATA_DIR` ile geçici klasör kullan.
- Kimlik: telefon `uv run jarvis-pair` koduyla eşleşir, `Authorization: Bearer` token'ı alır
  (PC sadece SHA-256 özetini tutar). Açık uç noktalar: `/`, `/health`, `/apk`, `/api/pair`.
- Niyet yönlendirici (`jarvis/router/intents.py`): kalıpları dar tut; Türkçe için `tr_lower`
  (I→ı, İ→i). **Bekleyen soru** (`router/pending.py`, 16 Ara): güç onayı ve Claude'un ekran görevi tek, 60 sn'lik soru;
  cevap ("evet"/"iptal") dışında HER cümle onu düşürür (eskiden "kapat" → "saat kaç" → "evet" PC'yi kapatıyordu).
  **Varyantlar (16 Ara):** cümle hiçbir kalıba uymazsa `_variants` sadeleştirir (kibar biçim "açar mısın"→"aç", "bi tık"→"biraz",
  yazıyla sayı→rakam, "yarım saat"/"1,5 saat"→dakika) ve yeniden dener; ", sonra" birleşik komut parçalara bölünür
  (hepsi eşleşirse). Çıplak "sesi …" = Spotify'ın kendi sesi (25 Ara). "Spotify'ı aç" uygulamayı açar.
  Cümle deneme betiği: `scripts/olcum/run_corpus.py`.
  `_original` istek başına `ContextVar`. "ekranı kapat" = monitörü kapat (`pc.monitor_off`), PC'yi değil.
  Henüz yapılmamış modüller "Aşama X'te geliyor" der, Claude'a gitmez. Claude'a giden
  soruları görmek için `message` tablosunda `source='claude'` satırlarının önceki kullanıcı mesajına bak.
  "Ödevlerim ne durumda" PC HUD'undan sorulursa ödev sayfaları tarayıcıda açılır (`RouterReply.urls`).
- **Claude selamı** (`brain/warmup.py`): `[brain] warmup_time` (varsayılan 07:30, yerelde 09:30) haiku'ya "selam" → 5 saatlik
  pencere erken başlar; PC geç açılırsa 3 saate kadar açılışta telafi. Özet "limit HH:MM civarı yenilenecek" der.
- Bildirim: `uv run jarvis-notify ...`; kanallar okul/takvim/sosyal/sistem (Android'dekiyle aynı).
- Git Bash'te `curl -d` Türkçe karakterleri bozar; JSON'u UTF-8 dosyadan `--data-binary @dosya` gönder.
  Uzun heredoc'lu bash betikleri tırnak hatası verebiliyor; dosyaları Write aracıyla yaz.

## Ses (`jarvis/voice/stt.py`, `tts.py`)
- STT: faster-whisper `large-v3-turbo`, **CUDA çalışıyor** (RTX 5060; 9 sn ses ≈ 0,6 sn). Model
  `%LOCALAPPDATA%\Jarvis\models`'ta, sunucu açılırken ısıtılır. Sabitlemeler: `av<17` (PyAV 19 uyumsuz),
  `nvidia-cublas-cu12<=12.9.2.10` (sonrakinin Windows tekerleği yok). CUDA DLL'leri pip tekerleklerinden.
- TTS: ElevenLabs (`eleven_flash_v2_5`) → edge-tts (`tr-TR-AhmetNeural`). Piper ertelendi. Önbellek
  `%LOCALAPPDATA%\Jarvis\tts_cache`. `[voice] tts_engine = "edge"` yedeği zorlar.
- **Konuşma metni** (`voice/speech_text.py`, TTS'e girmeden önce): ders kodu/uzun ad → Deniz'in takma
  adı (`[school.course_names]`, ör. MBP 205 → Java; Deniz kodları sesli duymak istemiyor), saat "11:30" →
  "on bir otuz". Ekran metni değişmez. Saatten sonra ek yazma ("11:30'da" yerine "saat 11:30 civarı").
- **Günaydın müziği:** `gunaydin`/`ozet_morning`/`ozet_startup` cevaplarının altında kısık, döngüde müzik
  (HUD + `Player.startMusic`). Dosya: `%LOCALAPPDATA%\Jarvis\music\gunaydin.mp3` (`GET /api/music/briefing`, yoksa müziksiz).
- Uç noktalar: `POST /api/voice` (ham ses gövdesi → `heard` + cevap), `GET /api/tts/{mesaj_id}`
  (mp3, `X-Jarvis-TTS` başlığı motoru söyler), `GET /api/voice/status`.
- Uç nokta testi için telefon token'ı gerekmez: `app.dependency_overrides[require_device]` + geçici
  `JARVIS_DATA_DIR` ile 127.0.0.1'de ayrı sunucu aç.
- Android: bas-konuş `voice/Recorder.kt` (m4a 16 kHz), çalma `voice/Player.kt`. PC kapalıyken
  Android STT/TTS henüz yok (Aşama 8).
- **HUD:** `hud/index.html` tek kaynak (Canvas). PC: `/hud` sadece 127.0.0.1'den (servis Tailscale IP'si +
  127.0.0.1 dinler), sayfaya `auth.LOCAL_TOKEN` gömülür (yalnız loopback'te geçerli, Host başlığı kontrollü);
  mikrofon/ses tarayıcıda (BOŞLUK bas-konuş, webm/opus). Açmak: `scripts\jarvis-servis.ps1 hud`.
  Telefon: Gradle `assets.srcDir("../../hud")` ile gömülü, `ui/HudScreen.kt` WebView'e
  `hud.setState/setLevel/setCaption` yollar; konuşma seviyesi `/api/tts/{id}/envelope` (30 fps).
  Görsel kontrol: Browser panelinde `http://127.0.0.1:8765/hud#demo`.
- **Hız (16 Ara, test raporu §4 adım 2):** log `jarvis.timing` (yönlendirici/Claude/TTS ms). Dolgu sesi: HUD cevabı
  1 sn'de alamazsa `GET /api/tts/phrase/{0-2}` (`app.FILLERS`, önbellekli) çalar, cevap dolgu bitince okunur. TTS kilidi
  metin başına (`tts._text_lock`). HUD: `play()` reddinde takılmaz, dinleme hatası ipucu satırında görünür, en yüksek
  düzeyi zayıf parçalar Whisper'a gitmez. Telefon da çalar (`MainViewModel.startFiller`).

## claude -p köprüsü (`jarvis/brain/claude_bridge.py`)
- Abonelik token'ı keyring'de (`claude_oauth_token`, `claude setup-token`, 1 yıl), alt sürece
  `CLAUDE_CODE_OAUTH_TOKEN` olarak verilir. ANTHROPIC_* değişkenleri alt sürece geçirilmez.
- **İki hesap (16 Ara):** `claude_oauth_token_2` = Deniz'in ikinci hesabı. Limit (429/quota) ya da giriş hatasında köprü
  öbür token'la dener, çalışan hesapta kalır (`TOKEN_KEYS`, `_active_key`, log "Claude hesabı değişti"). Token'ı Deniz
  alır: o hesapla `claude setup-token` → `uv run --no-sync python -m jarvis.setup_credentials claude_oauth_token_2 --pano`.
  Test: `tests/test_brain_accounts.py`.
- **Kalıcı süreç (16 Ara):** `[brain] persistent = true` (varsayılan) → `_Live`: hesap (token) başına sürekli açık
  `claude -p --input-format stream-json --output-format stream-json`; cevap "result" olayı. Oturum/argüman/token
  değişince yenisi açılır, zaman aşımında ve giriş hatasında atılır, ölürse tek seferlik çağrıya düşer. Açılışta
  ön ısıtılır (`app._brain_prewarm`). Ölçüm: Sonnet tek seferlik 3,1–5,6 sn → kalıcı 2,0–3,0 sn.
  Test: `tests/test_brain_live.py` (sahte claude: `tests/fake_claude_stream.py`). Görev Yöneticisi'nde başka
  stream-json claude süreçleri de görünür: onlar Claude Code masaüstü oturumları.
- **Oturum sınırı (16 Ara):** 30 dk sessizlik ya da 20 tur → yeni Claude oturumu (`app._brain_session`, KV
  `brain_session_meta`); geçmiş büyüyüp yavaşlamasın. Test: `tests/test_brain_session.py`.
- `claude.exe` doğrudan çağrılır (`.cmd` yok), komut stdin'den gider. `--bare` **kullanılmaz**
  (abonelik girişini okumaz). Yerleşik araçlar kapalı (`--tools ""`), `--strict-mcp-config`.
- Çalışma klasörü repo **dışında** (`%LOCALAPPDATA%\Jarvis\brain_workspace`): Claude üst
  klasörlerdeki CLAUDE.md'leri de okur, bu dosya beyne sızmamalı.
- Hesap **Pro**: kota dar. Basit komutlar yönlendiricide kalmalı (brief §2.4).

## Takvim + özet (`jarvis/modules/calendar.py`, `briefing.py`; Aşama 4)
- Telefon (`data/CalendarSync.kt`) TÜM takvimleri `CalendarContract.Instances` ile okur (dün → +15 gün,
  iptal/reddedilen hariç) ve `POST /api/calendar/sync`'e yollar; PC KV'de `calendar_snapshot` tutar.
  Senkron: uygulama açılınca/öne gelince (5 dk'da bir) + PC'nin sessiz FCM'i (`send_data` →
  `{"action":"calendar_sync"}`, `[briefing] calendar_sync_hours` ve sabah özetinden 10 dk önce).
  Tüm gün etkinlikler UTC gece yarısında gelir (`calendar._from_phone`).
- Sabah özeti: `[briefing] morning_time` → FCM "takvim" kanalı, `data={action: briefing, message_id}`;
  dokununca telefon HUD'a geçip mesajı sesli okur. Günde bir kez (`briefing_sent`).
  Okul olayları `school_events` KV'sinde zaman damgalı (son 24 saat özetteki "yeni not" için).
- Açılış: Görev Zamanlayıcı `jarvis-service.exe --login` → sunucu hazır olunca Edge `--app=/hud#greet`
  (ayrı profil `%LOCALAPPDATA%\Jarvis\hud_profile`: Edge arka planda açıkken bayraklar yok sayılıyor;
  `--autoplay-policy=no-user-gesture-required`; Job'dan `CREATE_BREAKAWAY_FROM_JOB` ile çıkar).
  Test: `scripts\jarvis-servis.ps1 acilis`. `uv run jarvis-school ozet | sabah-ozeti | takvim-iste`.
  **8 Ara (Deniz): yerel config.toml `[briefing] hud_on_login = false`** → PC açılınca hiçbir şey olmaz (HUD, sesli özet,
  Control Center Entertainment geçişi yok; geçiş HUD'un `/api/briefing` startup çağrısına bağlı). Sabah FCM özeti telefonda sürer.

## PC kontrolü (`jarvis/modules/pc.py`, `spotify.py`, `control_center.py`; Aşama 5)
- **Güç:** kilitle/uyut ~8 sn gecikmeli (cevap önce okunsun), kapat/yeniden başlat onaylı (`pc_pending` KV,
  60 sn) + `shutdown /t 30` ("iptal" → `shutdown /a`). Uyku: `SetSuspendState(0,0,0)` (S3; rundll32 yolu hazırda bekletir).
- **WoL:** kart ayarları açık (S3 + S5). `/api/status` → `wol {mac, broadcast}`; telefon saklar, PC'ye
  ulaşamayınca "PC'yi uyandır" şeridi (`data/WakeOnLan.kt`, soket Wi-Fi ağına bağlanır; sadece evde).
  Kapalıdan uyanma için Hızlı Başlatma + BIOS Deniz'de (docs/kurulum.md).
- **Control Center profili:** API yok, FnKey.exe kodu gizlenmiş (EC'ye doğrudan yazma denenmedi, riskli).
  `scripts/control-center-profil.ps1` tepsi menüsünü tıklar; menü kendi çizildiği için UIA öğesi yok, satırlar
  menü yüksekliğine oranla, seçili profil onay işareti pikselinden okunur. Betik **ASCII kalmalı** (PS 5.1
  BOM'suz UTF-8'i yanlış okur) ve PowerShell değişken adları büyük/küçük harf ayırmaz (`$ICON` = `$icon`).
  Oturum kilitliyken çalışmaz.
- **Pencere yerleştirme:** `pc.monitors()` (birincil = "ana", diğeri = "yan"), iş parçacığı DPI farkında
  yapılır. Tarayıcı monitöre gidecekse `--new-window` ile YENİ pencere açılır (mevcut pencere taşınmaz).
- **Modlar:** `pc.DEFAULT_MODES` + `config.toml [modes.<ad>]`. "iyi geceler" → Quiet, "günaydın" ve oturum
  açılışı (`/api/briefing` startup, 25 sn sonra) → Entertainment, "oyun modu".
- **Spotify:** API YOK (Deniz istemedi). `scripts/spotify-ui.ps1` UIA Invoke ile düğmelere basar ("Çal: <liste>",
  Çal/Duraklat/Sonraki/Önceki). Kitaplık sanal liste: ekranda olmayan satır ağaçta yok → kitaplık filtre
  kutusuna ValuePattern ile yazılır. Görülen adlar KV `spotify_known`. Sadece PC'de çalar.
- **Işık:** `scripts/smartthings-isik.ps1` (SmartThings uygulaması, "Işıklar" özet penceresi, DimmerSlider'a
  orana göre tıklama + okunan değerle düzeltme; ışık kapalıysa önce ActionButton Invoke). Azaltma ve kapalıdan
  açma çalışıyor; artırmada tıklama her zaman tutmuyordu → 16 Ara: önce tutamaç sürüklenir, sonra tıklamayla düzeltilir.
  Okunan seviye hedeften >4 farklıysa `set_level` False, Jarvis gerçek seviyeyi söyler (`smartthings.last_level`).
- **"Güzin yazdı" uyarısı (Güzin acil) 23 Ara'da Deniz'in isteğiyle kaldırıldı** (PC + telefon, APK 0.5.6). Geri ekleme/önerme. `modules/pc_voice.py`
  = PC hoparlöründen söyleme + kilit durumu. `/api/watch/message` boş cevabı sadece APK ≤0.5.5 içindir; telefon 0.5.6 olunca sil.
- **PowerShell betikleri:** değişken adları büyük/küçük harf ayırmaz (`$C` = `$c`); iki kez bu yüzden bozuldu.
- **Testler:** `uv run python tests/test_router.py` (kalıplar, yan etkiler sahte) ve `tests/test_maintenance.py`
  (yedek, okul hata bildirimi). Yeni kalıp eklerken test_router'a satır ekle. Ses/ışık gece denenmez.
- **Bakım:** veritabanı yedeği `data/backups/jarvis-<tarih>.db` (son 7, `storage/backup.py`, 6 saatte bir bakılır);
  OBS kontrolü üst üste 3, IEULearn 8 kez başarısızsa tek "sistem" bildirimi, düzelince "yine çalışıyor" (`school.checked`).
- **Neden? konu adayları** (`modules/topics.py`, V3'ün ilk parçası): YouTube/Google otomatik tamamlama
  (`suggestqueries`, ücretsiz) + konu tohumları → şarkı/kişisel/sağlık ve yapılmış bölümler (SecimliTiktok
  `episodes/neden-*.json`) elenir → `Masaüstü\Jarvis\konular-<tarih>.md`. Claude çağrılmaz. Sesle: "neden konuları".
  Masaüstü OneDrive'a yönlenmiş (`User Shell Folders`); Bash ve PowerShell araçları oraya yazamaz, Terminal panelinden çalıştır.
  **Onay (V3):** "neden konuları" okunan listeyi KV `topics_shown`'a yazar (24 saat geçerli); "üçüncüyü yap",
  "2 ve 5'i seç" → KV `topics_approved` (status bekliyor/uretimde/bitti; V4 buradan alacak). Sadece sıra sayısı ve
  rakam ("onu yap" Claude'a gider). Onaylananlar sonraki listelerden elenir. Testlerde `topics.desktop` geçici klasöre.
  **Geri bildirim (14 Kas):** KV `topics_rejected` (bir daha önerilmez, benzerleri de) ve `topics_liked` (aynı konu
  alanına +2 puan). Amaç/öğüt/rahatsızlık soruları (`_BAD`) ve yapılmış bölümün konu alanı elenir. Deniz'in sevdiği
  tarz: gündelik somut olay + bilimsel sebep (süt kesilir, hapşırma, köpek ulur, deniz tuzlu).
- KV sadece metin tutar: sözlükleri `json.dumps` ile yaz.
- Elle deneme: `uv run --no-sync python -m jarvis.pc_cli profil|mod <ad>|sor "<komut>"|spotify-giris|spotify-durum|wol|monitor`
  (yeni `[project.scripts]` girişi eklemek `uv sync` ister, o da servisi durdurmayı; bu yüzden `-m`).

## YouTube + oy (`jarvis/modules/youtube.py`, `votes.py`; Aşama 6 / V1–V2)
- Ek paket yok: OAuth masaüstü akışı (PKCE, 127.0.0.1 geri dönüş) ve Data API urllib ile. İstemci JSON'u
  `%LOCALAPPDATA%\Jarvis\secrets\youtube-client.json`; hesap başına yenileme token'ı keyring `youtube_token_<hesap>`
  (`uv run --no-sync python -m jarvis.youtube_cli giris <hesap>`, Deniz yapar). Hesaplar `[youtube.accounts.<kısa_ad>]`.
- KV `youtube_stats`; zamanlayıcı `[youtube] check_hours` dakika 40, `school.checked("youtube")` ile tek bildirim.
  Bağlı hesap yoksa hiçbir şey yapmaz; özet satırı da çıkmaz.
- Son video = son **public** video. Oy: her hesap tek oy (son yorumu), A+B birlikte geçen yorum sayılmaz; kanal
  sahibinin (Deniz) oyu sadece beraberlikte hakem, hiç alıntılanmaz; en az oy yok; berabere → tek "yorum at" bildirimi.
  Testler: `uv run python tests/test_video.py` (HTTP/keyring sahte).
- `upload()` + `comment()` (V5): `ALLOWED_PRIVACY = {"private", "public"}`. **YouTube API yorum sabitlemeye izin vermez**
  → YouTube'da ilk yorumu Deniz sabitler (bildirim söyler). Kapak (`thumbnails.set`) kanal doğrulanmamışsa 403, paylaşım sürer.

## TikTok (`jarvis/modules/tiktok.py`, `social.py`, `tiktok_cli.py`; V1–V2)
- Açık API yok → TikTok Studio, Playwright (`uv add playwright`), **sistem Chrome'u** (`channel="chrome"`, indirme yok),
  hesap başına kalıcı profil `%LOCALAPPDATA%\Jarvis\tiktok_profiles\<hesap>`. Kısa adlar `[youtube.accounts]`'la aynı
  (`[tiktok] accounts` boşsa onları kullanır). Şifre/CAPTCHA'yı Claude ASLA girmez; giriş e-postaları repoya/loga yazılmaz.
- Giriş: `uv run --no-sync python -m jarvis.tiktok_cli giris <hesap>` → OTOMASYONSUZ düz Chrome penceresi (Playwright'lı pencerede
  giriş engellenebilir), Deniz girer (QR en kolayı) ve kapatır; komut Studio'yu açıp doğrular (KV `tiktok_connected`).
  Deniz'in normal Chrome'undaki oturum bu profile geçmez; ana profili otomasyonla açmak Chrome'da yasak.
- Okuma: `/tiktokstudio/content` açılır, sayfanın kendi `item_list/v1` yanıtı (imzalı, biz yapmayız) dinlenir → son
  `visibility==1 && status==102` video. Yorumlar sayfa içinden `fetch` ile `POST /tiktokstudio/api/web/commentsV2`
  (imzasız, `filterConditions item_id`, 50'şer, aralarda 1,5–4 sn). Hesap `GET /tiktokstudio/api/web/user` (`userId` =
  sahip, oyu sadece beraberlikte). Adresler/alanlar tek yerde: `tiktok.SEL`. Hata → `%LOCALAPPDATA%\Jarvis\debug\tiktok\*.png`.
- Gizli (headless) okur, UA'dan "Headless" çıkarılır; engellenirse `[tiktok] headless = false`. Kontrol `[tiktok] check_hours`
  (7,17) dakika 20 = YouTube'dan (dakika 40) önce, `school.checked("tiktok")`. Router/özet tarayıcı AÇMAZ (KV `tiktok_stats`).
- `social.py`: hesap başına tek rapor (YouTube + TikTok satırı), birleşik oy: iki platformun son videosu ≤36 saat arayla
  yayınlandıysa aynı bölüm sayılır, yorumlar toplanır (`platforms: ["youtube","tiktok"]`). `youtube.report` → `social.report`.
- Keşif: `tiktok_cli kesfet <hesap>` Studio'nun JSON yanıtlarını debug klasörüne yazar. Test: `uv run python tests/test_tiktok.py`.

## Video üretimi (`jarvis/modules/production.py`; V4, 14 Kas)
- Aday: Nedenmiş → `topics_approved` ilk "bekliyor"; Seçim Sende → son videonun birleşik oyu (`social.account_votes`),
  yayından ≥24 saat, ≥1 oy, kazanan belli. Hesap başına günde `daily_per_account` (1), aynı anda tek iş, başarısız
  kaynak kendiliğinden tekrar denenmez ("üretimi tekrar dene" → `retry`, önceki denemenin yarım dosyaları ve bölüm adı kullanılır).
- `claude -p` cwd SecimliTiktok, `--restricted --permission-mode dontAsk`, `ALLOWED_TOOLS` (episodes/, docs/PROGRESS.md,
  src/illustrations/ yazma; `npm run validate|tts|render|typecheck|frames|cover`; Remotion ffmpeg/ffprobe; git okuma).
  **Commit/push Claude'da yok**: Jarvis `verify()` (JSON, başlık = soru, previousResult = oy, yorumlar gerçek, kendi validate'i,
  6 çıktı dosyası, ffprobe süresi) geçince `COMMIT_PATHS`'i kendisi commit'ler. Commit'li bölümün üstüne yazma reddedilir.
- SecimliTiktok'ta üretim dışı commit'lenmemiş değişiklik varsa başlamaz. KV `production_jobs`; konu status
  bekliyor → uretimde → bitti | hata. Bildirim: bitti "sosyal", hata "sistem". Hiçbir şey paylaşılmaz (V5).
- `[production] enabled = false` varsayılan; zamanlayıcı dakika 50 (`check_hours`). Elle: `-m jarvis.modules.production
  kuru|durum|izin-testi|baslat <hesap> --gercek` (gerçek çalıştırma SecimliTiktok'a yazar → Terminal panelinde, sandbox değil).
  Test: `uv run python tests/test_production.py` (claude/npm/git/ffprobe sahte).

## Paylaşım (`jarvis/modules/publish.py`, `tiktok_upload.py`; V5, 14 Kas)
- Üretim "bitti" + `[publish] enabled` → KV `publish_jobs`'a iş, telefona GÖRÜNMEZ FCM (`send_data`, `action=publish_cancel`,
  `publish_id`): APK 0.5.2+ bildirimi "İptal" düğmesiyle kendisi gösterir → `POST /api/publish/cancel`. Sesle "paylaşımı iptal et"
  (bekleyen varsa çıplak "iptal" de). `[publish] delay_minutes` (15) dolunca zamanlayıcı (`publish.tick`, dakikada bir) yükler:
  önce YouTube (public, `-youtube.mp4`, `youtube.txt`, kapak, `containsSyntheticMedia`, kategori 24/Neden 27), sonra TikTok.
  Sonra ilk yorum (`comment_story` / `comment_neden`). Sonuç "sosyal", hata "sistem". "paylaşım ne durumda", "paylaşımı tekrar dene".
- Bir platform "bitti" ise asla yeniden yüklenmez; yükleme ortasında servis ölürse "paylaşılmış olabilir" hatası, kendiliğinden
  denenmez. Platformlar bağımsız (biri hata verse öbürü sürer → "kismen").
- TikTok: Studio `/tiktokstudio/upload`, kalıcı profil, GÖRÜNÜR pencere (`tiktok_headless = false`), açıklama tuş tuş, "AI-generated
  content" anahtarı açılmazsa paylaşmaz; giriş/CAPTCHA görürse durur. Metinler/seçiciler `tiktok_upload.UP`. Yorum + sabitleme video
  sayfasında (90 sn, 4 dk, 8 dk sonra dener). Ekran görüntüleri `%LOCALAPPDATA%\Jarvis\debug\tiktok\*-upload-*.png`.
- Elle: `-m jarvis.modules.publish kuru <klasör> [hesap] | durum | iptal | prova-tiktok <hesap> <klasör> (Paylaş'a basmaz) |
  paylas <hesap> <klasör> --platform youtube|tiktok --gercek`. Klasör adı Türkçe karakterli → Terminal panelinde değil Bash'te ya da betikle.
  Test: `uv run python tests/test_publish.py`.
- **Testlerde gerçek yan etki yok** (`jarvis/testguard.py`, `@real_effect`): `JARVIS_NO_SCHEDULER=1` iken tarayıcı/uygulama
  açma, pencere kapatma, medya tuşu, ışık, güç, Spotify/Control Center, PC'de seslendirme çalışmaz. 16 Ara: test_router'daki
  "ödevlerimi aç" her test çalışmasında Deniz'in Chrome'unda Learn sekmeleri açıyordu. Yeni yan etkili fonksiyona da ekle.
- **Testler gerçek config'i okursa tehlikeli:** 14 Kas'ta `test_router` onayı yerel `enabled = true` yüzünden GERÇEK bir üretim
  başlattı. Artık `JARVIS_NO_SCHEDULER=1` iken `load_config` üretimi ve paylaşımı her zaman kapatır; yeni testte de bunu koru.

## Sürekli dinleme (HUD, 16 Ara, Deniz istedi)
- HUD (PC, `standalone`) açıkken mikrofon sürekli açık: AudioWorklet → enerji VAD (ortam gürültüsü izlenir, ön kayıt
  0,5 sn, 0,8 sn sessizlik = bitti, en çok 15 sn) → 16 kHz WAV → `POST /api/voice/listen?follow=` (sadece STT + hitap,
  komut çalıştırmaz) → Jarvis'e söylendiyse HUD `/api/chat`'e yollar ve cevabı okur. M tuşu aç/kapat (localStorage).
- Hitap kuralı `voice/wake.py` (yerel, model yok): başta/sonda çıplak "Jarvis" (Whisper yazımları: Carvis, Jarvıs…);
  ekli/ortada ("Jarvis'e sordum") = bahsetme, cevap yok. Jarvis konuştuktan sonra 8 sn takip penceresi: isimsiz
  2+ kelime ya da "evet/hayır/dur". Hitap edilmeyen konuşmanın metni döndürülmez/loglanmaz/saklanmaz.
- Jarvis konuşurken, düşünürken, müzik çalarken ve bitişten 0,6 sn sonrasına kadar dinlemez (kendi sesi).
  Test: `tests/test_wake.py`.
- Dinleme yolunda Whisper'ın kendi VAD'ı KAPALI (`stt.transcribe(vad=False)`): JBL kulaklıktaki net konuşmayı
  sessizlik sayıp 0 karakter döndürüyordu. Emin olunmayan duyuş sadece açık "Jarvis" hitabıyla kabul.

## Günlük PC komutları (`jarvis/modules/commands.py`, 16 Ara, Deniz: "ışığımı aç, YouTube aç, oyunu aç…")
- Yönlendiricide (model yok): ışık (aç/kapat/kıs/artır/yüzde, durum), sistem sesi, siteler (`commands.SITES`,
  alan adı "x.com'a git"), klasörler (`FOLDERS`, shell:), Windows ayarları (`SETTINGS`, ms-settings:), Steam oyunları
  (appmanifest okunur, `steam://rungameid/`), Google araması, ekran görüntüsü (Resimler\Screenshots\Jarvis-*.png),
  masaüstünü göster, zamanlayıcı/hatırlatma (kalıcı, KV `timers`; PC'de sesli, gerekirse telefona
  "sistem" bildirimi), hava (Open-Meteo, anahtarsız; `[pc] weather_*`, varsayılan İzmir).
- "X aç" sırası: alan adı → klasör → site (aynı adlı kurulu uygulama yoksa) → uygulama → Steam oyunu → Claude.
  Uygulama zaten açıksa YENİ PENCERE AÇILMAZ, mevcut pencere öne gelir (`commands.bring_existing`); "yeni chrome
  penceresi aç" açıkça yenisini açar.
- **Monitöre yerleştirme** (`commands.place`, intent `yerlesim`): "Spotify'ı yan monitöre taşı", "1. monitöre Chrome'u,
  yan monitöre Spotify'ı aç", "yan ekranda YouTube aç". Açık pencere taşınır, yoksa açılıp taşınır; site yeni pencerede.
  ana/ön/birinci/1/önümdeki ve çıplak "önüme"/"karşıma" = birincil, yan/ikinci/2 = diğeri, sol/sağ konuma göre, diğer/öbür = pencerenin olmadığı.
  Cümle fiillerden cümleciklere bölünür ("Claude'u yan monitöre taşı, ön monitörüme de Chrome aç"); "X'i önüme getir"
  = ana monitör + öne; "X'in monitörünü değiştir". Whisper "Claude" → "Cloud" (apps.ALIASES). HUD penceresi ("Jarvis") asla taşınmaz
  (ajan bu işte HUD'u taşımıştı).
- **Claude yedeği:** şemada `isler` (listeden iş seçer, bkz. "Temel turu") ve
  `computer_task` (bilgisayar ajanına görev). Talimat (SYSTEM_PROMPT) değişince saklı oturum sürdürülmez
  (KV `brain_prompt_id`); sürdürülen eski oturum yeni talimatı yok sayıyordu.

## Bilgisayar ajanı (`jarvis/agent/`; kuyruk 6b, 16 Ara)
- **Tek adım, model yok:** "X'i aç / kapat" → `apps.py` (`Get-StartApps` → `shell:AppsFolder\<AppID>`, açılan pencere
  Alt+`SetForegroundWindow` ile öne alınır; kapatma WM_CLOSE). Uygulama bulunamazsa kalıp None döner (Claude'a gider).
- **Çok adım:** "bilgisayarda …", "ekranda …", "X'i aç, Y …" → `core.start` (arka plan iş parçacığı). Adım: GDI ekran
  görüntüsü (öndeki pencerenin monitörü, 1280 px, `winio.py`) + UIA özeti (`scripts/uia-durum.ps1`, görev boyunca açık
  tek PowerShell; şifre alanı değeri okunmaz) → Gemini REST (`[agent] models`, varsayılan `gemini-3.1-flash-lite`,
  ücretsiz AI Studio anahtarı: keyring `gemini_api_key` → `GEMINI_API_KEY` → HKCU\Environment) → tek eylem JSON.
  **Gemini'nin koordinatları yanlış** (görev çubuğunda Store'u gösterdi): tıklama UIA öğe numarasıyla, koordinat yedek.
- **Güvenlik (16 Ara test raporu sonrası genişledi):** satır sonlu `type` (Enter'a basar), `win+r`/`alt+f4`/`ctrl+w`,
  "Evet/Tamam/OK/Yes" düğmeleri, sohbet uygulamalarında Enter ve `SAFE_DOMAINS` + `commands.SITES` dışı `open_url` sorulur.
  Soru cümlesi ("ekranda ne yazıyor") ve tek kelimelik ek ("chrome aç please") ajanı başlatmaz. Claude'un `computer_task`'ı
  PC'de önce "yapayım mı?" sorar (telefondan yazılansa doğrudan başlar).
  Ayrıca: şifre alanına yazmaz; CAPTCHA'da "ask"; riskli adım (model "confirm" der ya da hedef adı/tuş
  `RISKY`/`RISKY_KEYS`'e uyar, e-posta/mesaj penceresinde Enter) → PC şeridi + telefon (`agent_confirm`, APK 0.5.3+
  Evet/Hayır, `/api/agent/confirm`) + sesli "evet/hayır"; 120 sn cevap yoksa yapılmaz.
  **Sonuç bildirimi** telefona sadece görev telefondan verildiyse ya da Deniz PC başında değilse (`pc.user_away`: kilitli
  ya da 2 dk klavye/fare yok) gider; hatırlatmalar da öyle (16 Ara: PC başındayken "görev bitti" gereksizdi). Esc×2 (fiziksel, `stopkeys.py`)
  ya da "dur"/"iptal" durdurur. Kota dolarsa (429) durur, ücretli yola geçmez. Günlük `%LOCALAPPDATA%\Jarvis\agent_runs`.
- **Skydive iyileştirmeleri (16 Ara):** adım süreleri günlükte (`event=timing`, ms: shot/uia/model/act/wait); sabit uyku yerine
  `winio.settle` (96 px gri kare farkı, ilk iki kareden gürültü eşiği; HUD animasyonu yüzünden); UIA hızlı yol tek `FindAll` +
  `CacheRequest` (`uia-durum.ps1`, "slow" öneki eski gezinti); imleç kayar (`winio.glide`), Deniz fareyi oynatırsa (`user_moved`)
  sıradaki adımdan önce sorar; görev sürerken kalıba uymayan 2+ kelime `run.inbox` → istemde "DENİZ … EKLEDİ"; Deniz başında
  değilse eylem türü değişince kısa anlatım; öğret modu ("X nerede … göster" → tıklamaz, `overlay.highlight` çerçeve);
  C4: görevde geçmeyen e-posta/adres/uzun numara yazmak sorulur; C1: şemada `then` (en çok 4 klavye adımı, pencere hwnd'si
  değişirse/riskliyse durur). Bekleyen Deniz kararları: A4 JPEG (Pillow), B6 geri sayım, hassas pencerelerde Gemini, D1.
- **Şerit** (`overlay.py`) AYRI SÜREÇ: tkinter servis içinde iş parçacığında çalışınca süreç kapanırken
  `Tcl_AsyncDelete` ile çöküyor. Odak çalmaz (yeni süreç ön planı alır → açılınca önceki pencereye geri verir,
  `SW_SHOWNOACTIVATE`), ekran görüntüsüne girmez (`WDA_EXCLUDEFROMCAPTURE`; bu yüzden ekran görüntüsünde göremezsin).
- Testler: `tests/test_agent.py` (her şey sahte). `JARVIS_NO_SCHEDULER=1` iken `[agent]` kapalı (gerçek ekran yok).
  Canlı deneme: servise yerel token'la `/api/chat` (token `/hud` sayfasında); fare/klavye gerçekten hareket eder.

## Okul (`jarvis/modules/learn.py`, `obs.py`, `school.py`)
- **CAPTCHA kuralı:** OBS güvenlik kodunu Claude ASLA okumaz/çözmez/hesaplamaz (işlem olsa bile).
  Resmi Deniz'e gösterir, sonucu Deniz yazar. Telefonda: Panel → kod penceresi (`/api/obs/captcha`, `/api/obs/login`).
- IEULearn: `/student/assignments/overview-fragment`, `/student/exam-list?embed=1`,
  `/student/mygrades/overview-fragment` (HTML parçaları, `data-*` öznitelikleri sabit). Açık test,
  not defterinde `exam:<id>` notlandıysa "çözülmüş" sayılır.
- OBS: menü linkleri oturuma özel (`start.aspx?gkm=...`), her seferinde ana sayfadan okunur.
  Sayfalar: `not_listesi_op.aspx`, `ders_yoklama_durum.aspx`. **Oturum düşünce** OBS `redirect.aspx` ("Yönlendirme
  Yapılıyor") döndürüyor (14 Kas): `_is_login` bunu da oturum kapalı sayar; menüsüz ana sayfa da `ObsSessionExpired`.
- **Devamsızlık TOPLAM izlenir** (teorik + uygulama, Deniz'in tercihi: hocalar tutarsız giriyor).
  Gerçek sınırlar `config.toml` `[school.absence_limits]`'te; OBS'nin kendi sınırı (%110) yanlış.
- **Learn 15 dk'da bir** (`[school] learn_minutes`, `active_hours` içinde; 16 Ara, Deniz: ödev bildirimi geç geliyordu),
  OBS `check_hours`'ta kaldı. Learn hata uyarısı 8 başarısız kontrolde (`school.FAIL_LIMITS`), diğerleri 3.
- Anlık görüntüler KV'de (`learn_snapshot`, `obs_snapshot`); ilk kontrolde bildirim gitmez.
  Test: `uv run jarvis-school simulate-grade`. Zamanlayıcı (APScheduler) sunucu açılınca başlar;
  testlerde `JARVIS_NO_SCHEDULER=1`.

## Büyük denetim kuralları (23 Ara; raporlar `docs/denetim-2026-12/`)
- **Telefona bildirim = `notify/outbox.push`** (doğrudan `fcm.send` değil): gidemeyen KV'de bekler, telefon kaydolunca/5 dk'da bir gider.
  `replace=True` aynı başlığın eskisini siler, `drop(başlık)` vazgeçer. Sunucu FCM kaydını silerse `/api/status` `push:false` → telefon yeniden kaydolur.
- **Öncelik:** Görev Zamanlayıcı düşük öncelikle başlatır; `prio.normal_priority()` `service.py` ve `main.py`'de ilk iş (kaldırma: 2,5 sn takılma).
- **Yönlendirici:** birleşik komut önce kuru denenir (`_planned`), parçaların HEPSİ yapılabiliyorsa çalışır. `route(..., from_model=True)`
  (Claude'un `run`'ı) güç ve ajan için her zaman sorar. `pending.take()` atomik (`kv_take`): iki "evet"ten biri alır. Yeni kalıpta
  `scripts/olcum/run_corpus.py` ile olumsuz cümleleri de dene.
- **Ajan kapısı** `agent/risk.py` (saf fonksiyonlar): yeni riskli düğme/adres/tuş oraya, vakası `test_agent.py`'ye.
- **Ajan gizlilik kapısı** `agent/privacy.py` (23 Ara, Deniz'in kararı): Gemini'ye görüntü SADECE `privacy.look()` ile gider. Önde banka/ödeme,
  şifre yöneticisi, şifre ya da kart alanı, e-Devlet varsa hiçbir şey gitmez ve görev durur; arkadaki hassas pencere karartılır. Tarayıcıda
  karar adresle (`uia-durum.ps1` `Get-Page`), sayfa okunamazsa gönderilmez. Ek kelime: `[agent] private_words`. Vaka: `test_privacy.py`.
- **Konuşma metni** `voice/speech_text.py` (yüzde, para, tarih, C#, tablo); vaka: `test_speech.py`.
- **Hatırlatmalar kalıcı** (KV `timers`). **Ayar** bozulursa `data/config.last-good.toml` kullanılır. **Learn** boş sayfayı 36 saat kabul etmez.
- **HUD:** cümle bitince 380 ms'de önden STT (`EARLY_MS`), 800 ms'de bitiş (`END_MS`). `shadowBlur` KULLANMA (kare 13 kat pahalı).
  Test: `tests/test_hud.py` (gerçek HUD betiği Node'da). HUD APK'ya gömülü: değişince APK'yı da derle.
- Whisper `temperature=[0.0, 0.2]`: varsayılan 6 deneme gürültüde 21 sn sürüp gerçek komutu bekletiyordu.

## Android
- Android Studio: `C:\Program Files\Android\Android Studio`; SDK: `%LOCALAPPDATA%\Android\Sdk`
  (API 34–36). `adb` PATH'te değil: `%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe`.
- Sistem Java'sı 25 (Gradle/AGP ile uyumsuz olabilir). Gradle için
  `JAVA_HOME=C:\Program Files\Android\Android Studio\jbr` (JDK 21) kullan.
- Sürümler: Gradle 8.14.3, AGP 8.13.0, Kotlin 2.4.10 (litertlm 0.21 istiyor). Kütüphaneleri buna
  uyumlu döneme göre seç (`gradle/libs.versions.toml`); çok yeni sürümler Kotlin metadata hatası verebilir.
- Paket `com.deniz.jarvis`, minSdk 26. Her yeni APK'da `versionCode`/`versionName` artır.
- **Güncelleme:** uygulama kendini günceller (0.2.2+). Yeni APK derlenince servis 1 dk içinde telefona
  "güncelleme hazır" bildirimi atar → dokun → indirir + PackageInstaller ile kurar. `versionCode`
  artırılmazsa güncelleme görünmez. Elle yedek: `http://100.119.168.10:8765/apk`.
- Windows'ta çıplak `python` komutu Store kısayoluna gidip takılabilir; her zaman `uv run python`.
- **Bash ve PowerShell araçları korumalı alanda (sandbox) çalışıyor:** repo ve oturum klasörleri DIŞINA (ör.
  `%LOCALAPPDATA%\Jarvis`) yazdıkları gerçek diske GİTMEZ; Terminal panelindeki sunucu onları görmez.
  Gerçek yazma için Terminal paneli (run_in_terminal) ya da Deniz'in kendi terminali. Doğrulama da
  orada yapılmalı. (13 Kasım: Firebase anahtarı bu yüzden kayboldu; sunucu bildirimleri sessizce başarısızdı.)
- Telefonda Tailscale **"Use Tailscale DNS" kapalı** olmalı; açıkken FCM `SERVICE_NOT_AVAILABLE`
  verir ve bildirimler gelmez. Cleartext HTTP sadece Tailscale IP'si ve `ts.net` için açık
  (`res/xml/network_security_config.xml`).

## OpenUltron'dan gelenler (24 Ara; liste `docs/ultron-karsilastirma.md`)
- **Güvenilmeyen içerik (ekran, web, mail, fotoğraf) Claude'a yalnız `kopru().tek(...)` ile gider:** ayrı oturum, cevap Jarvis'e komut veremez. Mail Jarvis modunda hep taslaktır, yalnız Ultron'da gönderilir.
- **Küre** (`modules/kure.py`) ayrı süreç; çizici stdin okuma iş parçacığından ÖNCE kurulur (numpy yüklenmesi boru okunurken kilitleniyor). Odak almaz, ekran görüntüsüne girmez.
- **Telefon komutları** (`phone/Komut.kt`, saf Kotlin): fener/alarm/zamanlayıcı/pil/arama/kamera hep telefonda; ses/müzik/uygulama yalnız "telefonda…" denince ya da PC
  yokken. Uymayan null → PC. Sesli komut önce `/api/stt`, sonra telefon ya da `/api/chat`. Yeni kalıp → `KomutTest.kt`.
- **Pilot** (`pilot/`): kurallar `PilotKurallari.kt` + `PilotKurallariTest.kt`, talimat `modules/telefon.py`. Şifre/kart alanı, banka, e-Devlet ekranından hiçbir şey gitmez;
  riskli düğme şeritte Evet ister. Android bazı ayar sayfalarını (Wi-Fi) erişilebilirlikten saklar, bu hata değil.
- **Android testi:** `gradlew :app:testDebugUnitTest`. Emülatör: `-gpu auto -no-snapshot` (swiftshader takılıyor).
  Türkçe cümle: `Surucu.kt` (androidTest); `uiautomator dump` Pilot servisini susturur, `am instrument` servis iznini düşürür (başladıktan sonra yeniden aç).

## Ultron modu ve ikinci tur (24 Ara, APK 0.7.0)
- **Mod** `modules/ultron.py`: cümle "Ultron, …" ile başlarsa Ultron, "Jarvis, …" ile başlarsa Jarvis; "ultron moduna geç" / "jarvis'e dön"; 30 dk susunca Jarvis.
  Deniz'in kararı: Ultron'da **yalnız ödeme** sorulur (`risk.odeme_riski`, `PilotKurallari.odemeRiski`); banka/şifre/kart/e-Devlet sınırları iki modda aynı.
  Mod yalnız Deniz'in ağzından değişir (`from_model` değiştiremez). Yeni onaylı iş eklerken `ultron.aktif()`e bak.
- **Kulak** `voice/kulak.py`: HUD'suz sürekli dinleme (winmm, yerel Whisper), adsız konuşma atılır. HUD dinliyorsa susar (`/api/mod?dinle=1`). Varsayılan mikrofon ölü
  sessizse (kapalı JBL) `Secici` öbürüne geçer. PC'de her seslendirme `kulak.ses.soyle` ile (kesilebilir). **Tab** basılı tut `modules/tus.py`: kısa Tab aynen gider, tam ekranda karışmaz.
- **Küre** hep açık (`kure.ayar` surum 2), kart `modules/kart.py` (GDI+). Komut: "küreyi üst ortaya al / sağ alta al", "sürekli dinlemeyi kapat", "küreyi mor yap".
- **HUD** PC'de geniş pencerede pano gösterir (`panoKur`, `GET /api/pano`, misafirde kişisel kart yok); telefonda yalnız küre + yazı. Telefon WebView'inde `domStorageEnabled` açık kalmalı.
- **Ek kalıplar** `router/ek_hafiza.py`, `ek_pc.py`, `ek_gelisim.py` (INTENTS, EVET, isler, sonra); intents.py'den ÖNCE denenir, dar tut.
- `modules/hafiza.py` (kendiliğinden not, toplu ve yalnız Deniz'in cümleleri), `dosya.py` (bul/aç/özetle), `kamera.py`, `bakim.py`, `sure.py` (yalnız program adı), `oneri.py` (kotasız sabah önerileri).
- **Kendini geliştirme** `modules/gelistir.py`: "kendine şu özelliği ekle …" → `C:\GitHub\_jarvis-gelisim\…`, dal `oz/…`; Bash'siz `claude -p`, korumalı dosya listesi, tüm testler; Deniz "yeni özelliği al"
  deyince main'e birleşir (push yok), servis kendini yeniden açar (`JARVIS_GOZETMEN`). Canlı Claude ile henüz denenmedi. Güvenlik dosyası eklersen `KORUMALI`ya yaz.

## Wispr ve öğrenme (24 Ara, Deniz'in kararları)
- **Wispr Flow** `voice/wispr.py`: yalnız **Tab**. API ücretsiz planda yok; uygulamanın `wispr-flow://start-hands-free` / `stop-hands-free` bağlantısı + ayrı süreçte yazı kutusu
  (Wispr öndeki pencereye yapıştırır). Whisper paralel dinler, 3,5 sn'de yazı gelmezse o kullanılır; 3 cevapsızda 15 dk ara. Wispr'ın "dış bağlantı" izin sorusunu Deniz yanıtlar,
  Wispr ayarına dokunma. Enjekte Caps Lock'u Wispr görmüyor. Kapatma: "wispr ile dinlemeyi kapat". Adla seslenme hep yerel Whisper.
- **Ses düzeltmesi** `modules/sozluk.py` (stt.transcribe sonunda uygulanır, doğrular hotwords'e girer): Wispr/Whisper farkı, ardından söylenen doğrusu, Claude'un `run`'ı; ikinci görülüşte geçerli.
- **Alışkanlık** `modules/aliskanlik.py`: `message` tablosundan yerel; belirginse KENDİ yapar, kararsızsa sorar. Yeni iş eklenecekse `IZINLI`/`SOR`; gönderme, silme, ajan, ödeme asla girmez.
- **Tarz** `modules/tarz.py` (üslup kuralları her Claude sorusuna eklenir). **Tanıma** `modules/tanima.py`: günde bir `tek` ile takvim + program süresi + mail gönderen/konu (gövde asla) → kaynaklı not;
  haftada bir özellik fikri, Deniz "fikrini yap" demeden yazılmaz. **Deniz sayfası** `/deniz` (`hud/deniz.html`, yalnız bu PC). Kalıplar `router/ek_ogren.py`, test `tests/test_ogren.py`.

## Ders paketi turu (24 Ara, APK 0.8.0)
- Kalıplar `router/ek_ders.py`, test `tests/test_ders.py`. Kayıt ve kamera yalnız Deniz'in sözüyle başlar (`from_model` sorar).
- **Ders** `modules/ders.py`: PC mikrofonu ya da telefon (`ders/DersKaydi.kt` → `DersKutusu` → `POST /api/ders`; PC'ye ulaşılamazsa telefonda bekler). Ses `DATA_DIR/ders`, not `Belgeler\Jarvis Dersler`.
  Kart/anahtar geçen cümle Claude'a gitmez. **Belge** `modules/belge.py`: yerel FTS5 dizini, "hangi slaytta" Claude'suz. **Sınav** `modules/sinav.py`.
- **Takip** `modules/takip.py`: konu başına günde bir arama. **Düzen** `modules/duzen.py`: asla silmez, önce liste, geri alınır, son bir saatte inene dokunmaz.
- **OCR** `agent/ocr.py` + `scripts/ocr.ps1` (Windows, yerel): UIA az öğe verince; şifre/kart yazısı görünürse ajan durur. **Canlı kamera** `modules/canli.py`: Claude'a yalnız soru anının karesi.
- **Gemma** `phone/Gemma.kt`: yalnız PC'ye ulaşılamıyorken. Model sürümü ve SHA256 sabit, birlikte değiştir. APK yalnız arm64; emülatör için `-Pemulator`.
- Emülatörde PC'ye ulaşılamıyorsa: `settings get global http_proxy` (AVD'de eski bir vekil ayarı var) ve `svc wifi disable; svc data enable`.

## Telefonda mesaj (24 Ara, APK 0.8.1)
- `phone/Mesaj.kt` (saf Kotlin, `MesajTest.kt`), `Komutlar.coz`da EN ÖNCE denenir (mesajın içinde "alarm", "bilgisayar" geçebilir). Kişi telefon rehberinden bulunur, Claude ve PC gerekmez;
  belirsizse sorulur, kısmi ad ("Oğuz" → "Oğuzhan") eşleşmez. Gönderen `PilotService.whatsapp`: kutuda tam o metin yoksa basmaz; Pilot kapalıysa sohbet yazı hazır açılır.
- WhatsApp, Instagram gibi telefon uygulamaları (`TEL_UYG`) "telefonda" denmese de telefonun işi; "bilgisayarda" denirse PC. Dolaylı söz ("geç kalacağımı yaz"), dosya, konum → Pilot.
- Kalıba uymayan ama telefon işi olan cümlede PC `ChatOut.phone_task` döndürür (`telefon.telefon_isi`), telefon yapar.
- Emülatörde denemek için `com.whatsapp` paketli sahte uygulama (kimlikler `entry`, `send`); gerçek kişiye deneme mesajı atılmaz.

## Gecikmeli komut (24 Ara)
- `router/zamanli.py`: "5 dakika sonra ışığı kapat", "saat 23'te …", "ışığı aç, 5 dakika sonra kapat". Kalıplardan ÖNCE denenir (yoksa "5 dakika sonra Tarkan çal" hemen çalardı).
  Yalnız `IZINLI` niyetler + yerleşim, oyun, müzik; ajan, mail, silme, paylaşım eklenmez. Saklama `commands.add_command` (KV `timers`, hatırlatmalarla ortak).
- Onay isteyen iş (kapatma, çok pencereli uygulama) KURULURKEN sorulur, vaktinde sorulmaz (`onayli`). 5 dakikadan geç kalan komut yapılmaz, söylenir. Tekrarlı ("her akşam") yok.
  "ışığı kapatmayı iptal et", "zamanlayıcıyı iptal et". Test: `tests/test_zamanli.py`.

## Uydurma metin süzgeci (24 Ara)
- `voice/uydurma.py` `temizle()`: Whisper gürültüden EMİN görünerek "www.feyyaz.tv", 200 kez "YouTube", "IŞIĞIMĞĞĞ…" uyduruyor. `stt.transcribe`, `stt.parca` ve kulaktaki Wispr
  yazısı buradan geçer; yeni dinleme yolu eklersen onu da geçir. 4-7 tekrar teke iner (emin değil), 8+ atılır; "dur dur dur" gibi ısrar sözleri korunur. Yeni ezber cümle `_CUMLE`'ye,
  vakası `tests/test_uydurma.py`'ye. Komutun peşine takılan uydurma atılır, komut kalır.
- **Servisi yeniden başlatmadan önce** ajan görevi sürüyor mu bak (`agent_runs`'taki son dosyanın son satırı `"event": "end"` olmalı): 24 Ara'da Deniz'in görevi yarıda kesildi.

## 25 Ara rapor turu (`docs/test-raporu-2026-12-25.md`, test `tests/test_rapor25.py`)
- **Görev başlarken yalnız "Başlıyorum."**: "durdurmak için Esc" sözü geri gelmesin (Deniz: "çok sinir bozucu"). Esc×2 ve "dur" çalışır.
- **`claude_bridge.sistem()` moda göre DEĞİŞMEZ** (değişirse kalıcı süreç yeniden açılır, +2 sn); karakter `mod_istemi()` ile soruya eklenir. Süresi dolan oturumun süreci
  `app.brain_tazele` ile önceden açılır.
- **Tek HUD dinler** (`app._hud_sec`, HUD `kim`/`on` yollar; görünen pencere öne geçer). Görev sürerken takip penceresi kapalıdır (`wake.addressed`): ad ya da evet/hayır/dur gerekir.
- **Gemini** `_yaris`: 3 sn'de cevap gelmezse öbür modele de sorulur; önde 3.5-flash-lite. Ajan görüntüsü JPEG (`winio.jpg`).
- **Dosya ve yazı işi ajana gitmez:** "hepsini klasörle", "bunu X klasörüne at" (Gezgin'de seçili) → `duzen.py`; Not Defteri yazısı → Claude şemasında `note` → `modules/yazi.py`
  (`Belgeler\Jarvis Yazıları`). Görev "X'i aç" diye başlıyorsa ilk adım modelsiz (`core._ilk_uygulama`).

## 25 Ara akşam turu (APK 0.8.3, test `tests/test_rapor25b.py`)
- **Bana mı söylendi:** Jarvis sustuktan sonra 8 sn her cümle, 30 sn'ye kadar yalnız isteğe benzeyen cümle (`wake.takip`, `istek_gibi`) adsız kabul edilir; Jarvis konuşurken de.
  Adsız cümle Claude'a giderse `not_for_me` ile susabilir (`app.ADSIZ`); o cümle saklanmaz, intent `bana_degil`, HUD ve kulak boş cevabı okumaz.
- **Görüşme** `voice/gorusme.py`: Discord/Zoom/oyun mikrofonu kullanıyorsa (kayıt defteri, yalnız program adı) sadece adla BAŞLAYAN cümle geçer. Tarayıcıdaki görüşme (Meet) ayırt edilemez.
- **Okunuş** `speech_text._OKUNUS`: ekleme yapmadan önce seslendirip dinlet; doğru okunan sözü ekleme. Deniz "X kelimesini Y diye oku" ile öğretir (KV `okunus`).
- **Ultron yalnız ödemede sorar**, cümleyi Claude çevirmiş olsa da. Yeni onaylı işte `_onayla` kullan; ödeme riski ise doğrudan `pending.ask`.
- **Takvimden silme** `modules/takvim_sil.py` + telefonda `TakvimSil.kt`: ajanla ASLA. Sınav, adı söylenmeden silinmez; tekrarlayana dokunulmaz; "takvimi geri al".
- **Ajan:** öğe sınırı 420 (açılan pencere listenin SONUNDA olur), silmeden önce `_silme_denetimi` (modele ikinci bakış, Deniz'e sormaz), `_liste_gec_doldu`; Gemini 15 sn'de bırakılır.
- "kapat/kapatır mısın" = son 5 dakikada açılan (`router/ek_gunluk.py`).

## 25 Ara gece turu (test `tests/test_rapor25c.py`)
- **Windows sesine dokunma:** Deniz onu hep en yüksekte tutar, uygulama sesini uygulamanın içinden yönetir. "sesi kıs" = `spotify.volume` (kendi çubuğu, 10'ar ilerler, `spotify-ui.ps1 ses`).
  Windows sesi yalnız "bilgisayarın sesini …" denirse; Spotify kapalıysa ona düşülmez.
- **Dosya silme** `modules/dosya_sil.py`: adıyla, Masaüstü/İndirilenler/Belgeler'in en üst düzeyi, Geri Dönüşüm Kutusu, "sildiğini geri getir". Belirsizse silmez. **Ajan dosya silemez**, hiçbir yerde
  tahminî noktaya basarak silemez (`_silme_denetimi`).
- **Takvim silme** önce telefondan taze liste ister (`takvim_sil.bul_taze`): yeni eklenen etkinlik listede olmuyordu. Telefon uykudaysa cevap gecikebilir. Gün seçimi etkinliğin BAŞLADIĞI güne göre.
- **Cümle cümle ses:** `tts.parcala`; HUD `/api/tts/{id}?parca=n`, `kulak.ses.soyle` sıradakini önceden hazırlar. İlk cümle ~0,5 sn (tamamı 1,2).
- **Müziğe laf** `modules/muzik_yorum.py`: şarkı adı pencere başlığından, ritim `voice/dongu.py` (WASAPI loopback, yalnız sayılar), sözler lrclib.net (yalnız şarkı adı gider), Claude'a `tek` ile.
  Ultron iğneler, Jarvis nazik. Kendiliğinden günde en çok 12, arada 12/20 dk; görüşmede, tam ekranda, gece susar. Sözden 4 kelimeden uzun alıntı yok.

## Temel turu (25 Ara akşam, APK 0.8.4; test `test_liste.py`, `test_kulak.py`, `test_hud.py`)
- **Yeni komut = `router/liste.py` `K`'ya bir satır**, yeni regex değil. Kalıba uymayan cümlede Claude listeden iş adı seçer (`isler`), `liste.yap` her işi kesin cümlesiyle
  `intents.tek_komut`tan geçirir. `run` alanı kalktı. Aynı cümle ikinci kez Claude'suz yapılır (KV `komut_ezber`; "yanlış oldu" deyince unutulur).
- **Geri al** `modules/geri.py`: işi yapan kod tersini cümle olarak `geri.kaydet` eder (15 dk). Yeni ters çevrilebilir işte bunu da yaz; geri alınamayan niyet `OLMAZ`a.
- **Kısayollar** `modules/kisayol.py` (sekme, sayfa, kaydırma, Esc, pencere) ve `adres_ac`: ajan yerine bunlar. Adres yalnız https, IP ve port olmaz.
- **Tek kulak:** PC'de mikrofon, hitap kararı ve ses `voice/kulak.py`'de. HUD `GET /api/kulak?dinle=1` ile dinlemesini ister, durumunu gösterir, `POST /api/kulak/<iş>` ile bas-konuş/kes
  yollar. Kulak ölüyse HUD kendi mikrofonuna döner. Müzikli özeti HUD okur (`dinle=2` → kulak susar). Kulak cümle biterken yazıya çevirmeye başlar (`ERKEN`).
  Deniz'in "sürekli dinleme" ayarı kapalı olabilir: HUD açıkken HUD'un isteğiyle dinler, HUD kapanınca susar.
- **Ölçüm** `scripts/olcum/yaris/`: `sor.py claude` + `puanla.py` (102 kör cümle, 76'sı komut). Listeyi ya da talimatı değiştirince yeniden ölç. Gemini'ye cümle gönderilmez.

- **Pano = varsayılan HUD** (Deniz, 25 Ara): `kisayol.pano` açar ve ekranı kaplatır (pano 1040 pikselden dar pencerede çıkmaz; eskiden 900 açılıyordu). "panoyu aç", küreye tık, `jarvis-servis.ps1 hud`.
- **Işık:** SmartThings uygulaması takılıyor (tıklamayı bazen hiç almıyor); betikle daha fazla uğraşma. Betik fare kullanımdaysa ya da üstte başka pencere varsa tıklamaz (`ERR mesgul`),
  elektriği kesikse `ERR cevrimdisi`. API ücretli. Kalıcı çözüm lambayla ev ağından doğrudan konuşmak: markası/modeli Deniz'den bekleniyor. Deniz bilgisayar başındayken ışık betiğini deneme.

## Son test turu (25 Ara 19:40; test `tests/test_rapor25d.py`: Deniz'in cümleleri sırasıyla)
- **Whisper'a kelime listesi değil örnek cümle** verilir (`stt.ORNEK`, yalnız komut dinlemede; ders kaydı `HOTWORDS`). Değiştirirsen gürültü ve sohbette sahte "Jarvis/Ultron" çıkmadığını ölç.
- Tek başına "geri", "yeni", "ses"… uygulama adı sayılmaz (`apps._GENEL_SOZ`); "geri aç" = son yapılanı geri al. "X'i kapattı" duyulursa "X'i kapat" da denenir.
- **Sürekli kaydırma** `kisayol.kaydir`: ajansız, fareye dokunmadan (WM_MOUSEWHEEL iletisi), "hızlandır / yavaşlat / dur". Boş sekme öndeyse site o sekmede açılır; "aynı sekmede … aç".
- Ajan çalışırken yalnız düzeltmeye benzeyen söz (`_DUZELTME`) göreve eklenir; başka istek Claude'a gider, görevi bilir (`_gorev_baglami`).
- **"Dur"** (`kulak._dur_yokla`, `_durdur`): Jarvis konuşurken/düşünürken son 1,5 sn'ye 0,3 sn'de bir `stt.dur_duy` (ayrı kısa ipucu) ile bakılır; ipucusuz ikinci dinleme de
  aynı sözü duymalı. Daha gevşek her kural Jarvis'in kendi sesiyle yanlış durduruyor (tts_cache dosyalarıyla ölç).
  `kes` işleri `is_` kuyruğuna KONMAZ (o işçi o an konuşuyor, "dur" konuşma bitince işlenirdi). Kaydırma/görev sürerken adsız "dur" her zaman geçer (`wake.durdurulacak`).
- **İlk deneme kaydının dersi:** duyma iyiydi (27 parça), cümleler `wake`te atılıyordu. Görev/kaydırma sürerken de açık istek (`istek_gibi`) adsız geçer, sohbet geçmez; kural değişince iki yönü de `test_rapor25d.py`'de dene.
- **YouTube ajansız:** `kisayol.video_ac` (UIA'dan süreli başlık, üst 230 piksel hariç: sayfa kayınca başlık çubuğun altında kalıyor), `video`, `video_sar`; `sekme_no`. Yalnız önde YouTube varken.
- **Deneme kaydı** `voice/deneme.py` (Deniz istedi): "deneme kaydını başlat / bitir / sil"; 20 dk, `data/deneme/*.wav` + `kayit.jsonl` (duyulan, kabul, tür, mikrofon), 7 günde silinir, görüşmede yazmaz.
  Kapalıyken hitap edilmeyen söz yine hiçbir yere yazılmaz. "Neden duymadı" sorusunda önce buraya bak; yalnız Deniz isteyince oku.
- "Tekrar kapat" = son geri alınanı yeniden yap (`geri.yinele`); çıplak "kapat" sayfa/sekme açıldıysa sekmeyi kapatır, Chrome'u değil (`ek_gunluk._ISLER`).
- ElevenLabs anahtarında ses tanıma (speech_to_text) izni yok; buluta ses göndermek Deniz'in kararı.

## HUD'un yeni görünümü (25 Ara gece, APK 0.8.5)
- `hud/index.html` sahnesi tek WebGL2 tuvali (`#orb`, bütün ekran): bulutsu + parçacık + ışıma (HDR, 1/4 ve 1/16 bulanıklık). Üstündeki `#c` (2B) **gün halkasını** çizer: 24 saat, öğle üstte,
  nokta şimdi, sarı işaret sıradaki iş (`window.gunIzi`, `panoKur` doldurur). "halka" görünümü ve WebGL'siz yedek eski 2B çizim.
- Sesin son ~2 sn'si dokuda (`gecmisSes`): kürede, zeminde ve halkada aynı dalga. Renk `renkAk` ile akar, mod değişince `sokBas` dalgası. Ultron kabuğu dikenli (`ult`).
- Panoda kutu yok, kutu ekleme; başlık ve rakam Bahnschrift. Sığmayan sol kart hiç gösterilmez (`sigdir`).
- Deneme: `hud` klasörünü yerelde sun, `index.html?durum=speaking&ultron#demo`. Browser paneli gizliyken saniyede 1 kare çizer (renk geçişi yarım görünür): hız ve son görüntü için Playwright + Chrome
  (`--use-angle=d3d11`). Ölçüm: 1536x864'te ana iş parçacığı boşta %4, konuşurken %5-7.

## Gösteri denemesi turu (25 Ara 21:45, test `tests/test_rapor25e.py`)
- **Ad cümlenin ortasında** ("Vay be. Ultron videoyu durdur"): ad bir cümlenin BAŞINDAYSA ve devamı istekse hitaptır (`wake.hitap_cumlesi`). Yanındakine gösterme ("bak bak şu…", "vay be") cevapsız (`_SEYIR`).
- "Chrome'a geri gel" = penceresi yerinde öne gelir (`ek_pc._pencereye`, listede `pencereye_gec`), monitör değişmez. Yeni ek kalıp geniş yazılırsa `intents._planned`e de koşulunu ekle: yoksa `istek_gibi`
  sohbeti ("yarın gelir misin") istek sayar.
- **Gemini sırası** `gemini._sirala`: iki modelin hızı gün içinde yer değiştiriyor; son 15 dakikada 1,3 kat hızlı olan öne geçer, `YEDEK_SN` 2.
- **Ajan:** "x.com sitesini aç ve …" ilk adımı modelsiz (`_ilk_site`). Aç/kapa düğmesi ve yazı kutusu kuralları SYSTEM'de: 3.5 modeli durdurduğu videoyu yeniden başlatıyordu (3/3 → 0/3). Kural değişince iki modelle de dene.
- `kopru().tek(sistem, istem)`: `istem` fonksiyon olabilir, Claude süreci açılırken çalışır. Test ortamı (`scripts/olcum/harness.py`) gerçek Gmail'i görmez.

- **21:46 gösterimi:** kaydırma/görev sürerken tek sözcük "dost, tur, dür…" = dur (`wake._DUR_GIBI`; Jarvis konuşurkenki "dur" kuralı aynı). Jarvis susunca 1 sn içinde başlayan parça son
  cümlesinin aynısıysa yankıdır, atılır (`wake.yanki`, `kulak.YANKI`); tek sözcük ("evet") yankı sayılmaz.

## Hız turu (25 Ara gece, test `tests/test_hiz.py`)
- **Ekrandakine adıyla tıklama** `modules/tikla.py`: UIA öğe adlarıyla, modelsiz. Tek ve zararsız aday yoksa (iki aday, riskli düğme, hassas sayfa, üstü örtülü) hiçbir şeye basmaz → Claude/ajan.
  Claude listeden `ekranda_tikla` seçer; bulunamazsa aynı iş ajana gider (Jarvis sorar, Ultron başlar).
- **Erken bitiş** `kulak._tam_komut`: yazıya çevirme 0,25 sn sessizlikte başlar, söz `_TAM_IS`'teki belli bir komutsa 0,4'te biter (öbürleri 0,75). Peşine söz eklenebilen işleri ("ışığı aç, …", "saat kaç", "X'i aç") ekleme.
- **Claude yazarken okuma** `kulak.Akis` + `claude_bridge.kismi_speak`: 70 karakterden uzun cevabın ilk cümlesi hemen okunur. Kısa cevap iş olabilir, beklenir; adsız sözde ve misafir varken akış kapalıdır
  (`not_for_me` ve "Ekrana yazdım" sonda belli oluyor). `_answer`'da cevabı sonradan değiştiren yeni bir kural eklersen akışı da kapat. Süre ölçümü: günlükte "Söz sonundan sese".

## Anlama turu (26 Ara, test `tests/test_benzer.py`)
- **Sesi benzeyen komut** `router/benzer.py`: kalıba uymayan söz, Claude'dan önce bilinen komutlarla SES olarak karşılaştırılır ("%10 kız", "Ultronos ekmeyi kapattı"). Çok yakınsa yapılır,
  arada kalırsa Jarvis "… mi dedin?" diye sorar, Ultron'da ve adsız sözde Claude'a ipucu gider. Yalnız `HEMEN` niyetleri sorulmadan yapılır; silme, gönderme, ajan, PC kapatma/uyutma aday olmaz.
  Serbest metinli kalıp ("… çal", "… ara") ekleme. Kural değişince `benzer_olc.py` ve `ses_dogruluk.py deniz sentez` (scripts/olcum) ile iki yönü de ölç; vaka `benzer_set.txt`'ye.
- **Whisper örneği duymuş gibi yazabiliyor** (`stt._ornek_mi`, `_gercekten`): örnek cümlenin aynısı çıkarsa örneksiz ikinci dinleme de benzer şey duymalı. Örneklerde tek yönlü sayılı cümle olmasın
  ("yüzde yirmi kıs", "yüzde yirmi aç"ı da "kıs" yaptırıyordu).
- Deniz'in kayıtlarının doğruları `data/deneme/dogru.json` (git'e girmez).

## Güzellik turu (26 Ara, APK 0.8.6, test `tests/test_gosteri.py`)
- **Canlı yazı** `kulak._canli_yaz` + `stt.canli` (~0,3 sn, yalnız CUDA, Whisper meşgulse denemez): söz sürerken ekrana düşer. Metin hitap kuralından (`wake`) geçmeden ekrana ÇIKMAZ, komut olarak
  ASLA kullanılmaz; sessizlikte başlatılmaz (asıl çeviriyi bekletmesin). `/api/kulak`ta alanın adı `yazi`: `canli` kulağın sağlığıdır, karıştırma.
- **Okunan söz** `kure.okunan` → HUD sözcükleri sesle parlatır (`okut`, `okumaCiz`), uzun cevap kendisi kayar.
- **Görev adımları** `core._simdi` / `_adim` → `kure.gorev` → küre kartı ve HUD `#adimlar`. Küre görünüyorsa (`kure.gorunur`) şerit yalnız onay sorarken çıkar; tam ekranda eskisi gibi şerit.
- **Gösteri** `modules/gosteri.py` ("kendini göster"): hiçbir iş yapmaz, ayar ve gerçek mod değişmez (`kure.sahne` geçici renk), kişisel kartlar gizlenir. "Dur", Tab ya da yeni komut bitirir.
- HUD'u canlı yapıya bağlı durumlarla görmek: `scripts/olcum/hud_gor.py <resim klasörü>` (gerçek Chrome, sahte kulak, ~25 sn); hızlı bakış `index.html?durum=speaking&ek=oku#demo` (`canli|gorev|oku|sahne`).

## PC kurulum dosyası (26 Ara, `kurulum/`, test `tests/test_kurulum.py`)
- `kurulum\derle.ps1` → `dist\Jarvis-Kurulum-<sürüm>.exe` (Inno Setup 6; sürüm Android `versionName`'den). Pakete yalnız commit'lenmiş dosyalar girer.
  İçinde Jarvis + `uv.exe`; Python ve paketler kurarken iner (`kur.ps1`, `uv.lock` sürümleriyle). Hepsi içinde olamaz: açılınca 2,4 GB, GitHub sınırı 2 GB.
  PyInstaller kullanma: küre, şerit, Wispr ve canlı kamera `sys.executable -m jarvis…` ile açılıyor.
- Kısayol `jarvis-service.exe --hud` (servisi gerekirse başlatır, HUD'u açar). Durdurma olayı bütün kopyalarda ortak: bu PC'de geliştirme servisi açıkken kurulu kopya ikinci servis başlatmaz.
- Koda yeni sabit yol (`C:\GitHub\…`) yazma: `SERVER_DIR`'den türet. `server/data` ve `config.toml` dışında kurulu klasöre veri yazan bir şey eklersen `[InstallDelete]`'e bak.

## Doğal söyleyiş (26 Ara gece, test `tests/test_dogal.py`)
- `router/ek_dogal.py` yeni iş yapmaz, gündelik cümleyi var olan işe çevirir. Kalıp bütün cümleyi ister; yeni kalıpta aynı sözcükleri taşıyan ama komut olmayan cümleleri `YOK` listesine ekle.
  "İzmir'de hava" yalnız ayardaki şehirse yereldir, başka şehir Claude'a gider.

## Sağlam aç/kapat (27 Ara, test `tests/test_ackapa.py`)
- **Sonucu görmeden "yaptım" deme.** `apps.open_app` ve `commands.bring_existing` → `Acilis(ad, durum)` ("onde" | "arkada" | "yok"), `apps.close_app` → `Kapanis(ad, kapanan, kalan)`; cevap cümlesi `.soz()`.
  Kapatma en çok 4 sn beklenir; kapanmayan pencereye ikinci kez "kapan" denmez (kaydetme sorusunu yanıtlamış olabiliriz), öne getirilip söylenir.
- `winio.bring_to_front` önce öndeki pencerenin girdisine bağlanır (Open Ultron'dan uyarlandı), Alt tuşu yalnız yedek; dönüşü gerçektir, kullan.
- **27 Ara kaydı** (`tests/test_rapor27.py`): sorunun metnine "Evet dersen başlarım" gibi söz ekleme: Jarvis kendi sesini onay saymasın diye, soru okunurken söylenen gerçek "evet" de atılıyordu.
- **Mikrofon sessizliği ölü demek değil:** gürültü bastırma sessiz odada tam sıfır verir. Yedek mikrofondayken varsayılan da açık durur, ses verince dönülür (`kulak.Nobetci`, test `test_kulak.py`).
  "Bir anda anlamıyor" denirse önce `kayit.jsonl`deki `aygit`a bak (-1 varsayılan; 27 Ara'da 1 boğuktu).
- **Karar (Deniz):** yeni özellik durdu. Sık kullanılan 10 komut sırayla sağlamlaşır, her biri PC'de 20 denemede 19 tutmadan sıradakine geçilmez.

## Bellek ve sessiz duran işler (31 Ara, `docs/bellek-olcum.md`; test `test_stt_bosalt.py`, `test_ozet_telafi.py`)
- **Whisper boşta ekran kartından iner** (`stt.bosta_bak`, 10 dk). Modele yalnız `_ses_isi()` + `_ensure()` ile dokun. Yeni bir dinleme yolu eklersen başında `stt.hazirla()` çağır,
  sürekli dinleyen yeni bir iş eklersen `stt._kullanimda`ya yaz. Ölçüm: `scripts/olcum/bellek.py` (ikinci sunucu açma).
- **Sabah özeti** PC sabah kapalıysa ilk açılışta gider, en geç `[briefing] catch_up_until` (18:00); 12:00'den sonra "Günün özeti". **OBS** oturumu kapalıyken günde bir hatırlatma (`school._obs_hatirlat`).
- **Testte `briefing.build` çağırırsan** `oneri.uret`i ve `_social_part`ı sahtele: gerçek Gmail'e ve YouTube hesabına bağlanıyorlar, `JARVIS_NO_SCHEDULER` bunu engellemez.

## Bilinen kararlar
- YouTube/TikTok: Deniz'in onayladığı konudan / oyla üretilen videolar **otomatik public paylaşılır** (13 Kas kararı,
  brief §2.3 istisnası, V5 `publish.py`); 15 dk iptal süresi var. Bu akış dışında public yükleme yok (`upload` varsayılanı private).
- `jarvis/mcp_server/` (brief'teki `mcp/` yerine): `mcp` kütüphanesiyle ad çakışmasın diye.
