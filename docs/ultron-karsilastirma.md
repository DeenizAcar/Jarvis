# OpenUltron karşılaştırması (24 Aralık 2026)

Kaynak: https://github.com/codeWithNitish01/OpenUltron (Apache-2.0). Yalnız okundu, kurulmadı. **Kod alınmadı**, fikirler
Jarvis'in kendi yapısıyla yeniden yazıldı; bu yüzden lisans notu gerektiren bir parça yok.

Jarvis'te zaten olanlar: sesli konuşma ve uyandırma, ekranı görüp kullanan ajan, telefon uygulaması, takvim, okul,
Spotify, ışık, zamanlayıcı, özetler, video üretimi/paylaşımı, onaylı riskli işlemler.

| Sıra | Eksik | Durum |
|---|---|---|
| 1 | Kişisel hafıza | **Eklendi**: "aklında tut: …", "aklında ne var", "… notunu sil" (onaylı). Sorunla ilgili notlar Claude'a bağlam olur. |
| 2 | Pano | **Eklendi**: "panoda ne var", "panoyu özetle / çevir / düzelt / açıkla". |
| 3 | PC sağlığı | **Eklendi**: "bilgisayar ne durumda", "en çok ram ne yiyor". Yalnız okur. |
| 4 | Başkası varken gizlilik | **Eklendi**: "misafir var" / "misafir gitti". Kişisel cevaplar sesli okunmaz, ekrana yazılır. |
| 5 | Ses kimliği (Voice ID) | Eklenmedi: yeni model indirmek gerekir, Deniz'in kararı. |
| 6 | Kamera | Eklenmedi: görüntü Google'a gider, Deniz'in kararı. |
| 7 | Telegram, API anahtarlı modeller | Kurallar gereği eklenmeyecek. |

Şifre, kart ve anahtar gibi görünen metin saklanmaz ve panodan gönderilmez. Kalıpla tanınır; her gizli metni yakalayacağı
garanti değildir. Pano, Claude'a yalnız "özetle/çevir/düzelt/açıkla" denince gider.
