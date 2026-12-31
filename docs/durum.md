# Durum penceresi

Bilgisayarın sağ altında küçük bir pencere: en üstte senden beklenenler, sonra çalışan işler, limitler ve son güncelleme saati.
Yapay zeka ve internet kullanmaz. **31.12.2026 12:07'den beri canlıda** (Deniz onayladı; yalnız pencere dosyaları alındı, `gece/haber` dalının öbür işleri değil).

![Pencere](durum/pencere.png)

Pencere gerçek, içindeki **veri örnek**: bu repo herkese açık, gerçek liste ise özel. Gerçek ekip verisiyle de açılıp bakıldı,
o görüntü yalnız bu bilgisayarda (`.ekip/pencere-gercek-veri.png`, git'e girmez). Ekran o sırada kararmış olabildiği için
ekranın fotoğrafı değil, pencerenin kendi çizdiği görüntü Windows'tan istendi (`PrintWindow`).

## Veri nereden gelir
Pencere yalnız `C:\GitHub\ekip-durum\durum.json` dosyasını **okur**; telefondaki ile aynı veridir. Dosyayı `ekip/durum.py`
10 dakikada bir yazar (bu deponun parçası değil). Pencerenin kendi betiği, sunucu ucu ve Jarvis ayarı yoktur.

Gösterdikleri, yukarıdan aşağıya: benden beklenenler, çalışanlar (ve limitte ya da bellek yüzünden duranlar), limitler
(Claude, Codex, Gemini; 5 saatlik ve haftalık kalan, yenilenme saati), **bu hafta en çok yakan 3 proje** (yalnız Claude;
Codex ve Gemini sayılmaz) ve son güncelleme saati.

## Açmak

    pythonw scripts\durum\pencere.pyw

Yalnız Python 3.12 ister, paket gerekmez. Çıplak `pythonw` Store kısayoluna gidebilir; `server\.venv\Scripts\pythonw.exe` kullan.
İkinci kez açılan kopya kendini kapatır. Seçenekler: `--dosya --ayar --dil en|tr`. Dosya verilmezse deponun yanındaki
`ekip-durum\durum.json` okunur.

## Pencere nasıl davranır
- Tıkla: tek satıra küçülür, yine tıkla: büyür. Sürükle: yer değiştirir, yeri hatırlanır (`%LOCALAPPDATA%\Jarvis\durum-pencere.json`).
- Sağ tık menüsünde "Kapat" var, kapatmadan önce sorar.
- Üstte durur ama öne atlamaz; yazı yazarken ya da oynarken klavye sende kalır.
- Aynı ekranda tam ekran uygulama varken gizlenir, o kapanınca döner. Öbür ekrandaki tam ekran uygulama gizlemez.
- Veri 25 dakikadan eskiyse saat turuncu olur, "eski" yazar ve limit çubukları grileşir. Beklenenler listesi dosyada
  yoksa "Senden bir şey beklenmiyor" demez, "Liste okunamadı" der.
- Yenilenme saati geçmiş bir limitte eski yüzde değil "bilinmiyor" yazar.
- Dosyada eksik ya da bozuk bir alan varsa yalnız o parça boş kalır. Dosya yarım okunursa eldeki veri kalır, sonraki turda yeniden okunur.
- Dil: Windows Türkçeyse Türkçe, değilse İngilizce. Listedeki iş adları yazıldığı dilde kalır.

## Canlıya almak
1. Dalı `main`e al, `C:\GitHub\Jarvis`i güncelle. Servisi yeniden başlatmak gerekmez.
2. Pencereyi yukarıdaki komutla aç. Her açılışta gelsin istersen `shell:startup` klasörüne kısayolunu koy.

## Geri dönüş
Pencereyi "Kapat" ile kapat, başlangıç kısayolunu ve `durum-pencere.json`u sil. Jarvis'in başka hiçbir işi buna bağlı değil.

## Denendi
- `server/tests/test_durum.py`: 13 test (okuma, eksik ve bozuk alan, hesaplar, ikinci kopya). Pencere açmaz.
- Gerçek pencere örnek veriyle (İngilizce) ve gerçek `durum.json` ile (Türkçe) açılıp görüntüsüne bakıldı.
- Küçülme, sürükleme, yer hatırlama ve klavye odağının kaymaması önceki sürümde gerçek pencerede denendi; o kod değişmedi.
- Tam ekranda gizlenme, ekranı kaplayan görünmez bir deneme penceresiyle denendi, **gerçek oyunla denenmedi**.
- %150 ölçek hesapla zorlanarak denendi; gerçek %125/%150 ekranda denenmedi.
- Sağ tık menüsü ve "Kapat" sorusu elle denenmedi.
