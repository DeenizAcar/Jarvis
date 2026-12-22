# 1. Test ve bulgu raporu (22–23 Aralık 2026)

Ham subagent raporları: [ek/](ek/). Burada her bulgunun **sonucu** var: ✅ düzeltildi, 🟡 kısmen, ⬜ açık.
"Kanıt" sütununda *deney* = çalıştırılıp görüldü, *kod* = kod okunarak bulundu.

## 1.1 En önemli olay: 18–22 Aralık'ta bildirimler gelmedi

- Telefonun bildirim kaydı (FCM) 17 Aralık 17:15 ile 18 Aralık 18:35 arasında sunucudan silinmiş. Google "bu kayıt geçersiz" deyince
  sunucu kaydı sessizce siliyordu. Telefon "ben zaten kaydoldum" diye bir daha göndermiyordu. Kendi kendine düzelme yolu yoktu.
- Sonuç: **25 okul bildirimi kayboldu**, sabah özeti en az 4 kez gidemedi. Uygulama hiçbir yerde uyarmadı.
- Google'ın kaydı neden geçersiz saydığı PC'den anlaşılamıyor (uygulama verisi silinmiş, yeniden kurulmuş olabilir).
- ✅ Şimdi: telefon (APK 0.5.5) kaydının PC'de durup durmadığını sorar, yoksa yeniden kaydolur. Gidemeyen bildirim **giden kutusunda** bekler,
  telefon gelince gider. Çok birikirse tek tek yağdırmaz, özetler. Silinme log'a yazılır, "kendini kontrol et" bunu söyler.
- ⬜ **Senin yapman gereken:** telefonda bir kez uygulamayı açmak (bkz. [04](04-yapilacaklar-ve-kararlar.md)).

## 1.2 Kritik ve yüksek

| # | Sorun | Kanıt | Sonuç |
|---|---|---|---|
| 1 | Bildirim gidemezse sonsuza kadar kayboluyordu (ödev, not, hatırlatma, sabah özeti, OBS, güncelleme) | deney | ✅ `notify/outbox.py` |
| 2 | Yeni dönem başlayınca (Şubat) Learn kontrolü donacaktı: "not listesi boş" hatası her seferinde kontrolü iptal ediyordu | deney | ✅ 36 saat boş kalırsa yeni dönem sayılır |
| 3 | Aynı anda iki "evet" (ses + telefon) güç komutunu 200 denemede **198 kez iki kez** çalıştırıyordu | deney | ✅ 0/200 |
| 4 | Ajan çalışırken "bilgisayarı kapat" → "iptal" → sonra başka şeye "evet" = **PC kapanıyordu** | deney | ✅ |
| 5 | "Bilgisayarı uyut, sonra bana fıkra anlat" → PC uyuyor, fıkra gelmiyordu | deney | ✅ parçaların hepsi yapılabiliyorsa başlar |
| 6 | Mesajda 800 boşluk olması sunucuyu **9,7–22 saniye** kilitliyordu | deney | ✅ 0 ms |
| 7 | "Bilgisayarda bir sorun var", "bilgisayarda bunu yapma" → ajan fareyi alıyordu | deney | ✅ emir fiili şart |
| 8 | Ajan, odaktaki "Evet/Gönder" düğmesine Enter ile sormadan basabiliyordu | deney | ✅ `agent/risk.py` |
| 9 | Ajan terminale ve Çalıştır penceresine sormadan komut yazabiliyordu | deney | ✅ |
| 10 | Onay sorulurken Esc×2 iptal etmiyordu; sonradan "evet" işi yaptırıyordu | deney | ✅ |
| 11 | Makro (öğrenilen görev) yanlış pencerede tekrar edilebiliyordu: Not Defteri'nde öğrenilen "temizle" Word'de çalışırdı | deney | ✅ pencere denetlenir |
| 12 | Adsız simgelere (ör. gönder oku) tıklama sorulmuyordu | deney | ✅ |
| 13 | Şifre alanına tuş tuş yazılabiliyordu | deney | ✅ |
| 14 | `https://kötü\@google.com` gibi adresler güvenli sayılıyordu | deney | ✅ |
| 15 | Onay beklerken pencere değişirse eski yere tıklanıyordu | deney | ✅ ekran yeniden okunur |
| 16 | Bir soruya verilen "evet" 50 ms sonra çıkan ikinci soruyu da onaylıyordu | deney | ✅ |
| 17 | Telefondaki herhangi bir uygulama, riskli ajan adımını onaylayabiliyordu | kod | ✅ kapalı alıcı + kimlik zorunlu |
| 18 | PC adresi yanlış yazılırsa uygulama her açılışta çöküyordu | kod | ✅ kaydetmeden denetlenir |
| 19 | Cevap yarıda kesilirse (ağ değişimi) uygulama çöküyordu | kod | ✅ |
| 20 | HUD küçültülünce müzik sonsuza kadar çalıyor, dinleme duruyordu | kod | ✅ test var |
| 21 | Sürekli gürültü (fan) HUD'u kilitliyordu: 10 dakikada 39 gereksiz parça, ekran kartı hep meşgul | deney | ✅ 39 → 0 |
| 22 | HUD aynı anda 3 mikrofon açıyordu | deney | ✅ 1 |
| 23 | Kulaklık çıkınca ya da PC uykudan uyanınca HUD "dinliyorum" deyip duymuyordu | kod | ✅ yeni mikrofona geçer, bekçi var |
| 24 | Servis düşük öncelikle çalışıyordu (hız raporunda) | deney | ✅ |

## 1.3 Orta ve düşük

| Alan | Sorun | Sonuç |
|---|---|---|
| Okul | Tek liste boş gelince sonra hepsi "Yeni ödev" diye yağıyordu | ✅ |
| Beyin | Claude bir işi komuta çevirip yanlış yazarsa "Tamam" deyip hiçbir şey yapmıyordu | ✅ dürüst cevap |
| Beyin | Claude'un çevirdiği güç/ajan komutu onaysız çalışıyordu | ✅ sorar |
| Beyin | `claude.exe` yoksa (güncelleme anı) 500 hatası | ✅ |
| Yedek | Bozuk veritabanı sağlam yedekleri 7 günde siliyordu | ✅ denetlenir, haber verir |
| Ayar | `config.toml`'daki bir yazım hatası servisi tamamen düşürüyordu | ✅ son çalışan ayarla sürer |
| Özet | PC sabah uykudaysa özet o gün hiç gitmiyordu | ✅ 3 saate kadar telafi |
| Hatırlatma | Servis yeniden başlayınca hatırlatmalar kayboluyordu | ✅ diske yazılır |
| Güvenlik | Eşleştirme kodunda 5 deneme sınırı aynı anda gelen isteklerle aşılıyordu (12–18) | ✅ |
| Güvenlik | Kimliksiz 50 MB istek belleğe alınıyordu | ✅ 413 |
| Ses | Boş/bozuk ses dosyası önbellekte sonsuza kadar kalıyordu | ✅ |
| Ses | "5 > 3", "C#", "%45", "₺150", tarih, tablo, bağlantı yanlış okunuyordu | ✅ 48 kontrol |
| Ses | Whisper'ın uydurduğu "abone ol", "altyazı" cümleleri | 🟡 liste genişledi; `no_speech_prob` kullanılmıyor |
| Spotify | Betik çökse bile "Çalıyor" diyordu | ✅ |
| Spotify | Çok küçük ses adımı hiçbir şey yapmıyordu | ✅ |
| Güzin acil | "Ali" adı "Halil"i de yakalıyordu | ✅ tam sözcük |
| PC | "Uyut" sonrası "iptal" durdurmuyordu | ✅ |
| PC | 3 monitörde "sağ" yanlış ekrana gidiyor (sende 2 var) | ⬜ |
| PC | Işık, Spotify ve ajan aynı anda fareyi kullanabilir; ortak kilit yok | ⬜ |
| Ajan | Çok uzun yazıda (20.000 harf) sınır yok | ⬜ |
| Ajan | Yönetici pencerelerine tuş gitmezse "oldu" diyebilir | ⬜ denenmedi |
| Android | Çıkış onayı ve "Kaydetmeden çıkılsın mı?" yoktu (senin kuralın) | ✅ |
| Android | Ekran dönünce kayıt açık kalıyordu | ✅ |
| Android | Uygulama arka plandayken boşuna yokluyordu | ✅ |
| Android | Bir telefon gelince konuşma susmuyordu | ✅ |
| Android | Kayıt için üst süre sınırı | ⬜ |
| Android | Yarım kalan güncelleme oturumu bırakılmıyor | ⬜ |
| HUD | Kesilen her cevap bellek sızdırıyordu | ✅ 20/20 bırakılıyor |
| HUD | Servis yeniden başlayınca ilk komut kayboluyordu | ✅ |
| HUD | M ile kapatınca mikrofon açık kalıyordu | ✅ |
| HUD | Kapatma onayı yoktu | ✅ |

## 1.4 Yönlendirici (kalıpla anlama) sayıları

678 Türkçe cümle: 374'ü komut, 304'ü komut **olmayan** cümle.

| | Önce | Sonra |
|---|---|---|
| Doğru | 506 | **650** |
| Yanlış iş yapan | 49 | **13** |
| Claude'a kaçan komut | 123 | **15** |
| Komutları anlama | %65 | **%95** |
| Komut olmayanı bırakma | %87 | **%97** |

Dikkat: kalıplar bu cümlelere bakılarak düzeltildi, yani %95 iyimser bir sayı. Gerçek konuşmanda daha düşük çıkabilir.
Kalan yanlışların çoğu bilinçli tercih ("kilitle", "uyusun") ya da belirsiz ("devam et", "yarın dersim var mı").

## 1.5 Test takımı

14 dosya, **721 kontrol, 0 hata** (yan yana çalışınca ~20 sn). Yeni: `test_outbox` (33), `test_speech` (48), `test_hud` (21, gerçek HUD kodu sahte
tarayıcıda). Genişleyen: `test_agent` (113), `test_router` (237).

## 1.6 Denenmeyenler (dürüstçe)

- **Işık, müzik, sesli konuşma:** gece olduğu için denenmedi.
- **Telefon uygulaması gerçek telefonda:** denenmedi; sadece derlendi. Yukarıdaki Android satırları kod okunarak bulundu ve düzeltildi.
- **Ajanın gerçek ekranda çalışması** ve yeni `focus` komutu: sahte ekranla test edildi, gerçekte değil.
- **Windows bildirimi yedeği** (`notify/toast.py`): gerçekte gösterilmedi.
- Claude, Gemini ve ElevenLabs kotası harcanmadı.
