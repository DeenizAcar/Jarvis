# Jarvis yol haritası: Deniz'in senaryosu (13 Kasım 2026)

Planlama bu senaryoya göre yapılır. brief.md'deki aşamalar (5–8) hâlâ geçerli; aşağıdaki
"eksikler" onlara eklenir ya da sıralarını değiştirir.

## 1.0: hedef senaryo

> **Deniz:** Jarvis, günaydın, özetleri ver.
>
> **Jarvis:** Selam Deniz. Claude uygulamasına selam mesajı yazıldı. *(seçim sende: anlamı netleşecek)*
> TikTok'taki son videon … izlendi, … beğeni ve … yorum aldı. YouTube'daki son videon … izlendi,
> … beğeni ve … yorum aldı. *(+ "nedenmiş": performansın nedeni / yorumların özeti?)*
> Sonraki videoların konuları belirlendi, masaüstünde duruyor. Onaylarsan Claude'a vereyim, yapmaya başlasın.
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
| 3 | TikTok son video: izlenme / beğeni / yorum | ⏳ Aşama 7 | TikTok Studio (Playwright) |
| 4 | YouTube son video: izlenme / beğeni / yorum | ⏳ Aşama 6 | YouTube Data API |
| 5 | "Nedenmiş": performans yorumu / yorum özeti | ❓ netleşecek | Claude (brief §5.4'te yorum özeti var) |
| 6 | Sonraki video konularını belirleyip masaüstüne dosya bırakma | 🆕 | Claude + istatistikler/yorumlar → `Masaüstü\Jarvis\konular-<tarih>.md` |
| 7 | Onaylanınca Claude'a verip videoları **yaptırma** | 🆕 büyük; tasarım, video sohbetinden gelecek brief'e göre | yeni aşama: video üretim hattı |
| 8 | "Bitince paylaş" | 🆕 karar: tamamen otomatik (brief §2.3 bu akış için kalktı) | video hattı |
| 9 | Özet sesli komutla değil sabah kendiliğinden de gelir | ✅ var (08:00 bildirimi + PC açılış özeti) | |
| 10 | "Ödevlerim ne durumda": ders ders, insan gibi cevap | 🟡 kısmen (`ödevim var mı` liste okuyor) | yönlendirici + okul modülü |
| 11 | Ödevleri PC'de açma | 🆕 küçük | IEULearn ödev linkleri → PC tarayıcısında aç |
| 12 | Sunum gibi IEULearn'de olmayan teslimler ("… gün var") | 🆕 | takvimdeki "sunum/proje/sınav/teslim" etkinlikleri + ödev listesi birleşir |

### Önerilen sıra (1.0'a kadar)
1. **Yönlendiriciyi zenginleştir** (zaten sırada) + Claude pencere ısıtma (selam) + "günaydın" + "ödevlerim ne durumda" doğal cevabı +
   takvimdeki sunum/sınav teslimlerini ödevlerle birleştir + "ödevleri PC'de aç". (küçük, hızlı)
2. **Aşama 6 YouTube** istatistik + yorum özeti (yükleme kısmı video hattına bağlanır).
3. **Aşama 7 TikTok** istatistik (kırılgan; önce sadece okuma).
4. **Video konusu önerisi** → masaüstü dosyası → telefondan/HUD'dan onay.
5. **Video üretim hattı** (yeni aşama; kapsamı Deniz'in video türüne göre belirlenecek).
6. **Aşama 5 Spotify + PC güç** ve **Aşama 8 offline/röle** senaryoda yok; 1.0'a mı 2.0'a mı kalacağı Deniz'e soruldu.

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
- "Nedenmiş" ve "seçim sende" netleşmedi; video hattı konuşulurken tekrar sorulacak.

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

## 2.0: birlikte planlanacak
Seçilenler (13 Kasım):
- **"Hey Jarvis"** uyandırma kelimesi (PC + telefon, Porcupine/openWakeWord); bas-konuş gerekmez.
- **Diyet/spor programına uyum:** Deniz'in sürdürdüğü programı takip eder, ona göre hatırlatır/özetler.
  Ayrıntılar "zamanı gelince" konuşulacak (program nerede tutuluyor, ne beklendiği).
- **Tanışma soru-cevabı:** Deniz'in günlük düzenini, alışkanlıklarını, hedeflerini öğrenmek için ayrı bir
  oturumda soru-cevap yap; 2.0 fikirleri oradan çıkarılacak (Deniz'in önerisi).

Önerilip seçilmeyenler (şimdilik yok): çalışma planlayıcı, sınav hazırlığı, haftalık rapor,
yorum cevap taslakları, PC modları, telefonda OBS/IEULearn, akıllı ev.
