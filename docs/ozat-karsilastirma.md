# halilozat/jarvis karşılaştırması (30 Aralık 2026)

Kaynak: https://github.com/halilozat/jarvis (23 Aralık sürümü, 100 yıldız). Belgesi ve kodun bir bölümü okundu, çalıştırılmadı.
**Lisans dosyası yok: kod, metin, prompt, görsel ve ses alınmaz.** Yalnız fikir düzeyinde esinlenilir, hepsi bizde sıfırdan yazılır.

| Konu | Onunki | Bizimki |
|---|---|---|
| Yapı | Tarayıcı sayfası + Node sunucusu, ağırlık Mac'te | Windows servisi (Python) + yerli Android uygulaması |
| Beyin | API anahtarı (Gemini, Groq, OpenAI...) | Claude aboneliği, ek ücret yok |
| PC'yi kullanma | Ekran okuma ve hazır akışlar | Ekranı görüp tıklayan, yazan, onay soran ajan |
| Telefon | Tarayıcıdan | Uygulama, internetsiz komut, telefonda Pilot |
| Okul, ders kaydı, belgeye soru, sınav | Yok | Var |
| Dolandırıcılık bekçisi | **Güçlü**: SMS, mail, link, puan ve gerekçe | Yalnız mail özetinde bir cümle |
| İki yapay zekanın tartışması | **Var** (Jarvis + Friday, tutanak) | Yok |
| Haber sahneleri, uzay, el kontrolü, kayıt modu | Çok gelişmiş, çekim için | Sade HUD |
| Kurulum sihirbazı ve sorun giderme | Çok iyi | Kurulum dosyası var |

## Alınan iki fikir
1. **Bekçi:** şüpheli mail ya da mesajda link nereye gidiyor, neden riskli. Bizde Gmail okuma zaten var, üstüne kurulur.
2. **Kurul:** onunkinde tek sağlayıcının modelleri rol yapıyor. Bizde Claude, Codex ve Gemini gerçekten ayrı üç yapay zeka ve abonelikleri var; soruyu birbirini görmeden cevaplar, sonra birbirlerinin itirazını görürler.

## Bilerek alınmayanlar
- X'te otomatik gezinme: X'in kurallarına takılabilir, hesap riski.
- Alkışla uyanma: mikrofonumuzun asıl sorunu yanlış duyma; yeni bir tetik bunu büyütür.
- Haber sahnesi, uzay, el kontrolü, kayıt modu: gösterişli ama Deniz'in 27 Aralık kararı "yeni görünüm değil, sağlamlık".
- SMS okuma: Android'de hassas izin ister; önce mail ve panodaki mesajla değeri görülsün.
