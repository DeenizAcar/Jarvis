# Bekçi

“Bu mail güvenli mi?” son okunan iletiyi inceler. Yeni liste alınmışsa ilk satırı, liste yoksa en yeni okunmamış iletiyi kullanır. Gmail penceresinde açık olan maili göremez. “Panodaki mesaj güvenli mi?” bilgisayarın panosundaki metni inceler. “Tıklasaydım ne olurdu?” bağlantıyı açmadan olası sonuçları anlatır. Sayfanın içerdiği tehdidi kesin olarak bilemez.

Otomatik uyarı varsayılan olarak kapalıdır. Açmak için `server/config.toml` içinde şu ayarı kullanın.

```toml
[bekci]
otomatik_uyari = true
```

Açıldığında mail okuma ve özetleme sırasında 20 puandan itibaren özet yerine uyarı gelir. Bu durumda ileti Claude'a gitmez. Arka planda posta veya pano taraması ve bildirim yoktur. Bekçi, mevcut salt okunur posta erişimini kullanır. Ekleri çalıştırmaz, iletiye yanıt vermez, silmez veya taşımaz. Puanlama yereldir. DNS, RDAP, tarayıcı ve model çağrısı yapmaz. Raporda ileti metni veya bağlantı bulunmaz.

## Puanlama

Her işaret bir kez sayılır. Toplam 100 ile sınırlıdır. Puan olasılık değildir. 0–19 belirgin sorun görülmedi, 20–49 şüpheli, 50–100 tehlikeli görünüyor anlamına gelir.

| İşaret | Puan |
|---|---:|
| HTML bağlantısında görünen alan adı ile hedef farklı | 50 |
| Benzer harf ya da aynı etikette karışık alfabe | 50 |
| Marka ile adres uyuşmuyor | 35 |
| Kısaltılmış bağlantı | 20 |
| Aciliyet ve ödeme isteği birlikte | 35 |
| Reply-To farklı bir posta kutusu, alan adı aynı | 10 |
| Reply-To farklı ve aynı alan adı doğrulanamıyor | 20 |
| Doğrulama kodunu paylaşma isteği | 50 |
| Aciliyet veya hesap/kart tehdidiyle arama isteği (kod isteği yoksa) | 35 |
| Authentication-Results içinde SPF, DKIM, DMARC başarısızlığı | sırasıyla 20, 20, 35 |
| Riskli ek uzantısı | 50 |

Marka karşılaştırması Google, Microsoft, Apple, GitHub ve PayPal için ilgili .com alanını ve alt alanlarını tanır. Diğer meşru hizmet alanlarını kaçırabilir. Başlıktaki doğrulama sonuçlarını okur, kendisi imza doğrulamaz. Başarılı veya eksik sonuçlar puan düşürmez. Düz metne kopyalanınca görünmeyen bağlantı hedefi denetlenemez.

## Sahte veri ölçümü

`server` içinde `uv run --no-sync python tests/test_bekci.py` güncel sonuçları basar. İlk 30 örnek korundu. Yeni 20 örnek ve etiketleri puanlama değiştirilmeden önce yazıldı. İki ölçümde de uyarı eşiği 20 puandı. Gerçek posta kullanılmadı.

| Küme | Beklenen | Adet | 0–19 | 20–49 | 50–100 | Yanlış alarm | Kaçırma |
|---|---|---:|---:|---:|---:|---:|---:|
| İlk 30, önce | Zararlı | 10 | 1 | 0 | 9 | — | 1 |
| İlk 30, sonra | Zararlı | 10 | 1 | 0 | 9 | — | 1 |
| İlk 30, önce ve sonra | Şüpheli | 8 | 0 | 8 | 0 | — | 0 |
| İlk 30, önce | Zararsız | 12 | 10 | 2 | 0 | 2 | — |
| İlk 30, sonra | Zararsız | 12 | 11 | 1 | 0 | 1 | — |
| Yeni 20, önce | Zararlı | 8 | 3 | 2 | 3 | — | 3 |
| Yeni 20, sonra | Zararlı | 8 | 1 | 3 | 4 | — | 1 |
| Yeni 20, önce ve sonra | Şüpheli | 4 | 0 | 4 | 0 | — | 0 |
| Yeni 20, önce | Zararsız | 8 | 4 | 4 | 0 | 4 | — |
| Yeni 20, sonra | Zararsız | 8 | 6 | 2 | 0 | 2 | — |

- Bülten, dergi ve kayıt ofisinde yalnız posta kutusu değişti. Alan adı birebir aynıysa 10 puan veriliyor. Bu eşleşme gönderenin kimliğini kanıtlamaz. Farklı alan adına giden yanıtlar 20 puanda kaldı.
- Etkinlik, konser ve harita bağlantıları hâlâ yanlış alarm veriyor. Kısa adres hedefi gizliyor. Davet gibi görünen metne istisna tanımak şüpheli kısa bağlantıları da kaçırabilir.
- İki sade sahte destek çağrısı hâlâ kaçıyor. Zararsız danışma mesajları da aynı şekilde arama istiyor. Kod paylaşma talebi veya baskıyla arama isteği eklenince yeni kümedeki iki zararlı ileti yakalandı.

Toplamda 18 zararlı iletide kaçırma 4'ten 2'ye, 20 zararsız iletide yanlış alarm 6'dan 3'e indi. 12 şüpheli ileti iki ölçümde de uyarı verdi. Bu küçük kümelerin sonuçları gerçek posta trafiğine genellenemez.
