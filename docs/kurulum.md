# Kurulum notları

## Hızlı yol: kurulum dosyası (26 Ara 2026)
GitHub'da release sayfasından `Jarvis-Kurulum-<sürüm>.exe` indir, çalıştır. Yönetici izni gerekmez, Jarvis
`%LOCALAPPDATA%\Programs\Jarvis`'e kurulur. Python ve paketler kurarken iner (NVIDIA kartlı PC'de ~2,5 GB, kartsızda ~0,6 GB).
- Dosya imzalı değil: Windows "Kişisel bilgisayarınızı korudu" derse **Ek bilgi → Yine de çalıştır**.
- Claude anahtarı ve telefon eşleştirme kurulumdan sonra: Başlat menüsü → Jarvis → "Sonraki adımlar".
- Ayar ve hafıza güncellemede korunur, kaldırırken ayrıca sorulur. `C:\GitHub\Jarvis` gibi kaynak kod klasörünün üstüne kurmaz.
- Yeni sürüm üretmek: commit'le, `.\kurulum\derle.ps1` → `dist\Jarvis-Kurulum-<sürüm>.exe`.

Aşağısı kaynak koddan kurulum (geliştirme bilgisayarı).

## Aşama 0 — PC servisi + Tailscale + claude -p

### 1. Tailscale (PC)
```powershell
winget install --id Tailscale.Tailscale -e
```
Kurulunca sistem tepsisindeki Tailscale simgesinden **Log in** → tarayıcıda hesabınla gir.
Kontrol: `& "C:\Program Files\Tailscale\tailscale.exe" ip -4` → `100.x.y.z` vermeli.

### 2. Tailscale (telefon)
Play Store → **Tailscale** → aynı hesapla giriş → VPN iznini onayla.

### 3. Claude token'ı (abonelikle `claude -p` için)
Masaüstü uygulamasının girişi Jarvis servisine geçmiyor. Bilgisayardaki CLI token'ının
süresi 4 Kasım 2026'da dolmuş. Jarvis için uzun ömürlü ayrı bir token alınır:

1. **Windows Terminal**'de (Başlat'a sağ tık → Terminal; Claude uygulamasının terminal panelinde değil):
   ```powershell
   cd C:\GitHub\Jarvis\server
   claude setup-token
   ```
   Tarayıcıda onayla.
2. Token'ı fareyle seç → **Ctrl+C**. **Hiçbir yere yapıştırma** (komut satırına yapıştırılırsa
   PowerShell geçmiş dosyasına yazılır).
3. Komutu elle yaz:
   ```powershell
   uv run --no-sync python -m jarvis.setup_credentials claude_oauth_token --pano
   ```
   Araç token'ı panodan alır (fazladan satır seçildiyse token'ı içinden bulur), uzunluğunu ve
   `sk-ant-` ile başladığını kontrol eder, keyring'e kaydeder ve panoyu temizler.
4. `cls` → terminali kapat. Token'ın göründüğü ekranın görüntüsünü kimseyle paylaşma.

Not: Eski konsol penceresinde (conhost) kopyala/yapıştır güvenilir çalışmadı; Windows Terminal kullan.

Test: `uv run jarvis-brain-test` → iki cevap ve "Oturum devam etti mi: evet".

### 4. Servisi başlat
```powershell
cd C:\GitHub\Jarvis\server
uv run jarvis-server
```
Servis sadece Tailscale IP'sini dinler. Telefonun tarayıcısından `http://100.x.y.z:8765/` aç.
Sadece bu PC'den denemek için: `uv run jarvis-server --host 127.0.0.1`.

### 5. Güvenlik duvarı (bir kere, yönetici Terminal'de)
Windows Defender gelen bağlantıları varsayılan olarak engeller. En dar izin: sadece 8765 portu,
sadece Tailscale ağ kartı, sadece Tailscale adresleri (100.64.0.0/10):
```powershell
New-NetFirewallRule -DisplayName "Jarvis (sadece Tailscale)" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8765 -RemoteAddress 100.64.0.0/10 -InterfaceAlias Tailscale -Profile Private
```
"Windows Güvenlik Uyarısı" penceresi çıkarsa **İptal'e basma**: İptal, Python için engelleme
kuralı oluşturur ve engelleme kuralları izinleri ezer.

Kontrol: servis logunda telefonun Tailscale IP'sinden `GET / 200 OK` satırı görünmeli.

### 6. Otomatik başlatma (PC açılınca)
Servis, oturum açılınca Görev Zamanlayıcı ile kendiliğinden başlar; konsol penceresi açılmaz.

Kurulum (bir kere, **yönetici Terminal**'de):
```powershell
C:\GitHub\Jarvis\scripts\jarvis-servis.ps1 kur
```
Günlük kullanım (normal Terminal):
```powershell
C:\GitHub\Jarvis\scripts\jarvis-servis.ps1 durum    # çalışıyor mu + son log satırları
C:\GitHub\Jarvis\scripts\jarvis-servis.ps1 durdur   # uv sync'ten ÖNCE şart (exe kilitli kalır)
C:\GitHub\Jarvis\scripts\jarvis-servis.ps1 baslat
C:\GitHub\Jarvis\scripts\jarvis-servis.ps1 log      # logu canlı izle
```
Nasıl çalışıyor:
- Görev `server\.venv\Scripts\jarvis-service.exe`'yi çalıştırır (pencere-siz `gui-scripts` exe'si,
  `jarvis/service.py`). Bu bir **gözetmendir**: asıl sunucuyu gizli alt süreç olarak başlatır, çökerse
  5 → 60 sn artan beklemeyle yeniden başlatır.
- Görev Deniz'in hesabıyla, "sadece oturum açıkken" (Interactive) çalışır: keyring kullanıcıya özeldir,
  oturum açık değilken okunamaz. Pilde de başlar, süre sınırı yoktur.
- Açılışta Tailscale IP'si hazır değilse sunucu hata vermez, 3 sn'de bir yeniden dener (`--wait-tailscale`).
- Log: `%LOCALAPPDATA%\Jarvis\logs\service.log` (1 MB × 5 dosya, döner).
- `durdur`, gözetmene adlandırılmış olayla (`Local\JarvisServiceStop`) haber verir; gözetmen sunucuyu
  alt süreçleriyle kapatıp çıkar. Gözetmen zorla öldürülse bile (Görev Yöneticisi) Windows Job nesnesi
  sunucuyu da öldürür, port tutulu kalmaz. Aynı anda ikinci kopya çalışmaz.
- Geliştirirken konsolda görmek istersen: `durdur`, sonra eskisi gibi `uv run jarvis-server`.

## Aşama 1 — Android uygulaması + bildirimler

### Firebase (yapıldı)
- Proje: `jarvis-fcae0` (Google Analytics ve Gemini kapalı). Android uygulaması: `com.deniz.jarvis`.
- `google-services.json` → `android/app/` (git'e girmez).
- Admin SDK anahtarı → `%LOCALAPPDATA%\Jarvis\secrets\firebase-adminsdk.json` (gizli, repo dışında).

### Uygulamayı derle ve kur
```powershell
cd C:\GitHub\Jarvis\android
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
.\gradlew assembleDebug
```
Telefonda Chrome → `http://100.119.168.10:8765/apk` (servis açık olmalı). Chrome yeni indirmeyi
`jarvis (1).apk` gibi kaydeder: listeden **en yenisini** kur. Kurulan sürüm Ayarlar'ın en altında yazar.

### Eşleştir ve test et
```powershell
cd C:\GitHub\Jarvis\server
uv run jarvis-pair                                   # 6 haneli, 5 dk, tek kullanımlık kod
uv run jarvis-notify "Başlık" "Metin" --kanal okul   # okul / takvim / sosyal / sistem
```

### Telefonda Tailscale ayarları (önemli)
- **"Use Tailscale DNS" KAPALI.** Açıkken Google Play Hizmetleri FCM'ye ulaşamıyor:
  token alınamıyor (`SERVICE_NOT_AVAILABLE`) ve bildirimler gelmiyor. Jarvis PC'ye IP ile
  bağlandığı için Tailscale DNS'ine gerek yok.
- Android VPN ayarlarında Tailscale için **"Her zaman açık VPN"** (ama "VPN olmadan bağlantıları
  engelle" kapalı) ve Tailscale'in pili **Kısıtlanmamış**: yoksa Android bağlantıyı koparabiliyor.

## Aşama 2 — Okul (IEULearn + OBS)

### Okul bilgileri (bir kere, Windows Terminal'de, elle yazarak)
```powershell
cd C:\GitHub\Jarvis\server
uv run --no-sync python -m jarvis.setup_credentials learn_email learn_password obs_student_no obs_password
```
`learn_email` = EkoID (kullanıcı adı) veya e-posta.

### Nasıl çalışıyor
- **IEULearn** (`learn.ieu.edu.tr`) Moodle değil; form girişi + sayfa parçaları okunur. Oturum düşerse
  keyring'deki bilgilerle kendiliğinden yeniden girer.
- **OBS** (`obs.izmirekonomi.edu.tr`) girişinde **güvenlik kodu (CAPTCHA)** var: Jarvis kodu çözmez.
  Oturum kapanınca telefona bildirim gelir → dokun → Panel'de kod penceresi → kodu (işlemse sonucunu)
  yaz. Oturum gündüz 10 dakikada bir canlı tutulur; gece düşer, sabah bir kez kod istenir.
- Kontroller 08–23 arası 3 saatte bir (`[school] check_hours`). Teslime 3 gün / 1 gün / 3 saat kala hatırlatma.
- Devamsızlık sınırı OBS'nin kendi hesabından okunur; sınırın %80'inde uyarı (`absence_warn_ratio`).
- Çerezler: `%LOCALAPPDATA%\Jarvis\storage_state\` (repo dışında).

### Komutlar
```powershell
uv run jarvis-school check            # IEULearn + OBS'yi şimdi kontrol et
uv run jarvis-school simulate-grade   # test: en son notu "yeni" gibi göster → bildirim
uv run jarvis-school reminders        # teslim hatırlatmalarını şimdi çalıştır
```

## Aşama 3 — Ses

### Nasıl çalışıyor
- Telefonda mikrofon butonu **basılı tutulur**, bırakınca kayıt (m4a) PC'ye gider (`POST /api/voice`).
- PC'de **faster-whisper** (`large-v3-turbo`, CUDA) yazıya çevirir → yazılı komutla aynı yol (yönlendirici
  ya da Claude) → cevap. Ses kaydı saklanmaz.
- Telefon cevabın `speak` kısmını ister (`GET /api/tts/{mesaj_id}`) ve çalar. Sıra: **ElevenLabs → edge-tts**.
  Balonun altında hangi sesin okuduğu yazar ("ses: ElevenLabs" / "ses: yedek (edge)"). Yazılı cevaplarda
  hoparlör simgesine dokununca okunur.
- Üretilen her ses `%LOCALAPPDATA%\Jarvis\tts_cache`'te saklanır: aynı cümle bir daha kredi harcamaz.
- ElevenLabs kullanımı API'den okunur; %90'a gelince yedek sese geçilir ve bir kez bildirim gider.
- Model `%LOCALAPPDATA%\Jarvis\models`'ta; servis açılırken yüklenip ısıtılır (~10 sn, ~1,6 GB VRAM).

### ElevenLabs anahtarı (bir kere)
1. elevenlabs.io → Developers → API Keys → **Create Key**. "Restrict key" açık; yetkiler:
   **Text to Speech: Access**, **User: Read** (kalan krediyi okumak için). Gerisi kapalı.
2. Anahtar bir kere gösterilir: **Kopyala**'ya bas, hiçbir yere yapıştırma.
3. Windows Terminal'de elle yaz:
   ```powershell
   cd C:\GitHub\Jarvis\server
   uv run --no-sync python -m jarvis.setup_credentials elevenlabs_api_key --pano
   ```
   `uv run` çalışan servise takılırsa: `.\.venv\Scripts\python.exe -m jarvis.setup_credentials elevenlabs_api_key --pano`
4. Servisi yeniden başlatmak gerekmez; bir sonraki cevap ElevenLabs'ten gelir.

### Yedeği denemek
`server\config.toml` → `[voice] tts_engine = "edge"` → `scripts\jarvis-servis.ps1 durdur` + `baslat`.
Cevaplar "ses: yedek (edge)" ile okunmalı. Geri almak için satırı sil ya da `"elevenlabs"` yap.

### HUD ekranı (telefon + PC)
Tek dosya: `hud/index.html` (Canvas ile çizilir). Durumlar: hazır, dinliyorum, düşünüyorum, konuşuyorum.
- **Telefon:** uygulamadaki "Jarvis" sekmesi (APK'ya gömülü). Ekranın herhangi bir yerine **basılı tut**,
  konuş, bırak. Konuşurken halka, PC'nin gönderdiği ses zarfına (`/api/tts/{id}/envelope`) göre atar.
- **PC:** `scripts\jarvis-servis.ps1 hud` çerçevesiz Edge penceresi açar (`http://127.0.0.1:8765/hud`).
  **BOŞLUK** tuşunu (ya da fareyle halkayı) basılı tut, konuş, bırak; cevap PC hoparlöründen çalar.
  Esc sesi keser. İlk kullanımda Edge mikrofon izni sorar.
- Servis bunun için Tailscale adresine ek olarak `127.0.0.1`'i de dinler (tarayıcı mikrofonu yalnızca
  localhost'ta verir). `/hud` Tailscale adresinden açılmaz (404). Sayfaya her açılışta değişen yerel bir
  token gömülür; bu token yalnızca 127.0.0.1'den gelen isteklerde geçerlidir.
- Tasarımı seyretmek için: `http://127.0.0.1:8765/hud#demo` (durumlar sırayla döner).

### Doğrulananlar (13 Kasım 2026)
- RTX 5060 Laptop (Blackwell, sürücü 617.42) + CTranslate2 4.9.0 + `nvidia-cublas-cu12` 12.9.2.10 +
  `nvidia-cudnn-cu12` 9.28: **CUDA çalışıyor.** 9,4 sn'lik Türkçe ses ısındıktan sonra ~0,6 sn'de çözülüyor.
- PyAV 19 faster-whisper 1.2.1 ile uyumsuz (`metadata_errors`), `av<17` sabitlendi.
- `nvidia-cublas-cu12` 12.9.3.13'ün Windows tekerleği yok, `<=12.9.2.10` sabitlendi.

## Aşama 5 — PC kontrolü (güç, YouTube, Spotify, modlar)

### Komutlar (sesle ya da yazarak; telefon + PC HUD)
- **Güç:** "bilgisayarı kilitle / uyut / kapat / yeniden başlat" (Whisper'ın "kilitli", "seri uyut",
  "pisiyi uyut" gibi duyuşları da tutar; tek başına "uyut" / "kilitle" da olur). Kapat ve yeniden başlat önce "Emin misin?"
  diye sorar ("evet" / "hayır"); sonra Windows 30 sn sayar, bu sürede "iptal" durdurur. Kilitle ve uyut
  cevabı söyledikten ~8 sn sonra yapılır. Ayar: `[pc]` (`confirm`, `power_delay_seconds`, `shutdown_delay_seconds`).
- **YouTube:** "YouTube Dost Kayaoğlu", "YouTube'da lofi aç" → PC'de arama sayfası; "YouTube'u aç".
- **Spotify:** "omagad listemi çal", "Tarkan çal", "müziği durdur", "müziğe devam", "sonraki şarkı",
  "önceki şarkı", "sesi yüzde 40 yap", "sesi kıs", "ne çalıyor" (aşağıda "Spotify").
- **Modlar:** "oyun modu" (Control Center Performance + Steam ana monitörde + YouTube yan monitörde),
  "iyi geceler" (Quiet), "günaydın" ve oturum açılışı (Entertainment). Kendi modun: `config.toml`'da
  `[modes.<ad>]` (örnek `config.example.toml`'da).

### Spotify (API ve giriş yok, 14 Kas)
Jarvis PC'deki Spotify uygulamasının düğmelerine arayüz otomasyonuyla basar (`scripts\spotify-ui.ps1`,
fare oynamaz): soldaki kitaplıkta listenin "Çal" düğmesi, alttaki Çal/Duraklat/Sonraki/Önceki.
Ekranda görünmeyen listeler için kitaplığın kendi arama kutusu kullanılır. Spotify kapalıysa açılır.
Sadece PC'de çalar; "telefonda çal" ve "müziği telefona al" yok. Ses = Windows sesi. "Tarkan çal" gibi
liste olmayan aramalarda Spotify arama sayfası açılıp ilk sonuç çalınır.
Liste adı sesle zor anlaşılıyorsa takma ad: `[spotify.aliases]` → `"chill" = "Chill Guy"`.
Elle: `scripts\spotify-ui.ps1 listeler | cal "<ad>" | tus cal|duraklat|sonraki|onceki | durum`.

### Işık (SmartThings, 14 Kas)
`scripts\smartthings-isik.ps1 durum | <0-100>`: SmartThings uygulamasındaki "Işıklar" penceresinin
parlaklık çubuğuna tıklar (fare ~1 sn), okunan değere göre düzeltir, sonra pencereyi küçültür.
Konumdaki tüm ışıklar ("Deniz Oda"). Oturum kilitliyken çalışmaz.

### Güzin modları (14 Kas)
- **"Güzin film"**: Discord yan monitör, Chrome ana monitör (açık değilse açar, açıksa taşır), ışık %10,
  bazı uygulamalar nazikçe kapanır (Epic, VS Code, Visual Studio, Unity, GitHub Desktop, Aseprite,
  CurseForge, WPS, Xbox, Steam penceresi). Liste `config.toml` `[modes.guzin_film]` ile değiştirilir.
  Kaydedilmemiş işi olan uygulama "kaydet?" diye sorar (zorla kapatılmaz).
- **"Güzin oyun"**: Discord yan, Steam ana, ışık %100.
- "Güzin acil" ("Güzin yazdı" uyarısı) 23 Ara'da kaldırıldı (APK 0.5.6).

### Control Center profili
`scripts\control-center-profil.ps1 durum|performance|entertainment|quiet`. Uygulamanın API'si yok;
betik tepsi simgesine sağ tıklayıp satırı tıklar (fare ~1 sn oynar), seçili profili onay işaretinden okur.
Fan eğrisine dokunmaz. **Oturum kilitliyken çalışmaz** (telefondan "iyi geceler" dersen PC kilitliyse
profil değişmez; log'da uyarı olur). Kapatmak için `[pc] control_center = false`.
Elle: `uv run --no-sync python -m jarvis.pc_cli profil quiet`, `... mod oyun`, `... sor "youtube lofi"`.

### PC'yi telefondan uyandırma (Wake-on-LAN)
- PC'ye ulaşılamayınca uygulamanın üstünde **"PC'yi uyandır"** şeridi çıkar (0.5.0+). Telefon, PC açıkken
  öğrendiği Ethernet MAC'ine ev Wi-Fi'si üzerinden sihirli paket yollar. **Sadece evde** (aynı ağda) çalışır;
  dışarıdan uyandırma röle telefonla (Aşama 8).
- Ağ kartı ayarları 13 Kasım'da okundu, **zaten açık**: "Sihirli Paket Eşleştirme Uyanması" ve
  "Yerel Ağ Üzerinden Kapat" (S5) etkin; uyku durumu S3 (Modern Standby yok).
- **Uykudan** uyandırma için başka ayar gerekmez. **Tamamen kapalıdan** uyandırma için:
  1. Hızlı Başlatma'yı kapat (yönetici Terminal'de, Deniz çalıştırır):
     ```powershell
     reg add "HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Power" /v HiberbootEnabled /t REG_DWORD /d 0 /f
     ```
  2. BIOS (açılışta F2): "Wake on LAN" / "Power On By PCI-E" açık, "ErP" kapalı. Deniz bakar.
  Kapalıdan uyanmıyorsa "kapat" yerine "uyut" kullan.

## Aşama 6 — YouTube istatistik + oy (V1–V2, 14 Kas gecesi yazıldı)

Ne yapar: iki kanalın (Seçim Sende, Nedenmiş) son **public** videosunun izlenme/beğeni/yorum sayısı; Seçim Sende'de
son videonun **A/B oyu** (YouTube yorumlarından; TikTok sonra eklenecek). Sabah/açılış özetinde selamdan hemen
sonra hesap başına bir satır (bağlı hesap yoksa satır yok). Kontrol `[youtube] check_hours` (7:40, 12:40, 17:40, 21:40).
Ek paket yok (urllib); para harcanmaz (Data API ücretsiz kota: günde 10.000 birim, kontrol başına ~5).

### Bir kerelik kurulum (Deniz)
1. https://console.cloud.google.com → yeni proje (ör. "Jarvis") → **API'ler ve Hizmetler → Kitaplık** →
   "YouTube Data API v3" → **Etkinleştir**.
2. **OAuth izin ekranı** (Google Auth Platform): Tür **Harici**, uygulama adı "Jarvis", destek e-postası kendi adresin.
   **14 Kas notu:** kanallar ayrı Google hesaplarında (marka hesabı değil) → iki kanal hesabı da **test kullanıcısı**
   olmalı. Ana sayfa + gizlilik politikası linki olmadan "Publish app" açılmıyor → şimdilik Testing: girişler
   **7 günde bir** düşer (Jarvis 3 başarısız kontrolden sonra "YouTube kontrol edilemiyor" bildirimi atar → `giris` tekrarla).
   Test kullanıcıları panelinde Save'e basmadan önce e-posta öneri kutusu Esc ile kapatılmalı (yoksa Save tepki vermiyor).
   **Kitle → Test kullanıcıları**'na kendi Google hesabını ekle. Sonra **"Uygulamayı yayınla" (In production)**:
   Testing'de kalırsa giriş 7 günde düşer. Doğrulama başvurusu gerekmez (girişte "Google bu uygulamayı doğrulamadı"
   uyarısı çıkar → Gelişmiş → Jarvis'e git).
3. **İstemciler → İstemci oluştur → Masaüstü uygulaması** → JSON'u indir → şu ada taşı:
   `%LOCALAPPDATA%\Jarvis\secrets\youtube-client.json` (Firebase anahtarının yanına; git'e girmez).
4. Windows Terminal'de (server klasöründe), hesap başına bir kez:
   ```powershell
   uv run --no-sync python -m jarvis.youtube_cli giris secim_sende
   uv run --no-sync python -m jarvis.youtube_cli giris nedenmis
   ```
   Tarayıcı açılır → Google hesabını seç → **kanal seçiminde doğru kanalı seç** → izinleri onayla. Komut bağlanan
   kanal adını yazar; adı farklıysa uyarır (`cikis` + `giris` ile düzelt). Token keyring'de (`youtube_token_<hesap>`).
5. Dene: `uv run --no-sync python -m jarvis.youtube_cli durum` ve `... oy secim_sende`. Servisi yeniden başlatmak gerekmez.

Hesap adları/sırası `config.toml`'da değiştirilebilir:
```toml
[youtube.accounts.secim_sende]
name = "Seçim Sende"
votes = true      # seçimli hikâye kanalı: son videonun A/B oyu sayılır
[youtube.accounts.nedenmis]
name = "Nedenmiş"
votes = false
```

### Oy sayımı kuralları (`modules/votes.py`, SecimliTiktok brief §5)
- "A", "a", "Aaaa", "bence B", "B şıkkı", 🅰️/🅱️ sayılır; hem A hem B geçen yorum ("A mı B mi") sayılmaz.
- **Her hesap tek oy**; aynı kişi birden çok yazdıysa **son yorumu** geçerli. Kopya/spam böylece tek oy olur.
- Senin (kanal sahibi) oyun **sadece beraberlikte hakem** olur, başka zaman sayılmaz ve alıntılanmaz. En az oy kuralı yok.
  Berabere kalınca (24 saat sonra) telefona bir kez "oylar berabere, yorum at" bildirimi gelir; yorum atınca sonuç dosyası
  sonraki kontrolde yazılır. Aile oyları sayılır. Alıntılar gerçek yorum metnidir.
- Sesli özet oyu yayından 20 saat sonra söyler; ekranda hep görünür ("sayım yayından 24 saat sonra" notuyla).
- Yayından 24 saat sonraki ilk kontrolde `Masaüstü\Jarvis\oy-<hesap>-<tarih>-<video>.md` yazılır (kazanan, yüzdeler,
  sayılmayanlar, gösterilebilecek gerçek yorumlar, bölüm JSON'u için `previousResult` taslağı) ve telefona tek
  "sosyal" bildirimi gider. Her video için bir kez.

### Yükleme
`youtube.upload()` yazıldı ama **denenmedi** ve şimdilik **sadece private** kabul eder. Otomatik paylaşım (V5)
gelince brief §2.3 ve CLAUDE.md güncellenip public açılacak.

## Gmail (24 Ara 2026, bir kere, Deniz yapar)
1. Google hesabında iki adımlı doğrulama açık olmalı. https://myaccount.google.com/apppasswords → ad: Jarvis → 16 harfli şifre çıkar.
2. **Windows Terminal**'de `cd C:\GitHub\Jarvis\server`, sonra `uv run --no-sync python -m jarvis.setup_credentials gmail_address --pano` komutunu yapıştır (Enter yok), kendi Gmail adresini kopyala, Enter'a bas
3. Aynı sırayla: `uv run --no-sync python -m jarvis.setup_credentials gmail_app_password --pano` komutunu yapıştır, 16 harfli şifreyi kopyala, Enter'a bas

Dene: "maillerime bak". İptal: aynı Google sayfasından Jarvis şifresini sil. Jarvis yalnız okur ve taslak kaydeder, göndermez.

## Telefonda Pilot (24 Ara 2026, bir kere, Deniz yapar)
1. Jarvis → Ayarlar → Pilot → Erişilebilirlik ayarını aç → Yüklü uygulamalar → Jarvis Pilot → Aç.
2. "Kısıtlı ayar" derse: telefon Ayarlar → Uygulamalar → Jarvis → sağ üst ⋮ → Kısıtlı ayarlara izin ver, sonra yeniden dene.
3. Bir banka uygulaması uyarırsa Jarvis → Ayarlar → "Pilot'u kapat".

## Kurulumda doğrulananlar (13 Kasım 2026)

| Konu | Durum | Etkisi |
|---|---|---|
| `claude -p` abonelikle | claude.ai ile girişte `claude -p` ve Agent SDK **abonelik limitinden** düşüyor. 15 Haziran 2026'da duyurulan ayrı kredi değişikliği **askıya alındı**. Hesap: **Pro**. | Plan değişmiyor. Pro limitleri dar olduğu için niyet yönlendirici (brief §2.4) önemli. |
| CLI flag'leri (v2.1.129) | `-p`, `--output-format json`, `--json-schema`, `--resume`, `--mcp-config`, `--strict-mcp-config`, `--allowedTools`, `--tools ""`, `--model`, `--fallback-model`, `--effort` mevcut. | `--bare` **kullanılmaz**: abonelik girişini okumaz, API anahtarı ister. |
| YouTube private kısıtı | Google'ın güncel `videos.insert` sayfası: doğrulanmamış projelerden yüklenen videolar artık private'a **kilitlenmiyor**. Yükleme kotası ayrı havuzdan, 1 birim, günde 100. | "Zaten private kalır" güvencesi yok. Kod `privacyStatus=private`'ı **her zaman kendisi** göndermeli ve public'e hiç izin vermemeli (Aşama 6). |
| IEULearn | Moodle **değil** (kendi platformu, EkoID girişi, mobil web servisi yok). | Brief'teki B planı: form girişi + sayfa okuma (Playwright gerekmedi). |
| OBS | Girişte resimli **güvenlik kodu** var (brief "doğrulama yok" diyordu). | Otomatik yeniden giriş yok; kodu Deniz telefondan girer. |
| Spotify dev mode | Şubat 2026'dan beri dev mode uygulama sahibinin **Premium** olmasını şart koşuyor; uygulama başına en fazla 5 test kullanıcısı. Bazı uç noktalar (yeni çıkanlar, sanatçı top şarkıları) kaldırıldı. | Jarvis tek kullanıcılı ve Premium var. Gereken uç noktalar (çalma kontrolü, çalma listeleri) etkilenmiyor. |
