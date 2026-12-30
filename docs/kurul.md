# Kurul

PC’de Jarvis’e seslen ya da HUD’a yaz.

- “Jarvis, kurula sor: Yeni bir dili öğrenirken nereden başlamalıyım?”
- “Üçünüz ne dersiniz: Küçük bir proje için SQLite yeterli mi?”

Devam ederken **“dur”** de. Çalışan yerel çağrılar kesilir, kalan tur başlamaz. Daha önce sağlayıcıya ulaşmış bir soruyu geri çekemezsin.

![Sahte görüşlerle PC kartı](kurul.png)

## Sonucu okuma

Claude, Codex ve Gemini ilk görüşlerini birbirinden bağımsız verir. En az iki yanıt varsa her üye ilk görüşlerin tamamını görür, bir itiraz yazar ve desteklediği öneriyi seçer veya hiçbirini seçmez. İkinci turda üyeler birbirinin itirazını görmez.

Jarvis özeti yerelde hazırlar. Yalnız yanıt verenlerin tamamı aynı öneriyi açıkça seçtiğinde uzlaşma bildirir. İki oy çoğunluk olabilir. Eksik yanıtlar ve kota sorunları ilgili sütunda görünür. İlk tur en çok 45 saniye, iki tur toplam en çok 90 saniye ve altı çağrıdır. Otomatik hesap değişimi ve ek özet çağrısı yoktur.

PC HUD kartını × ile kapatabilirsin. İki dakika sonra ekrandan kalkar. Misafir modunda kart gizlenir ve özet sesli okunmaz. Telefondan gelen sorunun yanıtları telefona metin olarak döner, PC kartına çıkmaz.

## Gizlilik ve kurulum

Yalnız doğrudan sorduğun kısa metin (en çok 600 karakter) ve ikinci turda süzgeçten geçen ilk yanıtlar paylaşılır. Jarvis hafızadan, okul kayıtlarından, e-postadan veya panodan veri eklemez. Şifre, anahtar, kart veya kişisel kayıt işaretleri bulunan sorular yerelde reddedilir. Süzgeç her özel bilgiyi tanıyamaz. Gizli bilgi yazma. Yerel sohbet geçmişinde soru yerine “[Kurul sorusu]” görünür, sonuç metni kaydedilir. Sağlayıcıların kendi kayıt ve kota koşulları geçerlidir.

PC’de Claude köprüsünün çalışması ve resmi Codex ile Antigravity CLI oturumlarının açık olması gerekir. Codex geçici, salt okunur oturumda çalışır. Gemini için geçici klasörde araç listesi boş bir ajan tanımlanır. Eksik veya uyumsuz istemci varsa diğer üyeler devam eder.

## Çevrimdışı doğrulama

- Sunucu bağımlılıkları hazırken `server` içinde `uv run --no-sync python tests/test_kurul.py` çalıştır. Testler gerçek sağlayıcıya bağlanmaz.
- Kartı yeniden görmek için yerel `hud/index.html?ek=kurul&durum=idle#demo` sayfasını aç. Örnekteki tüm görüşler kurgusaldır.
