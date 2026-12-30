# Jarvis haber sahnesi

## Deneme

1. PC HUD’u açıkken **“Jarvis, aydınlat beni”** veya **“Gündemde ne var?”** de. Jarvis ilk kaynağın adını ve başlığını okur. Görünür HUD, konuşma bittikten ve kart en az 12,5 saniye göründükten sonra ilerler. Son kartta bekler.
2. **“Sonraki”**, **“geri”**, **“bunu aç”** ve **“dur”** komutlarını dene. Açma komutu başlığın asıl yayınını PC tarayıcısında açar. Düğmeler de aynı kartı yönetir. Esc sahneyi kapatır. Otomatik geçişte aynı karta bakan iki HUD tek ilerleme yapar.
3. **“Ekonomi haberleri”** bölüm seçer. **“Galatasaray haberleri”** spor akışlarını takım adına göre süzer. Başka konular için genel akışların başlık ve açıklamalarında arama yapılır.
4. PC’de **“bunu telefona gönder”** de. Android 0.8.8 (31) veya daha yeni eşleşmiş uygulamada bildirime dokun. Kaynak fotoğrafı varsa kartla görünür. **Kaynağı aç** yazının bağlantısını açar.
5. **“Ekran görüntüsünü telefona gönder”** yalnızca doğrudan PC komutuyla o anda etkin monitörün tek karesini alır. Gizlilik kapısı hassas ön pencereyi reddeder ve arkadaki hassas pencereleri maskeler. Haber gönderirken ekran alınmaz.
6. **“Günaydın”** hava ve genel başlıkları günceller. Mevcut `#greet` açılışı son bir saatlik hava bilgisini, telefon takviminden sıradaki ders veya etkinliği ve son 24 saatte yayımlanan en çok üç kayıtlı başlığı 16 saniye gösterir. Yeni bir RSS veya hava sorgusu başlatmaz. Önbellek boşsa eksik bilgiyi belirtir. Oturum açma ayarı değiştirilmedi.

## Veri ve sınırlar

TRT Haber, Habertürk ve NTV akışları komut üzerine okunur. Genel bültende son 48 saatteki, konu verildiğinde (bölüm, takım, sözcük) son 7 gündeki yayınlar arasından en çok beş olay seçilir. NTV yalnız genel bültende ve serbest sözcük aramasında kullanılır: bölüm akışları bayat ya da taşınmış. Aynı bağlantı, aynı başlık veya sayılar tutarken güçlü sözcük benzerliği birleştirme nedenidir. Aynı yayının çok benzer iki başlığı, sayısı değişse de tek karttır. Çok farklı başlıklar ayrı kalabilir, birbirine yakın olaylar karışabilir. Kaynak sayısı farklı yayınların sayısıdır. Bağımsız doğrulama anlamına gelmez.

Başlık, varsa kısa açıklama, saat ve görsel aynı yayından gelir. Sayı başlıktan seçilir. Başlıklar modele özetletilmez. Fotoğrafsız haberde HUD çizgisel küre gösterir. Kaynaklar yanıt vermezse boşluklar uydurma haberle doldurulmaz.

Telefonun mevcut fotoğraf biçimi yalnız telefonda çekilen kareyi gösteriyordu. Gelen kart için küçük bir Android görüntüleyicisi eklendi. FCM üzerinden genel bildirim ve rastgele kayıt numarası gider. Kartın kendisi, eşleşmiş cihaz kimliğini doğrulayan mevcut Bearer bağlantısıyla alınır. Tek bir bildirim kayıtlı telefon gerekir. En çok beş kart PC belleğinde 15 dakika tutulur. Servis yeniden başlarsa kartlar kaybolur. Bildirim kabulü, telefonda açıldığı anlamına gelmez.

## Canlı deneme (31 Aralık 2026, 01:00 civarı, düzeltmeden sonra)

| İstek | Kart | Görselli | Yayınlar | Süre |
|---|---:|---:|---|---:|
| genel | 5 | 5 | NTV, Habertürk, TRT Haber | 1,5 sn |
| galatasaray | 5 | 5 | Habertürk | 2,0 sn |
| ekonomi | 5 | 4 | Habertürk, TRT Haber | 1,8 sn |

Aynı başlıkla başlayan iki kart çıkmadı. Önceki denemede genel bültende iki kart görselsizdi, Galatasaray araması boş dönüyordu. Habertürk'ün sertifika hatası bu denemede görülmedi; önlemi (certifi listesi, olmazsa Windows deposuyla ikinci deneme) yalnız sahte hatayla sınandı.

## Çevrimdışı kontrol

`server` içinde `uv run --no-sync python tests/test_haber.py` sahte RSS, Atom, görüntü, takvim ve telefonla çalışır. `test_ultron2.py` yerel API yetkilerini, `test_router.py` komutları sınar. Android için `android` altında `gradlew --offline :app:testDebugUnitTest :app:assembleDebug` kullanılabilir.

Aşağıdaki kareler kurgusal demo verisidir. Yerel HTML dosyasını belirtilen ekle açmak mikrofon, ses, ağ veya eşleşme gerektirmez. Demo düğmeleri gerçek işlem yapmaz.

### 1 · Birleşik haber

`hud/index.html?ek=haber#demo`

![Örnek üç kaynaklı haber ve rüzgâr türbinleri](haber-haber.png)

### 2 · Tek kaynak

`hud/index.html?ek=tek#demo`

![Fotoğrafsız tek kaynaklı örnek haber](haber-tek.png)

### 3 · Günaydın

`hud/index.html?ek=sabah#demo`

![Örnek hava, ders ve son üç başlık](haber-sabah.png)
