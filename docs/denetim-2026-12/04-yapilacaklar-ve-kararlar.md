# 4. Yapılacaklar ve kararlar

## 4.1 Senin yapacakların (sırayla)

1. **PC'de Tailscale'i düzelt.** 23 Aralık gecesi "giriş yapılmamış, bağlanıyor" durumunda takılıydı; bu haldeyken telefon Jarvis'e ulaşamaz.
   Saatin yanındaki Tailscale simgesine sağ tıkla: giriş isterse gir. Olmazsa **yönetici Terminal**'de:
   ```powershell
   Restart-Service Tailscale
   ```
2. **Telefonda Tailscale'i aç** (birkaç gündür çevrimdışı), sonra Jarvis'i aç. "Güncelleme hazır" çıkarsa 0.5.5'i kur.
3. **Ayarlar → "Bildirim kaydını yenile"** (0.5.5'ten sonra buna gerek kalmamalı).
4. İstersen, **yönetici Terminal**'de görevi yeniden kur; öncelik görevin kendisinde de düzelir (şart değil, servis kendi düzeltiyor):
   ```powershell
   C:\GitHub\Jarvis\scripts\jarvis-servis.ps1 kur
   ```

## 4.2 Gündüz denenecekler (~10 dakika)

- [ ] HUD: "Jarvis, saat kaç?" Cevap eskisinden çabuk mu? Sözünü erken kesiyor mu?
- [ ] HUD: cümlenin ortasında kısa dur, devam et. Tek cümle olarak anlamalı.
- [ ] HUD: M ile kapat. Windows'un mikrofon işareti sönmeli.
- [ ] HUD: kulaklığı çıkar/tak, sonra konuş.
- [ ] "Işığı aç ve müziği aç" (ikisi de olmalı).
- [ ] "Bilgisayarı uyut" → hemen "iptal" (uyumamalı).
- [ ] "2 dakika sonra bana su içmeyi hatırlat" → servisi yeniden başlat → yine de hatırlatmalı.
- [ ] "Bilgisayarda bir sorun var" (fare oynamamalı).
- [ ] Telefon: geri tuşu → "Programdan çıkmak istiyor musunuz?"
- [ ] Telefon: Ayarlar'da adresi değiştir, geri → "Kaydetmeden çıkılsın mı?"
- [ ] Ajan: Not Defteri'ne bir şey yazdır; onay sorusunda Esc×2 → durmalı.
- [ ] Bir sonraki oturum açılışından sonra "kendini kontrol et".

## 4.3 Senin kararını bekleyenler

| # | Karar | Önerim |
|---|---|---|
| 1 | Smart Turn + Silero (küçük, ücretsiz modeller) indirilsin mi? | Evet |
| 2 | Kendi ses kayıtlarından test seti (sadece PC'de durur) | Evet |
| 3 | Claude Code köprüsü (Claude ayarına kanca ekler, içerik göndermez) | Evet |
| 4 | Telefon: hızlı ayar kutusu ve yan tuş (yan tuşta Gemini'nin yerine geçer) | Kutu evet, yan tuş dene |
| 5 | Widget için ek kütüphane | Evet |
| 6 | Paylaşılan fotoğrafın Google'a (Gemini) gitmesi | Sadece sen paylaşınca |
| 7 | Ajan banka/şifre yöneticisi penceresindeyken ekran görüntüsü Gemini'ye gitsin mi? | ✅ Karar: engelle. **Yapıldı** (23 Ara, `agent/privacy.py`) |
| 8 | Güzin duyurusu telefon sessizdeyken konuşsun mu? | ✅ Uyarı tamamen kaldırıldı (23 Ara, APK 0.5.6) |
| 9 | Anlamsal yönlendirici modeli (e5-small) | Önce gölge modda |
| 10 | FreyaTTS denemesi (~1,5 GB ekran kartı belleği) | Sonra |
| 11 | Ses kimliği | Sonra; asla tek başına yetki değil |

## 4.4 Açık kalan teknik işler

| Öncelik | İş |
|---|---|
| ✅ | Hassas pencerelerde ekran görüntüsünü kesmek (karar 7): yapıldı |
| 2 | Işık, Spotify ve ajan için ortak fare kilidi |
| 3 | Ses akışı ve sürekli açık PowerShell (hız raporu 2.5) |
| 4 | Whisper'ın "konuşma yok" olasılığını kullanmak |
| 5 | Android: kayıt süresi sınırı, yarım güncellemeyi bırakma, telefonda "bakıyorum" sesi |
| 6 | Learn ve OBS sayfaları için kayıtlı örnek sayfalarla test |
| 7 | Yedekten geri dönme tarifi (`docs/kurulum.md`) |
| 8 | 3 monitörde sol/sağ (sende 2 var) |
| 9 | Ajan: çok uzun yazıda sınır, yönetici penceresinde "oldu" dememe |

## 4.5 Önerdiğim sıra

1. **Bu hafta:** 4.1 ve 4.2, sonra gizlilik kapısı, ~~hassas pencere engeli~~ ✅, "not al", gecikmeli komut.
2. **Sonraki:** söz kesme, oyun yöneticisi, Claude Code köprüsü.
3. **Şubat'tan önce:** ders programı PDF'i, IEULearn duyuruları (yeni dönem başlıyor).
4. **Sonra:** widget, hızlı ayar kutusu, paylaş.
