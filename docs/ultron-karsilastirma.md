# OpenUltron karşılaştırması (24 Aralık 2026)

Kaynak: https://github.com/codeWithNitish01/OpenUltron (Apache-2.0). Yalnız okundu, kurulmadı. PC tarafında kod
alınmadı; telefondaki Pilot ve anında komutlar onların Kotlin kodundan uyarlandı (lisans notu: `android/UCUNCU-TARAF.md`).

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
| 7 | Mail | **Eklendi** (`modules/posta.py`): okur, özetler, taslak yazar; asla göndermez. Gmail uygulama şifresi Deniz'de. |
| 8 | Masaüstü küresi | **Eklendi** (`modules/kure.py`): "küreyi göster/gizle", "insansı görünüme geç", "küre görünümü". |
| 9 | Telefonda anında komutlar | **Eklendi** (APK 0.6.0, `phone/`): fener, alarm, zamanlayıcı, ses, müzik, pil, arama, uygulama; PC kapalıyken de. |
| 10 | Kamera | **Eklendi**: sohbetteki kamera düğmesi, "menüyü çevir", "şuna bak". Google'a değil Claude'a gider, saklanmaz. |
| 11 | Telefonda Pilot | **Eklendi** (`pilot/`): "telefonda WhatsApp'tan Ali'ye geliyorum yaz". Beyni PC'deki Claude. |
| 12 | Ses kimliği (Voice ID) | Deniz: şimdilik hayır (24 Ara). |
| 13 | Telegram, API anahtarlı modeller | Kurallar gereği eklenmeyecek. |

Şifre, kart ve anahtar gibi görünen metin saklanmaz ve panodan gönderilmez. Kalıpla tanınır; her gizli metni yakalayacağı
garanti değildir. Pano, Claude'a yalnız "özetle/çevir/düzelt/açıkla" denince gider.
