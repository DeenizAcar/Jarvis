# OpenUltron karşılaştırması (24 Aralık 2026)

Kaynak: https://github.com/codeWithNitish01/OpenUltron (Apache-2.0). Yalnız okundu, kurulmadı. PC tarafında yalnız
`ocr.ps1` ve pencereyi öne getirme uyarlandı; telefondaki Pilot ve anında komutlar onların Kotlin kodundan (lisans notu: `android/UCUNCU-TARAF.md`).

Jarvis'te zaten olanlar: sesli konuşma ve uyandırma, ekranı görüp kullanan ajan, telefon uygulaması, takvim, okul,
Spotify, ışık, zamanlayıcı, özetler, video üretimi/paylaşımı, onaylı riskli işlemler.

| Sıra | Eksik | Durum |
|---|---|---|
| 1 | Kişisel hafıza | **Eklendi**: "aklında tut: …", "aklında ne var", "… notunu sil" (onaylı). Sorunla ilgili notlar Claude'a bağlam olur. |
| 2 | Pano | **Eklendi**: "panoda ne var", "panoyu özetle / çevir / düzelt / açıkla". |
| 3 | PC sağlığı | **Eklendi**: "bilgisayar ne durumda", "en çok ram ne yiyor". Yalnız okur. |
| 4 | Başkası varken gizlilik | **Eklendi**: "misafir var" / "misafir gitti". Kişisel cevaplar sesli okunmaz, ekrana yazılır. |
| 5 | Ekranımda ne var | **Eklendi** (`modules/ekran.py`): "ekranımda ne var", "bu hatayı açıkla". Banka/şifre penceresi gönderilmez. |
| 6 | Web ve haber | **Eklendi** (`modules/internet.py`): "… araştır", "haberler", "teknoloji haberleri". |
| 7 | Mail | **Eklendi** (`modules/posta.py`): okur, özetler, taslak yazar; yalnız Ultron modunda gönderir. Gmail uygulama şifresi Deniz'de. |
| 8 | Masaüstü küresi | **Eklendi** (`modules/kure.py`): "küreyi göster/gizle", "insansı görünüme geç", "küre görünümü". |
| 9 | Telefonda anında komutlar | **Eklendi** (APK 0.6.0, `phone/`): fener, alarm, zamanlayıcı, ses, müzik, pil, arama, uygulama; PC kapalıyken de. |
| 10 | Kamera | **Eklendi**: sohbetteki kamera düğmesi, "menüyü çevir", "şuna bak". Google'a değil Claude'a gider, saklanmaz. |
| 11 | Telefonda Pilot | **Eklendi** (`pilot/`): "telefonda WhatsApp'tan Ali'ye geliyorum yaz". Beyni PC'deki Claude. |
| 14 | İki mod | **Eklendi**: Jarvis ve Ultron (kırmızı, kalın ses, kısa konuşur, yalnız ödemeyi sorar). |
| 15 | Sözünü kesme | **Eklendi**: konuşurken "dur", "sus" ya da "Jarvis, …". |
| 16 | Parçacık küresi, 7 renk, yeni arayüz | **Eklendi**: PC, küçük küre ve telefon aynı renkte. |
| 17 | Hep dinleme ve Tab | **Eklendi**: HUD kapalıyken de adla seslenince duyar; Tab basılıyken adsız dinler. |
| 18 | Kendiliğinden hafıza | **Eklendi**: "benim hakkımda ne biliyorsun", "son öğrendiğini unut". |
| 19 | Dosya bulma ve özetleme | **Eklendi**: "geçen haftaki pdf'i bul", "ilkini özetle". |
| 20 | PC kamerası | **Eklendi**: "elimdeki ne". Tek kare, saklanmaz. |
| 21 | PC bakımı | **Eklendi**: "geçici dosyaları temizle", "açılışta neler açılıyor", "çöp kutusunu boşalt". |
| 22 | Uygulama süresi | **Eklendi**: "bugün en çok neye baktım". |
| 23 | Sabah önerileri | **Eklendi**: sabah özetinde en çok üç öneri; "birincisini yap". |
| 24 | Kendini geliştirme | **Eklendi**: "kendine şu özelliği ekle: …", "yeni özelliği al". |
| 25 | Ders kaydı | **Eklendi** (PC + telefon): "Java dersini kaydet", "dersi bitir". Yazıya PC'de dökülür; özet, önemli noktalar, yapılacaklar. |
| 26 | Belgelere soru | **Eklendi**: "kalıtım hangi slaytta", "notlarımda … ne diyor", "o sayfayı aç". Cevapta dosya ve sayfa. |
| 27 | Konu takibi | **Eklendi**: "Unity 6 takip et". Konu başına günde en fazla bir kez bakar. |
| 28 | Ekrandaki yazıya tıklama | **Eklendi**: Windows'un yazı tanıması, görüntü PC'den çıkmaz. |
| 29 | Canlı kamera | **Eklendi**: "kamerayı aç"; avuç gösterince susar. |
| 30 | İndirilenler düzeni | **Eklendi**: önce liste, sonra taşır; "indirilenleri geri al". Hiç silmez. |
| 31 | İnternetsiz yapay zekâ | **Eklendi** (telefon): Gemma 4 E2B, 2,5 GB, Ayarlar'dan indirilir. |
| – | Sınav (OpenUltron'da yok) | **Eklendi**: "beni kalıtımdan sına", notlardan beş soru. |
| 12 | Ses kimliği (Voice ID) | Deniz: şimdilik hayır (24 Ara). |
| 13 | Telegram, API anahtarlı modeller | Kurallar gereği eklenmeyecek. |

Şifre, kart ve anahtar gibi görünen metin saklanmaz ve panodan gönderilmez. Kalıpla tanınır; her gizli metni yakalayacağı
garanti değildir. Pano, Claude'a yalnız "özetle/çevir/düzelt/açıkla" denince gider.
