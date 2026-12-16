# Jarvis test raporu: 16 Aralık 2026

Deniz'in isteği: "tester ol, alt ajanlarla Jarvis'i zorla; yapabildiklerini ve yapamadıklarını listele, mantık hatalarını bul,
100 kat optimizasyon için gerekenleri ve gerçek bir Jarvis olması için yapılması gerekenleri çıkar; farklı modellerden fikir duyayım."

| Ajan | Model | Görev |
|---|---|---|
| Kullanıcı simülasyonu | **Haiku** | 400 doğal Türkçe cümleyi yönlendiriciden geçirdi (yan etkiler sahte) |
| Mantık hatası avı | **Sonnet** | Sunucu kodu + 7 kanıt betiği |
| Performans | **Sonnet** | Gecikme ölçümü (log, veritabanı salt okunur, benchmark) |
| Vizyon + istemciler | **Opus** | "Gerçek Jarvis" boşluk analizi + Android/HUD kod incelemesi |
| Birleştirme + doğrulama | Opus (ana oturum) | Mevcut testleri koştu, ajan bulgularını tek tek yeniden üretti |

Fable kullanılmadı (CLAUDE.md: pahalı). Hiçbir ajan canlı servise komut göndermedi; ışık, güç, uygulama ve Claude/Gemini
çağrıları sahteydi. Kod değiştirilmedi. Ajan betikleri: `%TEMP%\claude\s\013315481773\scratchpad\` (geçici).

**"✔ doğrulandı"** = ana oturum kodu çalıştırarak ya da satırı okuyarak yeniden üretti. **"olası"** = koddan çıkarım, betikle denenmedi.

---

## 0. Kısa özet

- **Durum:** Jarvis bugün hızlı ve Deniz'e iyi oturmuş bir **komut asistanı**: okul, PC, ışık, müzik, ekran ajanı.
  9 test paketinin hepsi geçiyor (422 kontrol, 0 hata). Yönlendirici 400 cümlenin **%89'unu doğru** işledi.
- **En tehlikeli 5 hata:**
  1. "evet", dakikalar önce sorulmuş "bilgisayarı kapat" onayını, arada başka komutlar olsa bile çalıştırıyor.
  2. "ekranı kapat" bilgisayarı kapatma onayı soruyor.
  3. Bilgisayar ajanı, yazdığı metindeki satır sonuyla **onaysız mesaj gönderebilir**. `win+r` ve "Evet"/"Tamam" düğmeleri de risk denetiminden kaçıyor.
  4. "ceviz" kelimesi "Jarvis" sayılıyor.
  5. Aynı anda gelen iki istek, ajana **yanlış görevi** verdirebiliyor.
- **Yavaşlığın kaynağı** (ölçüldü, kod değil zincir):
  - Claude'a giden soru: ortanca **5,6 sn**, uçtan uca **~7,9 sn**. Yerel komut ~2,3 sn, ışık 5–9 sn.
  - Hiçbir adım akış yapmıyor; her şey sırayla bekliyor. Beyin her soruda yeniden başlatılan bir **Opus** süreci.
- **"100 kat":**
  - Uçtan uca 100 kat **yok**; yönlendirici zaten 0,04 ms.
  - 100 katı veren tek şey **Claude'a hiç gitmemek**: Claude'a giden bir komutu yerelde yapmak 5,6 sn → ~50 ms.
  - Diğer bileşen kazanımları: sık cevapların sesi önceden üretilirse 1 sn → 10 ms; ışık API'yle 5 sn → 0,2 sn.
  - Gerçekçi hedef: yerel komut **~0,7 sn**, Claude'a giden soruda ilk ses **~2 sn**.
- **Gerçek Jarvis'e uzaklık:** ortalama **1,9 / 5**. Üç büyük engel var:
  1. Beyin **kör ve unutkan**: Claude'a çıplak cümle gidiyor, bağlam ve hafıza yok.
  2. **Yavaş.**
  3. **PC'ye bağımlı**: PC kapalıyken telefon dilsiz.

---

## 1. Yapabildikleri / yapamadıkları

### Yerelde (modelsiz, milisaniyeler içinde) yapabildikleri
| Alan | Örnekler |
|---|---|
| Bilgi | saat, tarih, hava (bugün/yarın, yağmur, derece), "ne yapabilirsin" |
| Okul | ödevler (ders ders, açık test durumu), notlar, devamsızlık, takvim, sabah özeti, ödev sayfalarını aç |
| Işık | aç, kapat, kıs, artır, yüzde, durum |
| Ses | sistem sesi aç/kıs/kapat/sessize al/yüzde |
| PC | kilitle, uyut (anında); kapat, yeniden başlat (onaylı); iptal; WoL; modlar (oyun, iyi geceler, günaydın, Güzin film/oyun/acil) |
| Uygulama/web | uygulama aç/kapat/öne getir, siteler, alan adına git, klasörler, Windows ayarları, Steam oyunları, Google ve YouTube araması |
| Pencere | monitöre yerleştirme ("Spotify'ı yan monitöre", "önüme Chrome"), masaüstünü göster, ekran görüntüsü |
| Müzik | Spotify çal/durdur/sonraki/önceki/ses/karıştır/ne çalıyor/aktar (sadece PC) |
| Zaman | "10 dakika sonra uyar", "saat 15:30'da hatırlat", zamanlayıcı durumu/iptal |
| Ajan | çok adımlı ekran görevleri (Gemini + UIA), Esc×2 ile durdurma, riskli adımda onay |

### Yapamadıkları (Haiku yönlendiricide denedi: ya Claude'a gidiyor ya özellik hiç yok)
| Eksik | Not |
|---|---|
| Alarm kurma, **tarihli/tekrarlı hatırlatma** ("yarın 9'da", "her gün 8'de su") | özellik yok |
| Takvime etkinlik ekleme | sadece okuma var |
| E-posta okuma/gönderme, mesaj gönderme | yok |
| Not alma, yapılacaklar listesi, "bunu hatırla" | yok |
| Hesap makinesi, birim çevirme, döviz, haber, trafik, çeviri | Claude'a gidiyor (Claude'un aracı yok; web erişimi de yok) |
| Wi-Fi/Bluetooth aç-kapat | sadece ayar penceresini açıyor |
| **Bağlam:** "onu kapat", "biraz daha", "aynısını yap", "geri al" | Claude'a gidiyor, Claude da önceki yerel komutu bilmiyor |
| PC kapalıyken herhangi bir şey | telefon dilsiz (Aşama 8 yapılmadı) |
| Konuşurken sözünü kesme | Jarvis konuşurken dinlemiyor |

### Haiku'nun 400 cümlelik sonucu
✅ 355 doğru · ❌ 12 yanlış eşleşme · ⚠️ 30 kaçırıldı (yerelde yapılabilecekken Claude'a gidiyor) · 🔁 3 bağlam gerekiyor.

**Kaçırılanlardan örnekler** (hepsi Claude'a gidiyor, yani +5 sn ve kota):

| Alan | Örnek cümleler |
|---|---|
| Kibar biçim | "ışığı açar mısın", "ışığı artırabilir misin" |
| Yazıyla sayı | "ışığı yüzde otuz yap", "sesi yüzde otuz yap", "yirmi beş dakikalık sayaç kur" |
| Ondalık / kesir | "1,5 saat sonra uyar" (normalize virgülü bölüyor), "bir buçuk saat sonra" |
| Ek almış hali | "zamanlayıcıyı iptal et" |
| Kısa biçim | "ses kapat" |
| Hava | "yarın kar yağar mı", "bu akşam şemsiye almalı mıyım", "dışarı sıcak mı" |
| Spotify / müzik | "Spotify'da çalan ne", "müzik sesini kıs" |
| Okul | "kaç testim var" |

---

## 2. Mantık hataları (önem sırasıyla, birleştirilmiş)

### Kritik / yüksek

| # | Hata | Yer | Kanıt |
|---|---|---|---|
| 1 | **"evet" eski güç onayını çalıştırıyor.** "bilgisayarı kapat" → "saat kaç" → "hava nasıl" → "evet" = `power kapat`. Sürekli dinlemede Claude'un sorusuna verilen "evet" 60 sn içinde PC'yi kapatır. | `modules/pc.py:125-136`, `intents.py:1132` | ✔ doğrulandı |
| 2 | **"ekranı kapat" bilgisayarı kapatma onayı soruyor** (monitör kastediliyor). Hata 1 ile birleşince tehlikeli. | `intents.py:327` `_PC_ADI` içinde "ekranı" | ✔ doğrulandı |
| 3 | **Ajanın risk kapısı delik.** `type` eylemi hiç denetlenmiyor ve metindeki `\n` Enter'a basıyor: WhatsApp Web/Discord/Gmail'de **onaysız gönderim**. `win+r`, `alt+f4`, `ctrl+w` riskli sayılmıyor. "Evet/Tamam/OK" düğmeleri riskli sayılmıyor (silme diyaloğunun "Evet"i geçer). Ekrandaki metin modele komut verebilir (prompt injection). `open_url` da denetimsiz. | `agent/core.py:244-257`, `RISKY_KEYS:76`, `winio.py:241` | ✔ doğrulandı (kod) |
| 4 | **Eşzamanlı istekte ajana yanlış görev.** `route()`, metni ve `phone` bayrağını modül genelindeki `_original` sözlüğüne yazıyor. İstekler `asyncio.to_thread` ile paralel koşuyor. Sonnet'in betiği: telefondan "not defteri aç ve … yaz" işlenirken gelen "saat kaç" → `agent.start('saat kaç')`. | `intents.py:697, 713, 830, 964, 983, 1185` | ✔ kod + betik |
| 5 | **"ceviz" = "Jarvis".** `_NAME` deseninde `r?` isteğe bağlı: "ceviz kırmak lazım" hitap sayılıyor, "kırmak lazım" Claude'a gidiyor. "gaviz", "çavız" da aynı. | `voice/wake.py:18` | ✔ doğrulandı |
| 6 | **Ajan çok kolay başlıyor.** "chrome aç please" ajanı başlatıyor (`rest .{4,}`); "bilgisayarda ne var" ve "ekranda ne yazıyor" gibi **sorular** fare/klavyeyi alan göreve dönüşüyor. Claude'un `computer_task` cevabı da onaysız ajan başlatıyor (olası; sürekli dinleme + "ceviz" ile birleşir). | `intents.py:698-714`, `api/app.py:268-275` | ✔ ilk ikisi / olası |

### Orta

| # | Hata | Yer | Kanıt |
|---|---|---|---|
| 7 | **Sabah özeti PC soğuk açılınca hiç gitmiyor.** `misfire_grace_time=3600` sadece servis çalışırken kaçan iş için geçerli; servis 07:50'de başlarsa 07:30 işi ertesi güne kurulur. `hud_on_login=false` olduğu için yedek yol da yok. Uykudan uyanmada tolerans çalışıyor. | `scheduler/jobs.py:53` | ✔ betik (Sonnet) |
| 8 | **YouTube olumsuzluk/kapatma bilmiyor.** "YouTube'u kapat" "kapat" araması açıyor. "YouTube'u açmasana" ve "YouTube'da ne izleyebilirim" için de arama yapıyor. | `intents.py:421-424` | ✔ doğrulandı |
| 9 | **"Spotify'ı aç" uygulamayı açmıyor,** müziği devam ettiriyor. | `intents.py:551` | ✔ doğrulandı |
| 10 | **"sesi yüzde 30 yap" Spotify sesini değiştiriyor,** sistem sesini değil (sistem sesi için "bilgisayarın" demek gerekiyor). | `intents.py:555` vs `:790` | ✔ doğrulandı |
| 11 | **Birleşik komut yutuluyor.** "ışığı aç, sonra müziği çal" → Spotify'da "ışığı aç sonra müziği" aranıyor. "kapıyı çal", "telefonumu çal" da Spotify araması. | `intents.py:560` | ✔ doğrulandı |
| 12 | **"sessize al" ve "sessizden çıkar" aynı tuş** (mute aç/kapa). Zaten sessizdeyken "sessize al" sesi açar. | `intents.py:787-799` | ✔ betik (Sonnet) |
| 13 | **IEULearn boş/bakım sayfası → tüm ödevler "Yeni ödev" diye tekrar bildirilir.** Boş liste hata sayılmıyor; OBS'te de benzeri var. | `modules/school.py:82-109` | ✔ betik (Sonnet) |
| 14 | **HUD sessizce sağırlaşıyor (1).** `playing = audio`, `play()` çağrısından önce atanıyor. Autoplay reddinde `onended`/`onerror` gelmiyor, dinleme Space/Esc'e kadar ölü. Açılış selamı tam bu yoldan geçiyor. | `hud/index.html:353-360` | ✔ kod |
| 15 | **HUD sessizce sağırlaşıyor (2).** `sendSegment` tüm hataları yutuyor; STT 503 verirse ya da servis kapanırsa HUD "Dinliyorum" yazıp hiçbir şey duymuyor. | `hud/index.html:442-448` | kod (Opus) |
| 16 | **Android: herhangi bir 401 eşleşmeyi siliyor;** yeniden eşleşmek PC'de terminal ister. Keystore bir kez çözemezse de olur. | `MainViewModel.kt:118-124` | ✔ kod |
| 17 | **Android: JSON çözme hatası uygulamayı çökertiyor** (`SerializationException` yakalanmıyor). | `JarvisApi.kt:282,289` | kod (Opus) |
| 18 | **Android: Tailscale kopukken "PC uyuyor" diyor;** 26 gün böyle kaldı, kimse fark etmedi. | `JarvisRoot.kt:138-151` | kod (Opus) |
| 19 | **Sürekli dinlemede yanlış tetikleme GPU kuyruğunu dolduruyor.** 19:44–19:47 arası ~20 kısık parça (−48 dB) Whisper'a gitti; gerçek komut arkada bekleyebilir. | `hud/index.html:409-417`, `stt._lock` | log (Sonnet perf) |
| 20 | **TTS ağ çağrısı genel kilidin altında:** bir ElevenLabs isteği sürerken diğer bütün sesler bekliyor. | `voice/tts.py:190-205` | ✔ kod |
| 21 | **Claude oturumu sınırsız büyüyor** (`--resume` hep aynı oturum): zamanla yavaşlar, kotayı daha çok yer. | `api/app.py:253` | ✔ kod |

### Düşük (kısa liste)

| Hata | Yer |
|---|---|
| "saat 12 30 yarın toplantıyı hatırlat" → "yarın" yok sayılıyor; ayrı yazılmış "da" hatırlatma metnine sızıyor | `intents.py:946-984` |
| "hafta sonu" Pazar günü Pazartesi'yi de getiriyor | `calendar.py:193` |
| Çıpasız ödev/not kalıpları: "ödevlerim hakkında mail yaz" → ödev listesi okunuyor | `intents.py:1117,1122` |
| Alan adı: "example.company" → example.com | `commands.py:39` |
| `apps.NEVER_CLOSE`'ta `msedge.exe` yok: "Jarvis'i kapat" HUD'u kapatabilir; "chrome kapat" tüm pencereleri onaysız kapatır | `agent/apps.py:29` |
| Zamanlayıcılar bellekte (bilinen karar) ve göreli süreli: uyku sonrası kayar | `commands.py:218` |
| `load_config()` her çağrıda TOML okuyor; config'te yazım hatası olursa her istek çöküyor, son geçerli yedek yok (olası) | `config.py:257` |
| SQLite'ta WAL/`busy_timeout` yok; KV oku-değiştir-yaz kilitsiz (olası) | `storage/db.py` |
| Işık, Control Center, Spotify ve ajan farklı kilitlerle aynı fareyi kullanıyor; ışık güvenilmezliğinin bir kısmı bundan olabilir (olası) | `smartthings/control_center/spotify` |
| `/api/status`, Wi-Fi'dayken her çağrıda PowerShell başlatabilir (WoL sonucu `None` önbelleğe alınmıyor, olası) | `api/app.py:149` |
| `debug_keep_audio` açıkken hitap edilmeyen ses de diske yazılıyor (varsayılan kapalı) | `api/app.py:307` |
| Android: arka planda 5 sn'de bir sağlık döngüsü; ses odağı/arama/kulaklık kopması dinlenmiyor; JBL bağlıyken kayıt telefon mikrofonundan; eski onay bildirimi kapanmıyor; Güzin eşleşmesi `contains` | `MainViewModel`, `Player`, `Recorder`, `Notifications`, `MessageWatcher` |

### Test kapsamı boşlukları (ana oturum)
Hiç testi olmayan modüller:
- **API uç noktaları ve `auth.py`** (kimlik doğrulama)
- `calendar.py`
- `stt.py`, `tts.py`, `speech_text.py`
- `service.py` (gözetmen)

Yönlendirici testlerinde **olumsuz vaka** yok: "ekranı kapat", "YouTube'u kapat", "ceviz", "ödevlerim hakkında mail yaz". Bu rapordaki hataların çoğu tam bu türden.

---

## 3. Performans ve "100 kat"

### Ölçümler (Sonnet, gerçek log + veritabanı)

| Ne | Sonuç |
|---|---|
| Yönlendirici `route()` | ortanca **0,04 ms**, p99 3,4 ms. Darboğaz değil. |
| Whisper STT (170 gerçek kayıt) | ortanca **407 ms**, p90 594 ms |
| Claude'a giden soru (DB, 39 kayıt) | ortanca **5,6 sn**, p90 7,5 sn, en kötü 13,7 sn, en iyi 3,4 sn |
| Işık komutu | 2,5–6,9 sn (arayüz otomasyonu) |
| edge-tts (yedek) | 2,2–3,0 sn; her çağrıda yeni bağlantı açılıyor |
| PowerShell başlatma | ~210 ms (her ışık/Spotify çağrısında) |
| Ajan adımı | ortanca 5 sn/adım |
| Claude'a giden mesaj payı | genelde %22; **son 6 günde %40**. Claude'a gidenlerin bir kısmı yerel komut: 6 ajan, 3 yerleşim, 1 hava. |
| Kaynak | Python ~150 MB, VRAM 4,3/8 GB, boşta CPU %2: sorun yok |

### Gecikme bütçesi ("konuşma bitti → Jarvis konuşmaya başladı")

| Adım | Yerel komut | Claude'a giden soru |
|---|---|---|
| VAD sessizlik eşiği | 0,8 sn | 0,8 sn |
| Whisper | 0,4 sn | 0,4 sn |
| Yönlendirici / Claude | ~0 | **5,6 sn** |
| TTS (önbellek yoksa) | 1,0 sn | 1,0 sn |
| Çalma başlangıcı | 0,1 sn | 0,1 sn |
| **Toplam** | **~2,3 sn** | **~7,9 sn** |

Bütün zincir seri. Claude cevabı bitmeden TTS başlamıyor. Telefon ayrıca zarf (envelope) için ayrı istek atıp onu da bekliyor.

### Plan: en çok kazandıran değişiklikler

**Hızlı kazanımlar (saat–gün)**

| # | Değişiklik | Kazanç |
|---|---|---|
| 1 | Her aşamanın süresini ölç (stt/route/brain/tts ms) ve logla; `/api/voice/status`'ta p50/p90 göster | ölçmeden iyileştirme doğrulanamaz |
| 2 | **Dolgu/onay sesi:** Claude'a gidildiğinde 0,5 sn içinde önceden üretilmiş "Bir bakayım." çal | algılanan gecikme 7,9 → ~1 sn |
| 3 | Sık cevapları önceden seslendir ("Tamam", "Işık yüzde N", ders adları) | TTS 1 sn → 10 ms (**100 kat**, o adımda) |
| 4 | TTS'i cevap belli olur olmaz arka planda başlat; telefonda zarfı paralel al | −0,2–0,4 sn |
| 5 | Claude modeli: sesli sorularda Opus → Sonnet/Haiku, "detaylı düşün" denince Opus | 5,6 → ~2–3 sn (tahmin). **Deniz'in kararı** |
| 6 | Claude oturumunu sınırla (N tur / 30 dk) ya da durumsuz çağır, geçmişi Jarvis versin | büyüyen gecikme durur |
| 7 | VAD sonu 800 → ~500 ms; kısık parçaları Whisper'a göndermeden at | −0,3 sn; GPU kuyruğu temizlenir |
| 8 | Whisper `beam_size` 5 → 1 (kısa komutta) | −0,1 sn |
| 9 | TTS kilidini sadece önbellek kısmına daralt | eşzamanlı bekleme biter |

**Orta (gün–hafta)**

| # | Değişiklik | Kazanç |
|---|---|---|
| 10 | **Anlamsal yönlendirici:** küçük çok dilli gömme modeli (CPU, ~10 ms) + Claude'un `run` çevirilerinden öğrenme. Sadece yan etkisiz/geri alınabilir niyetler. | Claude'a giden komutlarda 5,6 sn → ~50 ms (**100 kat**) + kota |
| 11 | Kalıcı Claude süreci (`--input-format stream-json` / Agent SDK) | −0,5–1 sn |
| 12 | Token akışı + cümle cümle ElevenLabs akışı; JSON şeması yerine satır protokolü (`SPEAK:` / `RUN:` / `TASK:`) | Claude yolunda ilk ses **~1,5–2,5 sn** |
| 13 | İyimser onay: ışıkta önce "Tamam" de, işi paralel yap, başarısızsa düzelt | ışık algısı 5–9 → ~1 sn |
| 14 | Ajan: tek yanıtta birden çok eylem, olay tabanlı bekleme, Claude → ajan çift turunu kaldır | adım 5 → 2–3 sn |

**Büyük (hafta+)**

| # | Değişiklik | Kazanç |
|---|---|---|
| 15 | Tek WebSocket/SSE kanalı (ses yukarı, metin+ses parçaları aşağı) | akışı mümkün kılar |
| 16 | **Işığı SmartThings API'ye taşı** (yeni kişisel token'lar 24 saatlik; kalıcı yol OAuth, kurulumda doğrula) | 5 sn → 0,2 sn (**~25 kat**), kilitliyken de çalışır. **Deniz'in kararı** |
| 17 | Yerel küçük LLM (Qwen3-4B Q4, llama.cpp): komut çevirisi | o dilimde ~8 kat; VRAM sıkışır |
| 18 | Kısmi Whisper sonucuyla spekülatif başlatma | −0,3–0,8 sn |

**Hedef:**
- yerel komut 2,3 → **~0,7 sn**
- Claude'a giden soru 7,9 → ilk ses **~2 sn**
- ışık 5–9 → **~1 sn** algılanan, API'yle 0,3 sn gerçek
- Claude'a giden komutların yerelde yapılması → **100 kat**

---

## 4. Gerçek bir Jarvis için (Opus'un analizi + diğer modellerin katkısı)

### Puan tablosu (0–5)

| Boyut | Puan | Neden |
|---|---|---|
| Doğal sürekli konuşma | 2 | hitap + 8 sn takip var; söz kesme, akış yok; telefon bas-konuş |
| Bağlam / kısa süreli hafıza | **1** | yönlendirici cevapları Claude'a girmiyor; "onu", "biraz daha", "geri al" yok |
| Uzun süreli hafıza | **1** | Deniz hakkındaki bilgiler config'e dağınık; beyin bilmiyor; "bunu hatırla" yok |
| Proaktiflik | 2 | sabah özeti, okul farkları, Güzin acil var; "şimdi söylemeli miyim, nerede?" kararı veren merkez yok |
| Her yerde olma | 2 | PC kapalıyken telefon dilsiz; kulaklık/yan tuşla açma yok |
| Araç kullanımı / ajanlık | 3 | PC komutları zengin; beynin hiç aracı yok (`--tools ""`, MCP klasörü boş), web yok, yazma araçları yok |
| Ev otomasyonu | **1** | tek ışık, fareyle; kilitliyken çalışmıyor |
| Kişilik / ses | 2 | iyi ses ve HUD; persona yok, cevaplar tek kalıp, gece modu yok |
| Güvenilirlik | 3 | gözetmen, iki hesap, yedekler; zamanlayıcılar bellekte, HUD sessizce sağırlaşıyor |
| Güvenlik / gizlilik | 3 | temel sağlam; ses kimliği yok, ajan açıkları, "ceviz" |
| Öz-bakım | 2 | log + hata bildirimi; sağlık kontrolü, gecikme ölçümü, telefon bağlantı izleme yok |
| Çoklu cihaz senkronu | 2 | tek veritabanı; canlı itme yok, HUD geçmiş göstermiyor |

**Ortalama ~1,9 / 5.**

### Eksikler ve tasarım (önem sırasıyla)

1. **Diyalog çekirdeği (S–M), ilk iş.** Yeni `brain/context.py` her çağrıya en çok ~300 token'lık bir bağlam başlığı ekler:
   - tarih/saat
   - kanal (PC sesli / telefon yazılı)
   - PC başında mı
   - öndeki pencere
   - sonraki 2 etkinlik
   - en yakın ödev
   - ışık seviyesi
   - **son 6 tur (yönlendirici dahil)**

   Yeni `dialog.py` şunları tutar:
   - **varlık yuvaları:** son uygulama, monitör, ışık, liste, zamanlayıcı
   - **tek bekleyen-soru durum makinesi:** güç, ajan, paylaşım ve "iptal" anlamlarının hepsi tek yerde, süreli; başka komut gelince düşer. Hata 1 ve 4 kökten çözülür.
   - **geri al yığını**

   Claude `--resume`'suz, durumsuz çağrılır; geçmişi Jarvis verir. Sonra "onu da kapat", "aynısını yan monitöre", "biraz daha", "geri al" çalışır.
2. **Gecikme (S→L):** bölüm 3.
3. **Anlamsal yönlendirici (M):** bölüm 3 madde 10. Güç, ajan ve paylaşım asla anlamsal eşleşmeyle çalışmaz.
4. **Güvenlik (S; ses kimliği M):**
   - ajan `type`+`\n`
   - `open_url` kapısı
   - tuş/düğme listeleri
   - "ceviz"
   - Claude kaynaklı `computer_task`'ta onay
   - **ses kimliği:** SpeechBrain ECAPA; güç, ajan, gönderme ve ayar niyetleri sadece Deniz'in sesiyle ya da telefon onayıyla çalışır; takip penceresi sadece Deniz'in sesini kabul eder
   - hassas pencerelerde (WhatsApp, OBS, banka) Gemini'ye ekran görüntüsü gitmesin (ücretsiz katman şartları). **Deniz'in kararı.**
5. **Beyne sadece okuma araçları (M):** brief §3.3'teki MCP sunucusu:
   - araçlar: `odevler`, `takvim`, `notlar`, `devamsizlik`, `hava`, `hafiza_ara`, `gecmis`, `on_pencere`
   - web araması da eklenir; web içeriği kullanılan turda `run`/`computer_task` yok sayılır (enjeksiyon kapısı)
   - "Bu hafta en yoğun günüm hangisi", "Java finalinden kaç almam lazım", "dolar kaç" cevaplanır.
6. **Uzun süreli hafıza (M):**
   - `memory` tablosu: kişi, tercih, alışkanlık, hedef
   - komutlar: "bunu hatırla", "hakkımda ne biliyorsun", "unut"
   - haftada bir "şunları öğrendim, doğru mu?"
   - gizli bilgi süzgeci
   - yol haritasındaki **kuyruk 7 "tanışma soru-cevabı" bu tabloyu doldurur**
7. **Proaktif kâhya (M):** `notify/deliver.py`, olay(önem, metin, son geçerlilik) → politika:
   - PC başında ve oyunda değilse PC'den sesli
   - değilse telefon
   - gece sessiz
   - tekrar bastırma

   Deniz'e özel ilk olaylar:
   - derse çıkış hatırlatması
   - devamsızlık riski
   - yarın teslimi olan ödev (20:00)
   - CPU sıcaklığı
   - "24 saattir takvim senkronu yok: telefonun Tailscale'i kopmuş olabilir"
8. **Her yerde (M–L):**
   - telefonda son panel/özet/mesaj önbelleği
   - Tailscale teşhis şeridi
   - Hızlı Ayarlar kutusu + yan tuş
   - JBL mikrofonu
   - PC kapalı modu: cihaz üstü tr-TR STT/TTS + 10 komutluk mini yönlendirici + Claude kuyruğu
9. **Ses ön ucunu servise taşı (L):**
   - openWakeWord ("hey jarvis" modeli hazır) → Silero VAD → Whisper sadece hitaptan sonra
   - TTS'i servis çalar → yankı giderme ve **söz kesme**
   - global bas-konuş kısayolu
   - tam ekran oyunda dinleme kısılır
   - HUD sadece ekran olur (SSE)
10. **Yazma araçları (M):**
    - takvime ekleme (telefon `CalendarContract`, onaylı)
    - yapılacaklar
    - ajanın "sor ve devam et" adımı
    - web işleri ekran görüntüsü yerine Playwright + erişilebilirlik ağacıyla
    - dosya işleri
11. **Öz-bakım (S–M):** "kendini kontrol et" şunlara bakar:
    - Whisper CUDA'da mı
    - ElevenLabs kredisi
    - iki token
    - Gemini 429
    - FCM
    - telefonun son görülmesi
    - Learn/OBS
    - yedek yaşı
    - gecikme p50/p95

    Sabah özetine sadece sorun varsa bir satır eklenir.
12. **Kişilik (S):**
    - kısa persona kartı: sakin, kuru espri, "Deniz" diye hitap
    - hızlı cevaplara 3–4 varyant (önbellek sayesinde krediyi bir kez yer)
    - gece modu (kısık, kısa, müziksiz)

### Sıralı ilk 10 adım (birleşik öneri)

| Adım | Ne | Çaba |
|---|---|---|
| 1 | **Güvenlik düzeltmeleri:** hata 1–6 + 401 eşleşme silme | S, birkaç saat |
| 2 | **Ölç + hızlı kazanımlar:** aşama süreleri, dolgu sesi, önden TTS, HUD sağırlaşma düzeltmeleri (hata 14, 15) | S |
| 3 | Yönlendirici olumsuz vakaları + kaçırılan 30 söyleyiş (bölüm 1) | S |
| 4 | **Diyalog çekirdeği** (bağlam başlığı, yuvalar, bekleyen-soru makinesi, geri al, durumsuz Claude) | M |
| 5 | Beyne okuma araçları (MCP) + web | M |
| 6 | Uzun süreli hafıza + kuyruk 7 tanışma | M |
| 7 | Anlamsal yönlendirici + Claude çevirilerinden öğrenme | M |
| 8 | Telefon dayanıklılığı (Tailscale teşhisi, önbellek, hızlı giriş, JBL) | S–M |
| 9 | Kâhya + "kendini kontrol et" | M |
| 10 | Ses ön ucu servise (wake word, söz kesme), sonra yazma araçları ve SmartThings API | L |

---

## 5. Farklı modellerin farklı fikirleri

**Haiku (kullanıcı gözü):** pratik, yönlendirici odaklı.
- "ekranı kapat" ayrı bir niyet olsun (monitörü kapat).
- "Spotify'ı aç" uygulamayı açsın.
- "sesi yüzde N" varsayılan olarak sistem sesi olsun.
- Virgül, "sonra" ve "ve" ile bölünen birleşik komutlar parça parça yönlendiriciden geçsin.
- Yazıyla sayılar ve ondalık ("1,5 saat") anlaşılsın.
- Son yerel komut saklansın; "biraz daha" ve "onu kapat" buna göre çalışsın.

**Sonnet (sağlamlık gözü):**
- İstek başına bir `RequestContext` nesnesi; global durum kalmasın.
- **Tek bekleyen-onay durum makinesi.**
- **Ajana sert izin listesi.** Riskli eylem kararı modele bırakılmasın.
- **Tek global arayüz otomasyonu kilidi** (fareyi tek iş kullansın).
- Kalıcı zamanlayıcılar + açılışta "kaçan var mı" kontrolü.
- **Dış veri için akıl sağlığı katmanı:** boş ya da şüpheli azalmış sonuç = hata, değişiklik değil.

**Sonnet (performans gözü):**
- "Önce **algılanan** gecikmeyi öldür": 0,5 sn içinde onay sesi.
- Beyni katmanla: regex → yerel küçük model → hızlı bulut modeli (kalıcı süreç) → Opus sadece zor işte.
- Yanlış tetiklemeyi azalt; hoparlör referanslı yankı giderme.
- Ajanı "yavaş yol" diye açıkça tasarla: "yapıyorum, ~30 sn" de, ilerlemeyi HUD'da göster.

**Opus (en cesur 5 fikir):**
1. **Gece vardiyası, Jarvis kendini geliştirir.** Gece boşa giden Claude penceresinde günün "Claude → komut" çiftlerinden `intents.py` + test yaması yazdırılır, ayrı dalda testler koşulur. Sabah özetinde "6 yavaş söyleyişi yerel yaptım, birleştireyim mi?" denir. Deniz'in elle yaptığı döngünün otomasyonu.
2. **"Bunu" diyebilmek.** Öndeki pencere ve Chrome adresi UIA ile okunur (ekran görüntüsüz). Learn'de ödev açıkken "bunun teslimi ne zaman", "bunu yan monitöre at", "bu sekmeyi yarın hatırlat".
3. **Devamsızlık ve not simülatörü.** "Bugün Java'yı asarsan sınıra 2 saat kalır", "finalden 58 alırsan geçersin". Yerel ve sayısal; özette sadece risk varsa bir satır.
4. **WhatsApp'a API'siz ve içerik okumadan cevap.** Güzin bildiriminin "Yanıtla" eylemi saklanır. "Güzin'e 'beş dakikaya geliyorum' yaz" → metin sesli geri okunur → telefonda Evet → bildirimin kendi eylemiyle gönderilir.
5. **Ses seni takip eder.** PC boşta + telefon ev Wi-Fi'sinde + JBL bağlı ise duyurular JBL'e geçer. Uzun bir cevabın ortasında kalkılırsa kalan kısım telefondan devam eder.

---

## 6. Deniz'in kararını bekleyenler

| Karar | Seçenekler |
|---|---|
| Beyin modeli | Opus'ta kalsın mı, sesli sorularda Sonnet/Haiku + gerektiğinde Opus mu? (en büyük tek hız kazancı) |
| Işık | arayüz otomasyonunda mı kalsın, SmartThings API (OAuth) mi? |
| İyimser onay | ışıkta önce "Tamam" deyip başarısızsa sonradan düzeltmesi kabul mü? |
| Yeni paketler | openWakeWord, onnxruntime/gömme modeli, speechbrain, sounddevice |
| Gemini'ye ekran görüntüsü | hassas pencerelerde gitmesin mi, ücretli katmana mı geçilsin? |
| Proaktif öneriler / akıllı ev | 13 Kas'ta seçilmemişti; şimdi isteniyor mu? |
| Ses kimliği | güç/ajan komutları sadece Deniz'in sesiyle mi çalışsın? |
