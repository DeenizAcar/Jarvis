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
| Reply-To gönderen adresinden farklı | 20 |
| Authentication-Results içinde SPF, DKIM, DMARC başarısızlığı | sırasıyla 20, 20, 35 |
| Riskli ek uzantısı | 50 |

Marka karşılaştırması Google, Microsoft, Apple, GitHub ve PayPal için ilgili .com alanını ve alt alanlarını tanır. Diğer meşru hizmet alanlarını kaçırabilir. Başlıktaki doğrulama sonuçlarını okur, kendisi imza doğrulamaz. Başarılı veya eksik sonuçlar puan düşürmez. Düz metne kopyalanınca görünmeyen bağlantı hedefi denetlenemez.

## Sahte veri ölçümü

`server` içinde `uv run --no-sync python tests/test_bekci.py` ile yeniden üretilebilir. 30 kurgu örneğin tamamı testte yer alır. Beş kurumun adını taşıyan örnekler de kurgudur. Gerçek posta kullanılmadı.

| Beklenen | Adet | 0–19 | 20–49 | 50–100 | Yanlış alarm | Kaçırma |
|---|---:|---:|---:|---:|---:|---:|
| Zararlı | 10 | 1 | 0 | 9 | — | 1/10 |
| Şüpheli | 8 | 0 | 8 | 0 | — | 0/8 |
| Zararsız | 12 | 10 | 2 | 0 | 2/12 | — |

20 puanlık uyarı eşiğinde zararsız etkinlik davetindeki kısa bağlantı ve bültendeki farklı yanıt adresi yanlış alarma yol açtı (%16,7). Bağlantısız sahte destek çağrısı kaçtı (zararlıların %10'u). Bu küçük örnek kümesindeki oranlar gerçek posta trafiğine genellenemez.
