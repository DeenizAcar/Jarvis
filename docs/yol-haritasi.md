# Jarvis yol haritası: Deniz'in senaryosu (13 Kasım 2026)

Planlama bu senaryoya göre yapılır. brief.md'deki aşamalar (5–8) hâlâ geçerli; aşağıdaki
"eksikler" onlara eklenir ya da sıralarını değiştirir.

## 1.0: hedef senaryo

> **Deniz:** Jarvis, günaydın, özetleri ver.
>
> **Jarvis:** Selam Deniz. Claude uygulamasına selam mesajı yazıldı.
> **Seçim Sende:** TikTok son videosu … izlendi, … beğeni, … yorum; YouTube son videosu … izlendi, … beğeni, … yorum.
> **Nedenmiş:** TikTok son videosu …; YouTube son videosu ….
> Sonraki videoların konuları belirlendi, masaüstünde duruyor. Onaylarsan Claude'a vereyim, yapmaya başlasın.

("Seçim Sende" ve "Nedenmiş" Deniz'in iki hesabı; ayrıntı aşağıda "Video hattı".)
>
> **Deniz:** Tamam, konular güzel. Claude'a gönder, bitince paylaş.
>
> **Jarvis:** Tamamdır.
>
> **Deniz:** Ödevlerim ne durumda?
>
> **Jarvis:** Deniz, İngilizce hafta 8 ödevlerin bekliyor *(PC'de onları açar)*. Görsel programlama dersi
> için ödev var. Yapay zekâ dersinin sunumu yaklaşıyor (… gün var).

### Senaryodaki parçalar ve durumları

| # | Parça | Durum | Nerede yapılır |
|---|---|---|---|
| 1 | "Günaydın, özetleri ver" sesli komutu | ✅ var (`sabah özeti`, `günün özeti`); "günaydın" kalıbı eklenecek | yönlendirici |
| 2 | Sabah Claude'a otomatik selam mesajı: 5 saatlik pencereyi erken başlatır | 🆕 küçük | zamanlanmış `claude -p` (haiku) |
| 3 | TikTok son video (2 hesap): izlenme / beğeni / yorum | ✅ 14 Kas (iki hesap bağlı) | TikTok Studio (Playwright, hesap başına profil) |
| 4 | YouTube son video (2 kanal): izlenme / beğeni / yorum | ⏳ Aşama 6 → V1 | YouTube Data API |
| 5 | Hesap başına rapor (Seçim Sende, Nedenmiş) | 🆕 V1 | sabah özeti |
| 6 | Sonraki konular: hikâyede A/B oy sayımı, Nedenmiş'te 4–5 aday soru → masaüstü dosyası | 🆕 V2–V3 | yorumlar + arama önerileri + Claude |
| 7 | Onaylanınca Claude'a verip videoları **yaptırma** | 🆕 V4 | `claude -p`, cwd `C:\GitHub\SecimliTiktok` |
| 8 | "Bitince paylaş" | 🆕 karar: tamamen otomatik (brief §2.3 bu akış için kalktı) | video hattı |
| 9 | Özet sesli komutla değil sabah kendiliğinden de gelir | ✅ var (08:00 bildirimi + PC açılış özeti) | |
| 10 | "Ödevlerim ne durumda": ders ders, insan gibi cevap | ✅ (13 Kas) | yönlendirici + okul modülü |
| 11 | Ödevleri PC'de açma | ✅ (13 Kas) | IEULearn ödev linkleri → PC tarayıcısında aç |
| 12 | Sunum gibi IEULearn'de olmayan teslimler ("… gün var") | ✅ (13 Kas) | takvimdeki "sunum/proje/sınav/teslim" etkinlikleri + ödev listesi birleşir |

### İş kuyruğu ("devam" = sıradaki ilk ⏳ adım)
Her adım **yeni bir sohbette** başlar; sonunda Deniz test eder, geçince commit (+ push). Deniz "devam"
derse ayrıca açıklama beklemeden sıradaki ⏳ adıma başla; bitince bu listede ✅ yap.

| # | Adım | Durum |
|---|---|---|
| 1 | Yönlendirici zenginleştirme + Claude selamı + günaydın + ders ders ödev + takma adlar + günaydın müziği | ✅ 13 Kas (APK 0.4.1) |
| 2 | **Aşama 5 = PC kontrolü** (14 Kas gecesi bitti + commit, bakım dahil; telefonla yapılacak testler ve ışığı artırma hatası `docs/test-listesi.md`'de): PC güç (uyut/kapat/kilitle + WoL ayarları, BIOS'a Deniz bakar) + Spotify + "YouTube <arama>" + modlar + Control Center profilleri (aşağıda "PC kontrolü"). Sonunda vakit kalırsa **bakım:** veritabanının günlük yedeği, IEULearn/OBS kontrolü üst üste başarısız olursa tek bildirim. | ✅ 14 Kas (kalan testler listede) |
| 3 | **V1 istatistik:** 2 YouTube kanalı (Data API, OAuth; Deniz Google Cloud projesinde izin verir) + 2 TikTok hesabı (Studio, kalıcı tarayıcı profili; Deniz bir kez giriş yapar). Sabah özetinde hesap başına satır. **14 Kas gecesi:** YouTube kısmı yazıldı + commit (`youtube.py`, sahte verili test); Deniz'in kurulumu (Google Cloud + `giris`) ve testi bekliyor (test-listesi §6). **14 Kas öğlen:** TikTok kısmı yazıldı + commit (`tiktok.py` Studio/Playwright, `social.py` iki platformlu rapor + birleşik oy, `tests/test_tiktok.py`); akşam iki hesap bağlandı, gerçek veri + birleşik oy çalışıyor (test-listesi §6b). | ✅ 14 Kas (Studio ile sayı kontrolü Deniz'de) |
| 4 | **V2 yorum/oy + V3 konu önerisi** → masaüstü dosyası → telefondan/HUD'dan onay. V3'ün aday toplama kısmı yapıldı (14 Kas, `topics.py`, "neden konuları"). **14 Kas gecesi:** YouTube yorumlarından A/B oy sayımı yazıldı (`votes.py`, "oylar ne durumda") + yayından 24 saat sonra `Masaüstü\Jarvis\oy-<hesap>-<tarih>-<video>.md` (kazanan, yüzdeler, gerçek yorumlar, `previousResult` taslağı) ve tek "sosyal" bildirimi; Neden? konu onayı ("üçüncüyü yap" → `topics_approved` sırası, "onaylanan konular", "son onayı geri al"). TikTok yorumları da sayılıyor (14 Kas). Kalan: hikâyede oy sonucunu onaylayıp üretime verme (V4 ile). | ✅ 14 Kas (YouTube + TikTok birleşik oy; V4 kazanan oyu kendisi alıyor) |
| 5 | **V4 üretim** (SecimliTiktok'ta kısıtlı `claude -p`, Sonnet). **14 Kas akşamı yazıldı** (`production.py`, sahte verili `tests/test_production.py`): onaylı Neden? konusu ya da 24 saati dolmuş kazanan oy → `--restricted` + `dontAsk` Claude (yalnız episodes/PROGRESS/illustrations yazar, yalnız `npm run validate\|tts\|render…` + ffmpeg); Jarvis kendisi doğrular (JSON, validate, çıktılar, süre, gerçek yorum) ve commit'ler; hesap başına günde 1; "sosyal"/"sistem" bildirimi. Aynı akşam Deniz'in onayıyla: izin testi geçti (5 yasak araç katmanında reddedildi) ve ilk gerçek üretim **Teyzenin Mutfağı 4 "Mahalle Jürisi"** (A %91, 7 dk, 23 tur, SecimliTiktok `eae5ee3`); `enabled = true`. Videoyu Deniz izleyecek (test-listesi §8). | ✅ 14 Kas |
| 6 | **V5 otomatik paylaşım** (15 dk iptal bildirimi + ilk yorum). → **1.0**. **14 Kas gecesi yazıldı** (`publish.py`, `tiktok_upload.py`, sahte verili `tests/test_publish.py`; APK 0.5.2 bildirimde "İptal" düğmesi): YouTube Data API public + kapak + `containsSyntheticMedia` + ilk yorum (API sabitlemeye izin vermez → Deniz sabitler); TikTok Studio (kalıcı profil, görünür pencere, AI etiketi, yorum + sabitleme denemesi). Mutfak 4 YouTube'da paylaşıldı (14 Kas 20:41, Deniz'in onayıyla, https://youtube.com/shorts/01mB-e7rNl8). Kalan: TikTok provası + paylaşım, sonra `[publish] enabled = true` (test-listesi §9). | ⏸ **16 Ara: Deniz TikTok/YouTube işine ara verdi.** Yerelde üretim, paylaşım, YouTube ve TikTok kontrolleri kapalı (`[production]`/`[publish]`/`[youtube]`/`[tiktok]` `enabled = false`; özette video satırı yok). Kod duruyor; dönülürse bayraklar açılır, YouTube girişleri yenilenir (Testing modu, 7 günde düşmüştü). Mutfak 5 (E5, 15 Kas) üretildi, paylaşılmadı. |
| 6b | **Bilgisayar ajanı** (16 Ara, Deniz'in notu: "ekranı gör, sesle/yazıyla komut ver, bilgisayarı kullan"; Freefall denendi, Windows'ta onay/odak, Mac'e özgü planlama ve Türkçe emir sorunları). **Kararlar (16 Ara):** Freefall alt süreç DEĞİL, **Jarvis'in kendi çekirdeği**: ses Jarvis'in yerel STT'si (Google'a ses gitmez), tek adımlı işler (uygulama aç/kapat) yönlendiricide doğrudan komutla, onaysız; çok adımlı işler `mss` ekran + UIA ağacı → **ücretsiz Gemini API anahtarı** (`GEMINI_API_KEY` ortam değişkeni, koda/loga yazılmaz) → SendInput/UIA → ekrandan doğrulama. Riskli adım (gönder/sil/öde/şifre) onayı **ikisi birden**: telefonda Evet/Hayır bildirimi + PC'de odak almayan küçük pencere, hangisi önce. Esc×2 + "dur" ile durur, günlük `runs\*.jsonl`. Gemini kotası dolarsa ajan durur ve söyler, ücretli yola/Claude'a geçmez. İlk hedefler: uygulama aç/kapat, tarayıcı, dosya işleri, OBS/IEULearn (OBS CAPTCHA'sı yine Deniz'de, şifre alanları okunmaz). Açık nokta: ajan çalışırken PC'de bas-konuş HUD odağı ister → telefondan bas-konuş ya da odak istemeyen genel kısayol. Yeni paketler (`mss`, Gemini istemcisi) kurulmadan önce Deniz'e sorulur. **Sıra:** 6 rafa kalktı (16 Ara) → sıradaki iş bu. **16 Ara akşamı yazıldı + canlı denendi** (`server/jarvis/agent/`, APK 0.5.3): uygulama aç/kapat, Chrome → github.com, onay reddi çalıştı; kalan testler test-listesi §10. | 🔶 Deniz'in testi |
| 7 | **1.0 kapanışı:** tanışma soru-cevabı (günlük düzen, alışkanlıklar, hedefler) → 2.0 planı ("Hey Jarvis", diyet/spor programı + soru-cevaptan çıkanlar); Aşama 8 (offline/röle) 2.0'a mı kalsın kararı. | ⏳ |

### Aşama 6 gece oturumu (14 Kas ~03:00, Deniz uyuyor)
Deniz bu oturumu başlatıp uyuyor; soru sorulamaz. 5 saatlik pencerenin ~%50'si kaldı. Kurallar:
- **Opus ile çalış** (Fable ise dur, CLAUDE.md model kuralı). Hesap/şifre/OAuth izni isteyen hiçbir adımı yapma.
- Deniz'e bağlı olanlar (kanal/TikTok adları, Google Cloud projesi + OAuth izni, TikTok girişi) **bekler**;
  sorularını `docs/test-listesi.md`'nin sonuna yaz.
- Deniz'siz yapılabilecekler (kod + sahte verili test): YouTube Data API OAuth akışı (installed app, token keyring'e,
  `setup` komutu Deniz'e kalır), kanal → son video istatistiği (izlenme/beğeni/yorum), yorum çekme,
  **V2 oy sayımı** (A/B kuralları: SecimliTiktok `docs/JARVIS_BRIEF.md` §5, `docs/WORKFLOW.md`; aynı yorum/spam tek oy,
  kanal sahibinin oyu sayılır ama gösterilmez, aile oyları sayılır, uydurma yok) saf fonksiyon + testler,
  sabah özetine hesap başına satır (veri yoksa satır yok). YouTube yükleme kodu yazılabilir ama **hiçbir şey yüklenmez**.
- **Gece fiziksel test yok:** hoparlörden ses, ışık, müzik çalma yok. Claude kotası harcayan `claude -p` denemesi yok.
- Her parça bitince test + **commit** (push yok). Yeni kalıp eklenirse `server/tests/test_router.py`'ye satır ekle.
- Kod değiştiyse servisi `scripts\jarvis-servis.ps1 durdur` + `baslat` ile yeniden başlat ve canlı kontrol et.
- **Bitince:** CLAUDE.md "Durum" ve bu kuyruğu güncelle, commit'le, `docs/test-listesi.md`'ye sabah denenecekleri ekle,
  sonra **PC'yi kapat** (Deniz'in isteği): `shutdown /s /t 120 /c "Jarvis: gece işi bitti"`. Kapatmadan önce
  başka açık iş/süreç kalmadığından emin ol. Limit ortada biterse PC açık kalır, sorun değil.
  **Ek (14 Kas, Deniz):** iş bitince **hemen kapatma**; Deniz limitine bakmak isteyebilir. Önce kalan Deniz'siz
  işleri yap; kapatma sayacını en son, Deniz'in gördüğü bir mesajla ve uzun süreyle (ör. 10 dk, `shutdown /a` iptal) kur.
  Deniz uyanıksa (mesaj yazıyorsa) kapatmayı ona sor.

### Deniz'in günlük düzeni (13 Kas)
- Hafta içi ~08:00 uyanır → sabah özeti 08:00 (`[briefing] morning_time`).
- Claude Code ile genelde öğlen (12–14) çalışmaya başlar → Claude selamı 09:30 (`[brain] warmup_time`, yerel
  config.toml), pencere ~14:30'da yenilenir.
- Gece PC'yi AFK bırakınca Quiet'e **sadece "iyi geceler" ile** geçilir (otomatik geçiş yok).

## PC kontrolü (Aşama 5'e eklendi, 13 Kas)
Deniz'in isteği: Jarvis "Google'ım gibi" PC'de iş yapsın. Sadece tanımlı işler (rastgele komut yok).

- **"YouTube <arama>"** (ör. "YouTube Dost Kayaoğlu"): PC'de YouTube'da arar; YouTube Data API ile ilk videoyu
  doğrudan açar (API kurulana kadar arama sonuçları sayfası). Chrome varsayılan tarayıcı.
- **Modlar** (`config.toml`'da adım listesi, sesle/telefondan): 
  - **Oyun modu** → Control Center **Performance** + ana monitörde Steam + yan monitörde YouTube.
  - **"İyi geceler"** → **Quiet** (gece PC AFK: oyun indirme vb.).
  - **Sabah açılış / "günaydın"** → **Entertainment** (diğer tüm işler).
  - İleride: Steam'de oyun açılınca Performance, kapanınca Entertainment (otomatik).
- **Monitörler:** ana `DISPLAY5` 2560×1440 (birincil, 0,0); yan `DISPLAY1` 1920×1080 solda (x=-1920, y=365).
  Pencere yerleştirme Win32 (`EnumDisplayMonitors` + `SetWindowPos`), monitör koordinatları sabit yazılmaz.
- **Control Center (Clevo tabanlı, "Control Center 3.0", `CCDCHUService`, `CLEVOCO.FnhotkeysandOSD`):**
  hazır profiller Performance / Entertainment / Quiet; sistem tepsisi menüsünden de seçiliyor. Fan eğrisine
  dokunulmaz, sadece profil değişir. Yol: (1) tepsi menüsü profil değiştirince ne değiştiğini (kayıt defteri /
  servis / WMI) **önce sadece okuyarak** bul, aynısını yap; (2) olmazsa tepsi menüsünü UI otomasyonuyla tıklat.
  Yönetici izni gerekirse komutu Deniz çalıştırır (CLAUDE.md güvenlik kuralı).
- Not (13 Kas ekran görüntüsü): boşta CPU 83 °C, kullanım %1; Entertainment profilinde.

### Kararlar (13 Kasım, Deniz)
- **Claude selam mesajı = 5 saatlik pencereyi erken başlatmak.** Amaç: Deniz pencerenin ortasında (ör. 2,5.
  saatte) çalışmaya başlayınca limit, işin ortasında sıfırlansın, iş yarım kalmasın. Uygulama: zamanlanmış
  en ucuz çağrı (`claude -p`, haiku, tek kısa mesaj; abonelik penceresi CLI ile ortak). Saat ayarlanabilir
  (`[brain] warmup_time`); sabah özetinde "Claude'a selam yazıldı, pencere HH:MM'de yenilenecek" denir.
- **Paylaşım tamamen otomatik:** Deniz konuları onayladıysa, o konulardan üretilen videolar bitince Jarvis
  ayrıca sormadan paylaşır. Bu, brief §2.3'teki "son tıklama Deniz'de" kuralını **bu akış için kaldırır**
  (Deniz'in kararı). Video hattı yazılırken brief §2.3, §5.4–5.5 ve CLAUDE.md'deki "public'e asla izin
  vermez" notu buna göre güncellenecek. Öneri (Deniz'e sorulacak): paylaşmadan önce telefona
  "X dk sonra paylaşılacak · İptal" bildirimi; TikTok'ta insan hızında tıklama (bot tespiti riski sürüyor).
- **Video üretimi:** Deniz videoları şu an ayrı bir Claude sohbetinde yapıyor. O sohbetten işleyişi anlatan
  bir brief istenecek (prompt aşağıda); video hattı o brief'e göre tasarlanır.
- "Seçim Sende" ve "Nedenmiş" hesap adları (video sohbetinin brief'inden anlaşıldı).

## Video hattı (SecimliTiktok brief'ine göre)
Kaynak: `C:\GitHub\SecimliTiktok\docs\JARVIS_BRIEF.md` (13 Kas). Özet:
- Video motoru Remotion; bir bölüm = `episodes/<id>.json`. Üretim: Claude JSON'u yazar →
  `npm run validate -- <id>` → `npm run tts -- episodes/<id>.json` → `npm run render -- <id>` → ffmpeg ile
  kare kontrolü → `docs/PROGRESS.md` notu + commit (push yok). Çıktı: `<folder>-Bölümler/E<n>/`
  (TikTok + YouTube mp4, kapaklar, `açıklama.txt`, `youtube.txt`).
- Seriler: **Çırak** ve **Teyzenin Mutfağı** (seçimli hikâye, hesap "Seçim Sende"); **Neden?** (bilgi
  videosu, ayrı hesap "Nedenmiş"). Hepsi TikTok + YouTube Shorts.
- Konu: hikâyelerde konu önerilmez, **önceki bölümün A/B oyu** belirler (yorumlardan sayılır, kurallar
  brief §5). Neden?'de arama önerilerinden 4–5 aday soru, Deniz **numara söyleyerek** seçer.
- Üretimi yapan oturum: Sonnet 5.5, effort medium (motor işi gerekirse Opus, nadiren). Aynı 5 saatlik limit.

### Aşamalar (V1–V5)
| # | İş | Not |
|---|---|---|
| V1 | **İstatistik okuma:** 2 YouTube kanalı (Data API, OAuth, okuma) + 2 TikTok hesabı (Studio, Playwright, hesap başına kalıcı profil). Sabah özetinde hesap başına satır. | brief.md Aşama 6–7'nin okuma kısmı |
| V2 | **Yorum toplama + oy sayımı:** YouTube yorumları API'den, TikTok yorumları Studio'dan. A/B kuralı (aynı yorum tek oy, spam tek oy, uydurma yok), aile/hariç hesap listesi config'te. Sonuç Deniz'e gösterilir. | sayım yayından 24 saat sonra |
| V3 | **Konu önerisi:** Neden? için YouTube/Google arama önerileri (`suggestqueries`, ücretsiz) → Claude 4–5 soru seçer → `Masaüstü\Jarvis\konular-<tarih>.md` + bildirim. Hikâyeler için "kazanan seçenek + yüzdeler + seçilen gerçek yorumlar" dosyası. Onay sesle/telefondan ("üçüncüyü yap", "tamam"). | |
| V4 | **Üretim:** onay → `claude -p` (cwd SecimliTiktok, Sonnet, sadece gerekli araçlar: Write/Edit + `npm run *`, ffmpeg, `git commit`; push ve rastgele komut yok). Jarvis sonra çıktı dosyalarını ve `validate`'i kendisi doğrular; başarısızsa bildirim. Uzun iş: "Tamam, başladım" → bitince FCM. | Jarvis'in normal beyni araçsız kalır; bu ayrı, kısıtlı bir çağrı |
| V5 | **Paylaşım (otomatik):** YouTube Data API ile yükleme (public, kapak, `containsSyntheticMedia`), TikTok Studio'da yükleme (açıklama, "AI-generated content" anahtarı). Öncesinde "X dk sonra paylaşılacak · İptal" bildirimi (öneri). | brief §2.3 bu akış için kalktı |

### Video hattı kararları (13 Kas, Deniz)
- **Oy sayımı:** aile/tanıdık hesapların oyları **sayılır** (hariç listesi yok). Kopya yorum ve spam yine tek oy.
- **Paylaşım zamanı:** video biter bitmez, ama önce telefona **"15 dk sonra paylaşılacak · İptal"** bildirimi;
  iptale basılmazsa paylaşılır.
- **İlk yorum:** paylaşımdan sonra Jarvis ilk yorumu ("A mı B mi? … 👇") yazıp sabitler (YouTube API, TikTok Studio).

### Video hattı kararları (14 Kas sabahı, Deniz)
- **Oy:** aynı hesabın birden çok yorumu tek oy (son yorum). **En az oy kuralı yok.** Berabere kalırsa Deniz kendi
  kanalından son bir yorum atar: sahibin oyu **sadece beraberlikte hakem** (`votes.py`), berabere → tek "yorum at" bildirimi.
- **TikTok:** Studio'yu kalıcı tarayıcı profiliyle okuma/otomasyon onaylandı; hesap başına girişi Deniz PC başında yapar.
  (Giriş e-postaları Deniz'de; repoya yazılmaz.)
- **V4 zamanlama:** konu onaylandığı an üretim başlar. **Günde 1 video garanti** üretilir ve otomatik paylaşılır;
  **hesap başına** (Seçim Sende 1 + Nedenmiş 1). İstisna: hikâye videosu oy almadıysa devam bölümü çıkmaz (Nedenmiş'te böyle durum yok).

### Hâlâ açık
- ~~"Günde 1 video" toplamda mı?~~ → **hesap başına** (Seçim Sende 1 + Nedenmiş 1 = günde 2), 14 Kas.
- Hangi seri hangi gün (Çırak / Teyzenin Mutfağı / Neden? sırası).

### O Claude sohbetine verilecek prompt
```
Seninle birlikte TikTok/YouTube videoları üretiyoruz. Bu süreci kendi kişisel asistanım Jarvis'e
(PC'mde çalışan, Claude Code'u headless çağırabilen bir Python servisi) otomatik yaptırmak istiyorum:
Jarvis konuları önerecek, ben onaylayınca videoları baştan sona üretip paylaşacak.

Bunun için bana Jarvis'i yazan geliştiriciye (başka bir Claude) verilecek bir "işleyiş brief'i" yaz.
Markdown, Türkçe, olabildiğince somut olsun. Bu sohbette gerçekte nasıl çalıştığımızı anlat, idealize etme.
Şunları kapsasın:

1. Video türü: platform(lar), en-boy oranı, süre, dil, tarz/ton, örnek bir videonun kısa tarifi.
2. Konu seçimi: konular nasıl bulunuyor, neye göre seçiliyor, iyi konu / kötü konu örnekleri.
3. Adım adım üretim: senaryo/metin → görseller → ses → montaj → altyazı → kapak → başlık/açıklama/hashtag.
   Her adımda: kim yapıyor (sen mi ben mi), hangi araç/program/site/kütüphane, girdi ve çıktı dosyaları
   (format, klasör, dosya adı), ne kadar sürüyor.
4. Elle yaptığım adımlar ve neden elle (otomatikleşebilir mi?).
5. Kullandığın kod, komut ya da şablonlar varsa (ör. ffmpeg komutları, Python/JS betikleri, prompt
   şablonları) aynen ekle.
6. Kalite kontrol: bir videoyu "bitmiş" saymamız için neler sağlanmalı, sık yaptığımız düzeltmeler.
7. Paylaşım: hangi saatlerde, hangi platformda nasıl ayarlarla, açıklama/hashtag kuralları.
8. Ücretli bir servis/abonelik kullanılıyor mu (Jarvis'in kuralı: yeni para harcanmaz; ElevenLabs ve
   Claude aboneliği var).
9. Bu sohbetteki bilgilerle cevaplayamadığın, bana sorulması gereken noktalar (ayrı liste).
```

## Güzin modları (14 Kas, Deniz'in isteği; Aşama 5'in devamı)
- **"Güzin film":** açık değilse Discord yan monitörde, Chrome ana monitörde açılır; SmartThings ile oda
  ışığı %10; Discord ve Chrome dışında gereksiz uygulamalar kapanır.
- **"Güzin oyun":** açık değilse Discord yan monitörde, Steam ana monitörde açılır; oda ışığı %100.
- **"Güzin acil"** (23 Ara'da KALDIRILDI)**:** telefonda Güzin'den (WhatsApp) mesaj gelince Jarvis sormadan "Güzin yazdı" der;
  2 dk içinde WhatsApp açılmazsa PC'de Chrome'da WhatsApp Web'i kendisi açar.
- Teknik: pencere yerleştirme `pc.py`'de hazır. Işık: SmartThings API (kişisel token kısa ömürlü olabilir,
  kurulumda kontrol et) ya da SmartThings Windows uygulamasının UI otomasyonu (Control Center gibi).
  "Güzin yazdı": Android `NotificationListenerService` (özel izin), sadece gönderen adı okunur, mesaj içeriği
  okunmaz/kaydedilmez. Uygulama kapatma: zorla öldürme değil, nazik kapatma (kaydedilmemiş iş sorulur).
- **14 Kas gecesi yazıldı** (Deniz cevap vermeden, varsayılanlarla; değiştirilebilir): açıksa da monitöre taşır;
  kapatma = belirli liste, nazik (Spotify ve Chrome/Discord kapanmaz); "Güzin yazdı" PC açık ve kilitsizse PC'de,
  değilse telefonda; Güzin acil varsayılan AÇIK, sesle kapatılır; telefonda bildirime bakmak = WhatsApp Web
  açılmaz; PC uyandırılmaz; WhatsApp'taki ad "Güzin" varsayıldı (`[watch] names`).

## 2.0: birlikte planlanacak
Seçilenler (13 Kasım):
- **"Hey Jarvis"** uyandırma kelimesi (PC + telefon, Porcupine/openWakeWord); bas-konuş gerekmez.
- **Diyet/spor programına uyum:** Deniz'in sürdürdüğü programı takip eder, ona göre hatırlatır/özetler.
  Ayrıntılar "zamanı gelince" konuşulacak (program nerede tutuluyor, ne beklendiği).
- **Tanışma soru-cevabı:** Deniz'in günlük düzenini, alışkanlıklarını, hedeflerini öğrenmek için ayrı bir
  oturumda soru-cevap yap; 2.0 fikirleri oradan çıkarılacak (Deniz'in önerisi).

Önerilip seçilmeyenler (şimdilik yok): çalışma planlayıcı, sınav hazırlığı, haftalık rapor,
yorum cevap taslakları, PC modları, telefonda OBS/IEULearn, akıllı ev.
