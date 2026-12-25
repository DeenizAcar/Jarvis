# Jarvis test raporu (25 Aralık 2026)

Kaynak: 24-25 Aralık'taki gerçek konuşmalar (veritabanı), `service.log`, ajan günlükleri ve bugünkü ölçümler.
Durum sütunu düzeltmeler bittikçe güncellenir.

## Yavaşlık

| # | Bulgu | Kanıt | Düzeltme | Durum |
|---|---|---|---|---|
| Y1 | "Ultron, …" ile "Jarvis, …" arasında her geçişte Claude süreci kapanıp yeniden açılıyor. 30 dk susunca da öyle. | Aynı soru: sıcak süreç 1,1 sn, yeniden açılınca 3,0 sn. | Karakter talimattan çıkıp mesaja taşınır; süresi dolan oturumun yenisi önceden açılır. | ✅ |
| Y2 | Birden çok HUD penceresi açıkken her biri ayrı dinliyor, aynı cümle Whisper'a 5-7 kez gidiyor. | 25 Ara 01:21: tek cümle 7 kez, yaklaşık 3 sn kuyruk. | Tek HUD dinler. | ✅ |
| Y3 | Ajanda Gemini bazen takılıyor, 45 sn bekleniyor. | Adımlar 13,5 ve 35,8 sn; olağanı 1,5-2,5 sn. | Cevap gecikince öbür modelle yeniden sorulur; küçük görüntü (245 → 90 KB), düşünme en azda. | ✅ |
| Y4 | Whisper gürültüde 445 karakter uydurup atıyor, bu sırada herkes bekliyor. | 25 Ara 15:38: iki kez 2,1 sn (olağanı 0,45 sn). | Ses süresine göre üst sınır. | ✅ |
| Y5 | Not defterine yazı yazdırmak ekrana bakarak yapılıyor. | "maymunlarla ilgili yazı": 25 sn. | Yazıyı Claude yazar, Jarvis dosyayı doğrudan açar. | ✅ |

## Anlamama

| # | Bulgu | Kanıt | Düzeltme | Durum |
|---|---|---|---|---|
| A1 | Görev sürerken odadaki her cümle göreve ekleniyor. | "Elimi çektim şu an klavyeme…", "www.feyyaz.tv" göreve girdi. | Görev sürerken yalnız adla seslenince ya da evet/hayır/dur denince. | ✅ |
| A2 | "Jarvis dur dinleme sus" Claude'a gidiyor. | 2,5 sn sonra "susuyorum" dedi. | Yerelde, anında. | ✅ |
| A3 | "Hepsini klasörle", düzenleme komutu sayılmadı. | İş ekran ajanına gitti. | Yeni söyleyişler; "hepsini" yeni inen ve tanınmayan dosyaları da alır. | ✅ |

## Yapamama

| # | Bulgu | Kanıt | Düzeltme | Durum |
|---|---|---|---|---|
| B1 | Ajan dosyaları fareyle taşımaya çalışıyor. | 25 Ara 15:39: 2 dakika, 15 adım, taşınan dosya 0. Dosya kaybı yok. | Dosya işi doğrudan yapılır, "geri al" çalışır. | ✅ |
| B2 | "Bunu ödevler klasörüne at" diye bir komut yok. | 15:40 | Dosya Gezgini'nde seçili dosya taşınır. | ✅ |
| B3 | Ajan kendi HUD penceresini kapatmaya çalışıyor. | 24 Ara 20:32: iki adım boşa gitti. | HUD'a kapatma tuşu gönderilmez. | ✅ |
| B4 | Açık uygulama öne gelmiyor (askıdaki görünmez pencere seçiliyordu); düzeltirken bulundu. | "Hesap makinesini aç ve hesapla" 5 adım boşa gitti. | Görünmeyen pencere sayılmaz; görevin ilk "X'i aç" adımı modele sorulmaz; işlem klavyeyle yazılır. | ✅ |

## Rahatsız eden

| # | Bulgu | Düzeltme | Durum |
|---|---|---|---|
| R1 | Her görevde "Durdurmak için Esc'e iki kez bas" diyor. | Yalnız "Başlıyorum." Esc×2 yine çalışır. | ✅ |

## Düzeltilmeyenler

- Yazı yazma oyunu: ajan her satırda ekrana yeniden baktığı için 4 sn'de bir satır yazıyor, kelime atlıyor.
- Uzaktan ya da gürültüde söylenen cümlenin yanlış duyulması ("Buyamadım sizi"): mikrofon kaynaklı.
- Uzun sohbet cevaplarında (ör. ders sorusu) Claude 4-6 sn yazıyor. Sonraki hız adımı: cevabı cümle cümle okumak.

## Düzeltme sonrası ölçüm (25 Ara 17:20-17:26, çalışan serviste)

| İş | Önce | Sonra |
|---|---|---|
| Sohbet sorusu, Jarvis/Ultron geçişinde | 3,0 sn (servis kayıtlarında 2,5-5,8) | 1,8-2,3 sn |
| "Dur dinleme sus" | 2,5 sn | 0,04 sn |
| Not defterine yazı | 25 sn (uzun yazı) | 1,7 sn (üç maddelik liste), 6,4 sn (uzun yazı, yalnız Claude süresi) |
| "Hesap makinesini aç ve çarp" | ilk deneme takıldı, düzeltirken 26 sn | 8 sn |

Gemini'nin ücretsiz modeli hâlâ zaman zaman yavaş (adım başına 1-3 sn); 3 sn'de cevap gelmezse öbür model de sorulur.
Gerçek mikrofonla denenmeyenler: Y2, Y4, A1. Dosya taşıma yalnız deneme klasöründe çalıştırıldı (gerçek İndirilenler'e dokunulmadı).
