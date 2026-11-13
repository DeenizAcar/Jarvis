# Test listesi (14 Kasım, Aşama 5 + Güzin modları + bakım)

**Gece Claude'un kendi yaptığı testler (geçti):** kapat → evet → iptal (Windows sayacı gerçekten başlayıp durdu);
Spotify liste çalma, sonraki, duraklat, "ne çalıyor", "Tarkan çal" (ses kapalıyken); Discord/Steam/Chrome
monitöre yerleştirme; Güzin film'in nazik kapatma adımı (Steam penceresi + GitHub Desktop kapandı);
veritabanı yedeği; ışık: kapat, kapalıyken %10, %100 → %10, %10 → %50 çalıştı.
**Işıkta bilinen hata:** parlaklığı **artırmak** (ör. %50 → %100) tıklamayla tutmuyor; düzeltilecek, gündüz denenecek.

Sırayla dene; olmayanı yanına not et, Claude'a ver. Sesli ya da yazılı, telefon ya da PC HUD fark etmez
(aksi yazılmadıkça). Kod commit edildi; çıkan hataları sonra düzeltiriz.

## 0. Hazırlık (telefon)
- [ ] Telefonda "güncelleme hazır" bildirimine dokun → **0.5.1** kurulsun (Ayarlar'ın altında sürüm yazar).
- [ ] Jarvis → Ayarlar → **"Bildirim erişimini aç"** → listede Jarvis'i işaretle. Ayarlar ekranında
      "Bildirim erişimi: verildi" yazmalı.

## 1. Güç (dün çalışmayan kısım)
- [x] "bilgisayarı kilitle" → gece Claude denedi, servis üzerinden 8 sn sonra kilitledi (02:42).
- [ ] "bilgisayarı kapat" → "Emin misin?" → "hayır" → "Tamam, vazgeçtim."
- [ ] (Yatmadan önce) "bilgisayarı uyut" → ~8 sn sonra PC uyur.
- [ ] PC uyurken, **evde Wi-Fi'deyken** telefonda üstteki **"PC'yi uyandır"** şeridine bas → 10–30 sn'de açılmalı.

## 2. Spotify (API yok, PC'deki uygulamanın düğmelerine basıyor)
- [ ] "omagad listemi çal" → PC'de çalar ("… listesi çalıyor").
- [ ] "sonraki şarkı", "önceki şarkı", "müziği durdur", "müziğe devam et", "ne çalıyor".
- [ ] "sesi yüzde 30 yap", "sesi kıs" (Windows sesi değişir).
- [ ] "Tarkan çal" → Tarkan'dan bir şey çalmalı (gece ses kapalıyken "Öp" çaldı).
- [ ] Spotify kapalıyken "omagad listemi çal" → kendisi açıp çalmalı.
- [ ] Spotify'da **"Chill Guy"** listesi duruyor mu? (Gece kitaplıkta görünmez oldu, sebebini bilmiyorum.)

## 3. Güzin modları
- [ ] "güzin oyun" → Discord yan monitörde, Steam ana monitörde, **oda ışığı %100** (ışığı artırma şu an hatalı, gündüz bakılacak).
- [ ] "güzin film" → Discord yan, Chrome ana, **ışık %10**, VS Code / Epic / Unity gibi uygulamalar kapanır
      (kaydedilmemiş iş varsa "kaydet?" sorar). Spotify, Discord, Chrome kapanmamalı.
- [ ] Işık betiği SmartThings uygulamasını açıp "Işıklar" penceresinde çubuğa tıklıyor; ekranda fare ~1 sn oynar.
      Yüzde tutmazsa (ör. %10 yerine %25) yaz, oranı ayarlarım.

## 4. Güzin acil (telefon 0.5.1 + bildirim erişimi şart)
- [ ] Güzin'den WhatsApp mesajı gelince, PC açık ve kilitsizse **PC hoparlöründen** "Güzin yazdı".
- [ ] 2 dk telefonda bildirime dokunmazsan PC'de **WhatsApp Web** açılır.
- [ ] Bildirime dokunur/kaydırırsan WhatsApp Web **açılmaz**.
- [ ] PC kilitliyken mesaj gelirse **telefon** söyler (Android sesiyle). (Kilit kontrolü gece düzeltildi: kilitliyken "kilitli" diyor; açıkken "açık" demesi henüz denenmedi.)
- [ ] 5 dk içindeki ikinci mesajda tekrar söylemez.
- [ ] "güzin acil kapat" → haber vermez; "güzin acil modu" → tekrar açar.
- [ ] Güzin WhatsApp'ta "Güzin" diye mi kayıtlı? Değilse adını söyle (`[watch] names`).

## 5. Diğer
- [ ] "neden konuları" → Neden? serisi için 5 aday okur; tam liste `Masaüstü\Jarvis\konular-<tarih>.md`.
      Liste mantıklı mı? Beğenmediğin türler varsa söyle (filtreye eklerim).
- [ ] "yardım" → yeni komutlar listede.
- [ ] Sabah PC açılınca (açılış özeti) Control Center **Entertainment**'a geçmeli; "iyi geceler" → **Quiet**.

## Sorular (cevaplarsan ayarlarım)
1. Güzin film'de kapanacak uygulama listesi uygun mu? (Şu an: Epic, VS Code, Visual Studio, Unity, GitHub Desktop,
   Aseprite, CurseForge, WPS, Xbox, Steam penceresi.)
2. YouTube kanal adların / TikTok kullanıcı adların (video istatistikleri V1 için gerekiyor).
3. Güzin acil her zaman açık mı kalsın, yoksa sadece "güzin acil modu" deyince mi?
