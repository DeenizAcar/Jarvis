# JARVIS — Proje Brief'i

> Sahibi: Deniz Acar · Hazırlanma: 13 Kasım 2026
> Bu dosya Claude Code'a verilecek ana brief'tir. Projeyi aşama aşama inşa et; her aşamanın sonunda "Kabul kriterleri"ni kontrol et ve Deniz'e test ettir.

---

## 1. Amaç

Deniz'in kişisel asistanı. Sesli ya da yazılı komutla çalışır, telefondan bilgisayara komut gönderir ve telefona bildirim atar. Yaptıkları:

- Okulun **OBS**'sinden notları ve devamsızlığı kontrol eder, yeni not girilince bildirim atar
- Okulun **Learn** sisteminden (IEULearn) ödevleri ve teslim tarihlerini takip eder
- **YouTube** ve **TikTok** için videoyu ve kapağı yükleyip hazırlar. **Son paylaş tıklamasını Deniz yapar.**
- YouTube ve TikTok'taki izlenmeleri ve yorumları raporlar
- Telefondaki **takvimi** (Samsung + Google) okur, etkinlikleri hatırlatır ve sesli özet verir
- **Spotify**'ı kontrol eder (çalma listesi çal, geç, ses)
- **Bilgisayarı** açar (Wake-on-LAN), uyutur, kapatır, kilitler
- Sabah özeti: bugünün ve yarının etkinlikleri, yaklaşan ödevler, yeni notlar

## 2. Kesin kısıtlar

1. **Para harcanmayacak.** Ücretli API kredisi (Anthropic API, OpenAI vb.) kullanılmayacak.
   - "Beyin" = Deniz'in Claude aboneliğiyle giriş yapılmış **Claude Code headless modu** (`claude -p`). Bu sadece kişisel kullanım içindir.
   - Halihazırda ödenen abonelikler kullanılabilir: **ElevenLabs** ve **Spotify Premium**.
   - Bedava katmanlar kullanılabilir: Tailscale, Firebase Cloud Messaging, YouTube Data API.
2. **Telegram yok.** Telefon tarafı Deniz'in kendi **native Android uygulaması** (APK, sideload).
3. **Paylaşım her zaman manuel.** Jarvis hiçbir platformda kendi kendine public paylaşım yapmaz.
   **İstisna (13 Kas, Deniz'in kararı; V5):** Deniz'in onayladığı konudan / A-B oyundan üretilen videolar
   ayrıca sorulmadan public paylaşılır; öncesinde telefona "15 dk sonra paylaşılacak · İptal" bildirimi gider
   (`server/jarvis/modules/publish.py`). Bu akışın dışında kural aynen geçerli.
4. **Claude kotası korunacak.** Basit ve kalıplı komutlar `claude -p`'ye gitmez, yerel niyet yönlendiricisi tarafından doğrudan çalıştırılır.

## 3. Mimari

```
┌─────────────────────────┐        Tailscale (özel ağ)       ┌──────────────────────────────────┐
│  ANDROID APP (Kotlin)   │ ◄──────── HTTPS / WebSocket ───► │  PC SERVİSİ (Windows, Python)     │
│  - Sohbet ekranı        │                                  │  - FastAPI (REST + WebSocket)     │
│  - Mikrofon / ses çalma │                                  │  - Niyet yönlendirici             │
│  - Takvim okuma         │                                  │  - claude -p köprüsü + MCP araçları│
│  - Önbellek (Room)      │                                  │  - faster-whisper (STT)           │
│  - Offline mod          │                                  │  - ElevenLabs TTS (+ yedekler)    │
│  - Röle modu (WoL)      │                                  │  - Playwright (OBS/Learn/TikTok)  │
└──────────▲──────────────┘                                  │  - YouTube API, Spotify API       │
           │ FCM push                                         │  - Zamanlayıcı (APScheduler)      │
           └──────────────── Firebase Cloud Messaging ◄───────│  - SQLite (önbellek, geçmiş)      │
                                                             └──────────────────────────────────┘
┌─────────────────────────┐
│ ESKİ TELEFON (evde)     │  Aynı APK, "Röle modu" açık. Şarja takılı, Wi-Fi'ye ve Tailscale'e bağlı.
│ WoL magic packet atar   │  Dışarıdan gelen "PC'yi aç" isteğini ev ağına broadcast olarak iletir.
└─────────────────────────┘
```

### 3.1 Komut akışı
1. Telefon sesi kaydeder (veya yazı alır) ve PC servisine gönderir.
2. PC'de **faster-whisper** sesi Türkçe metne çevirir.
3. **Niyet yönlendirici:** Basit komutlar (ödev var mı, notlarım, devamsızlık, Spotify kontrolleri, PC uyut/kapat, takvim) anahtar kelime ve regex ile yakalanıp doğrudan ilgili modüle gider. Claude çağrılmaz.
4. Eşleşmeyen veya düşünme gerektiren komutlar (özetle, karşılaştır, yorumlara cevap taslağı yaz, serbest sohbet) **`claude -p`**'ye gider. Claude, Jarvis'in araçlarını bir **MCP server** üzerinden çağırır.
5. Cevap metni → **ElevenLabs** ile sese dönüşür → telefona metin + ses olarak gider.
6. Uzun işlerde ("TikTok'a hazırla") önce hemen "Tamam, hazırlıyorum" cevabı gider, iş bitince FCM bildirimi atılır.

### 3.2 `claude -p` köprüsü
- Çağrı biçimi: `claude -p "<komut>" --output-format json --mcp-config jarvis-mcp.json` ve gerekli araçlar için `--allowedTools` listesi.
- Sohbet sürekliliği için `--resume <session_id>` kullan. Session id SQLite'ta saklansın, "yeni konu" komutuyla sıfırlansın.
- Sistem promptu: Türkçe konuş, kısa cevap ver, sesli okunacak kısmı ayrı bir alanda döndür (`speak` + `display`).
- Zaman aşımı ve hata durumunda kullanıcıya düzgün bir mesaj dönsün. Kota doluysa "Claude şu an meşgul, basit komutlar çalışıyor" desin.
- **Kurulumda kontrol et:** Headless modun abonelikle çalıştığını ve güncel CLI flag'lerini `claude --help` ile doğrula.

### 3.3 Jarvis MCP server
Python, `FastMCP` ile. Sunacağı araçlar (her biri ilgili modülü çağırır):
`obs_grades`, `obs_attendance`, `learn_assignments`, `calendar_events` (telefondan senkronlanan önbellekten), `youtube_stats`, `youtube_comments`, `youtube_prepare_upload`, `tiktok_prepare_upload`, `tiktok_stats`, `spotify_play`, `spotify_control`, `pc_power`, `notify_phone`.

## 4. Teknoloji seçimleri

| Katman | Seçim |
|---|---|
| PC servisi | Python 3.12, FastAPI, Uvicorn, APScheduler, SQLite (SQLModel) |
| Servisi sürekli çalıştırma | Windows Görev Zamanlayıcı (oturum açılınca) veya NSSM ile Windows servisi |
| STT | `faster-whisper` (GPU varsa CUDA, model: `medium` veya `large-v3`, dil: `tr`) |
| TTS | ElevenLabs API (ana) → `edge-tts` (yedek 1) → Piper (yedek 2, tam offline) |
| Web otomasyonu | Playwright (Chromium, kalıcı profil dizini ile) |
| YouTube | `google-api-python-client` (Data API v3, OAuth) |
| Spotify | `spotipy` (Web API, OAuth, Premium) |
| Gizli bilgiler | Python `keyring` (Windows Credential Manager) + `.env` sadece kritik olmayan ayarlar için |
| Android | Kotlin, Jetpack Compose, OkHttp/Retrofit, Room, WorkManager, FCM, Android Keystore |
| Ağ | Tailscale (PC + telefon + eski telefon) |
| Push | Firebase Cloud Messaging (PC'den Firebase Admin SDK ile) |

## 5. Modüller

### 5.1 OBS (notlar + devamsızlık)
- Girişte doğrulama yok, her seferinde öğrenci no + şifre isteniyor.
- Playwright ile giriş yap, **oturum çerezlerini sakla** (`storage_state`). Oturum düşerse keyring'deki bilgilerle otomatik yeniden giriş yap.
- Notları ve devamsızlığı tablo olarak parse et, SQLite'a yaz, **bir önceki çekimle karşılaştır**. Fark varsa (yeni not, devamsızlık artışı) FCM bildirimi at.
- Devamsızlık sınırına yaklaşınca uyarsın (sınır oranı ayarlanabilir olsun).
- Kontrol sıklığı: **2–3 saatte bir**, gece yok. Sistemi yoracak sıklıkta yoklama yapma.
- **İlk iş:** OBS adresini ve sayfa yapısını Deniz'le birlikte incele, seçicileri ona göre yaz.

### 5.2 Learn (ödevler)
- **İlk iş:** IEULearn'ün Moodle olup olmadığını kontrol et (sayfa kaynağı, `/login/index.php`, `/webservice/` gibi yollar).
  - **Moodle ise:** Mobil uygulama token'ı (`/login/token.php?service=moodle_mobile_app`) ile resmi web servisini kullan (`core_calendar_get_action_events_by_timesort`, `mod_assign_get_assignments`, `mod_assign_get_submission_status`). Scraping'den daha sağlamdır.
  - **Değilse:** Playwright ile OBS'deki gibi yap.
- Teslim edilmemiş ödevler, teslim tarihi ve ders adı. Yeni ödev eklenince bildirim at. Teslime 3 gün, 1 gün ve 3 saat kala hatırlat.

### 5.3 Takvim (Android tarafında)
- Uygulama `CalendarContract` ile telefondaki **tüm takvimleri** okur (Samsung + Google). **Filtre yok**, hepsi okunur.
- Etkinlikleri belirli aralıklarla PC servisine senkronlar, böylece Claude ve sabah özeti de görebilir.
- Sesli komutlar: "bugün ne var", "yarın ne var", "bu hafta ne var".
- **Sabah özeti** (saati ayarlanabilir): bugünün etkinlikleri + yaklaşan ödevler + son 24 saatte gelen yeni notlar. Bildirim olarak gelir, dokununca sesli okunur.
- PC kapalıyken de çalışmalı. Takvim okuma ve hatırlatma tamamen telefonda yapılır.

### 5.4 YouTube
- Data API v3, OAuth (Deniz'in kanalı). Google Cloud projesi bedava katmanda.
- **Yükleme:** Video + başlık + açıklama + etiketler + kapak görseli (`thumbnails.set`). Video **private** olarak yüklenir, Deniz Studio'dan public yapar (V5 otomatik paylaşım akışı hariç: §2.3 istisnası).
  - Not: Audit'ten geçmemiş API projeleriyle yüklenen videolar zaten private kalıyor. Bu, "son tıklamayı ben yaparım" kuralıyla örtüşüyor. Kurulumda güncel durumu doğrula.
- **İstatistik:** Son videoların izlenme, beğeni ve yorum sayıları. Yeni yorumlar gelince özet çıkar (özeti Claude yapar).
- Günlük kota sınırını takip et (yükleme pahalı bir işlem).

### 5.5 TikTok
- Resmi API onay gerektirdiği için **Playwright + kalıcı, giriş yapılmış tarayıcı profili** kullanılacak (Deniz bir kere elle giriş yapar).
- Akış: TikTok Studio yükleme sayfasını aç → videoyu yükle → kapağı ayarla → açıklamayı ve hashtag'leri yaz → **"Paylaş"a BASMADAN DUR** → Deniz'e "TikTok hazır, paylaşmayı onayla" bildirimi gönder. Tarayıcı penceresi açık kalsın.
- İstatistik: Studio'nun analytics/içerik sayfasından izlenme ve yorum sayılarını oku.
- **Kırılgan modül:** Seçicileri tek bir config dosyasında tut. Hata olursa ekran görüntüsü alıp bildirimle bildir. Bot tespitini tetiklememek için insan hızında hareket et.

### 5.6 Spotify (Premium var)
- `spotipy` + OAuth. Deniz'in çalma listelerini çek, isimle eşleştir ("chill listemi çal").
- Komutlar: çal/duraklat, sonraki/önceki, ses, karıştır, hangi cihazda çalacağı (PC/telefon), "ne çalıyor".
- PC'de Spotify kapalıysa önce aç, sonra Spotify Connect ile oraya çal.
- Kurulumda Spotify Developer uygulama kurallarını (dev mode kısıtları) güncel olarak kontrol et.

### 5.7 PC güç kontrolü
- **Kapat / uyut / kilitle / yeniden başlat:** PC servisi kendisi yapar (onay sorusuyla: "Emin misin?").
- **Aç (Wake-on-LAN):** PC evde hep **Ethernet** ile bağlı.
  - **Claude Code'un yapacakları:**
    1. PowerShell ile ağ kartının WoL ayarlarını kontrol et ve aç (`Get-NetAdapterAdvancedProperty`, "Wake on Magic Packet"; Aygıt Yöneticisi'nde "Bu cihazın bilgisayarı uyandırmasına izin ver").
    2. Windows **Hızlı Başlatma**'yı kapat (kapalıdan uyanmayı engelliyor).
    3. Ethernet kartının MAC adresini kaydet.
    4. Deniz'e BIOS'ta bakması gereken ayarı tarif et (Tulpar T7: açılışta F2; "Wake on LAN", "Power On By PCI-E/PCIe", "ErP" kapalı olmalı). Deniz bakar, sonucu bildirir.
  - Önce **uykudan** uyandırmayı test et, sonra **tamamen kapalıdan**. Tamamen kapalıdan olmuyorsa varsayılan "kapat" yerine "uyut" olsun.
  - **Röle:** Eski telefon (aynı APK, röle modu) Tailscale üzerinden "wake" isteğini alır ve ev ağına UDP broadcast ile magic packet gönderir (port 9). Ana telefon evdeyse paketi kendisi de doğrudan atabilir.
  - Jarvis otomatik uyku: X dakika komut gelmezse PC'yi uyutsun (ayarlanabilir, varsayılan kapalı).

## 6. Ses

- **Telefonda kayıt:** Bas-konuş butonu (ilk sürüm). İleride uyandırma kelimesi ("Hey Jarvis", Porcupine bedava kişisel katman).
- **STT:** PC açıksa `faster-whisper`. PC kapalıysa Android'in kendi `SpeechRecognizer`'ı.
- **TTS sırası:** ElevenLabs → `edge-tts` → Piper. PC kapalıysa telefonda Android'in kendi TTS'i (Türkçe).
- **ElevenLabs kotasını koru:**
  - Sadece `speak` alanı seslendirilir (kısa özet). Uzun içerik ekranda yazılı kalır.
  - Sık tekrarlanan cümleleri (selamlar, "tamam, bakıyorum", hata mesajları) önbelleğe al.
  - Aylık karakter kullanımını takip et. Kota %90'a gelince otomatik olarak yedeğe geç ve Deniz'e haber ver.
- Ses ayarları (ses ID, hız) config'te olsun.

## 7. Android uygulaması

Ekranlar:
1. **Sohbet:** Mesaj geçmişi, yazı kutusu, büyük mikrofon butonu, cevapları sesli çal/durdur.
2. **Panel:** Son notlar, devamsızlık, yaklaşan ödevler, bugünün takvimi, son video istatistikleri. **Son güncelleme zamanı** her kartta görünsün.
3. **Hızlı işlemler:** PC aç/uyut/kapat, Spotify kontrolleri, "OBS'yi şimdi kontrol et".
4. **Ayarlar:** PC'nin Tailscale adresi, sabah özeti saati, bildirim tercihleri, ses seçimi, **Röle modu** anahtarı (eski telefon için).

Davranış:
- **PC bağlantı durumu** her zaman görünür olsun (çevrimiçi/çevrimdışı).
- **Offline mod (PC kapalıyken):**
  - Panel önbellekten gösterilir ("son kontrol: 3 saat önce").
  - Takvim ve hatırlatmalar tamamen çalışır.
  - Basit sesli komutlar telefonda cevaplanır (ödevler, notlar, takvim, önbellekten).
  - Claude gerektiren komutlar **kuyruğa** alınır ve PC açılınca otomatik gönderilir. İstenirse "PC'yi aç" önerisi sunulur.
- **Röle modu:** Ön plan servisi (foreground service) olarak çalışır. Pil optimizasyonundan muaf tutulmalı. Sadece WoL isteklerini dinler.
- **Güvenlik:** PC servisi sadece Tailscale arayüzünü dinler. Ek olarak paylaşılan bir token ile kimlik doğrulama yapılır (Keystore'da saklanır).
- Bildirim kanalları ayrı olsun: Okul / Takvim / Sosyal medya / Sistem.

## 8. Güvenlik kuralları (zorunlu)

- **Şifreler hiçbir zaman koda, commit'e, log'a veya Claude sohbetine yazılmaz.** Deniz şifreyi bir kere `python -m jarvis.setup_credentials` gibi bir komutla girer, keyring'e kaydedilir.
- `.env`, `storage_state/`, `browser_profiles/`, `*.db`, OAuth token dosyaları ve `google-services.json` → **`.gitignore`**'da olacak. İlk commit'ten önce kontrol et.
- Repo **private** olacak.
- PC servisi `0.0.0.0`'ı dinlemez, sadece Tailscale IP'sini dinler.
- `claude -p`'ye verilen araçlar sınırlı olacak (`--allowedTools`). Rastgele shell komutu çalıştırma izni verilmez.
- Yıkıcı işlemler (PC kapat, yükleme hazırla) onay ister.

## 9. Yapım aşamaları

Her aşama sonunda: çalışan demo + Deniz testi + commit.

| # | Aşama | Kabul kriteri |
|---|---|---|
| 0 | **Kurulum:** repo iskeleti, Tailscale (PC + telefon), FastAPI "hello", `claude -p` köprüsü testi | Telefonun tarayıcısından Tailscale IP'sine istek atılınca cevap geliyor. `claude -p` JSON dönüyor. |
| 1 | **Çekirdek:** Android sohbet ekranı (yazılı), niyet yönlendirici, FCM bildirimleri | Telefondan yazılı komut → cevap geliyor. PC'den bildirim gönderilebiliyor. |
| 2 | **Okul:** Learn (önce Moodle kontrolü) + OBS, zamanlayıcı, değişiklik bildirimleri, panel | "Ödevim var mı" doğru cevap veriyor. Yeni not simüle edilince bildirim geliyor. |
| 3 | **Ses:** mikrofon → Whisper → cevap → ElevenLabs → telefonda çalma, yedek TTS'ler | Telefondan sesli soru → sesli cevap. ElevenLabs devre dışı bırakılınca yedek devreye giriyor. |
| 4 | **Takvim + sabah özeti** | "Yarın ne var" doğru okunuyor. Sabah özeti bildirimi geliyor. |
| 5 | **Spotify + PC güç** (WoL ayarları + BIOS kontrolü dahil) | "Chill listemi PC'de çal" çalışıyor. Telefondan PC uyutulup uyandırılabiliyor. |
| 6 | **YouTube:** private yükleme + kapak, istatistikler, yorum özeti | Test videosu private yükleniyor, kapak doğru. "Son videom kaç izlendi" çalışıyor. |
| 7 | **TikTok:** yükleme hazırlığı (paylaşmadan durur) + istatistik | Video, kapak ve açıklama hazır halde bekliyor, bildirim geliyor. Paylaş tuşuna basılmamış. |
| 8 | **Offline mod + röle modu** | PC kapalıyken uygulama önbellekten cevap veriyor, komut kuyruğa giriyor. Dışarıdan (mobil veri) PC açılabiliyor. |

## 10. Klasör yapısı (öneri)

```
jarvis/
├── server/                  # PC servisi (Python)
│   ├── jarvis/
│   │   ├── api/             # FastAPI route'ları, WebSocket
│   │   ├── router/          # niyet yönlendirici
│   │   ├── brain/           # claude -p köprüsü, session yönetimi
│   │   ├── mcp/             # Jarvis MCP server
│   │   ├── modules/         # obs, learn, youtube, tiktok, spotify, power, calendar
│   │   ├── voice/           # stt (whisper), tts (elevenlabs/edge/piper)
│   │   ├── notify/          # FCM
│   │   ├── scheduler/       # periyodik görevler
│   │   └── storage/         # SQLite modelleri
│   ├── config.example.toml
│   └── pyproject.toml
├── android/                 # Kotlin / Compose uygulaması
├── docs/                    # kurulum notları, BIOS/WoL rehberi
├── .gitignore
└── README.md
```

## 11. Açık sorular / Kurulumda kontrol edilecekler

- [ ] OBS adresi ve sayfa yapısı (Deniz gösterecek)
- [ ] IEULearn Moodle mı? Mobil web servisi açık mı?
- [ ] Tulpar T7 BIOS'unda WoL seçeneği var mı? Tamamen kapalıdan uyanıyor mu?
- [ ] Laptop GPU'su ve faster-whisper için uygun model boyutu
- [ ] `claude -p` abonelik kullanımı ve güncel CLI flag'leri
- [ ] YouTube API projesi: private yükleme kısıtı ve kota (güncel durum)
- [ ] Spotify Developer dev mode kuralları (güncel durum)
- [ ] ElevenLabs aylık karakter kotası ve seçilecek Türkçe ses

## 12. İleride eklenebilecekler (şimdilik kapsam dışı)

- "Hey Jarvis" uyandırma kelimesi
- OBS/Learn kontrolünün telefonda da çalışması (PC kapalıyken bile yeni not bildirimi)
- Yorumlara Claude ile cevap taslağı hazırlama
- Akıllı ev entegrasyonu (SmartThings)
