# 3. Yenilikler: 47 fikir

Değer 1–5. Zorluk: K küçük (bir oturum), O orta (birkaç oturum). **Karar** = senin onayın gerekir (indirme, izin, veri).
Kaynaklar ve ayrıntılı tasarımlar: [ek/ham-arastirma.md](ek/ham-arastirma.md).

## 3.1 Jarvis nerede duruyor?

| | Jarvis | Home Assistant | OpenVoiceOS / Leon | Pipecat / LiveKit |
|---|---|---|---|---|
| PC'yi kullanma | **var** | yok | yok / bilinmiyor | yok |
| Okul, ödev, telefondan onay | **var** | yok | yok | yok |
| Konuşurken sözünü kesme | **yok** | bilinmiyor | bilinmiyor | var |
| Cümlenin bittiğini anlama | sessizlikle | kısmen | yok / bilinmiyor | var |
| Kalıcı hatırlatma | **var (yeni)** | var | var / bilinmiyor | kendin yaparsın |
| Uzun süreli hafıza | yok | bilinmiyor | kısmen | yok |
| Akıllı ev çeşidi | 1 ışık | **çok** | kısmen | yok |

Sonuç: başka bir sisteme geçme. Jarvis PC ve okul tarafında önde; sohbet akışı ve hafızada geride. Eksikleri parça parça ekle.

## 3.2 İlk 10 (önerdiğim sıra)

| Sıra | Fikir | Ne kazandırır | Değer | Zorluk | Karar |
|---|---|---|---|---|---|
| 1 | **Söz kesme**: Jarvis konuşurken "Jarvis, dur" diyebilmek | En doğal his | 5 | O | – |
| 2 | **Gizlilik kapısı**: "misafir var" deyince not/devamsızlık/mesaj sesli okunmaz, ekrana yazılır | Utandırmaz | 5 | K | – |
| 3 | **Oyun yöneticisi**: oyun açılınca Whisper'ı bırak, dinlemeyi durdur | Oyunda FPS ve bellek | 5 | O | – |
| 4 | **Kendi ses test setin**: "bunu test için sakla" | Her ses değişikliği senin sesinle ölçülür | 5 | K | evet |
| 5 | **Telefonda tek dokunuş**: hızlı ayar kutusu, sonra yan tuş | Uygulama açmadan konuş | 5 | O | evet |
| 6 | **Çevrimdışı widget**: sıradaki ders, en yakın ödev; PC kapalıyken de | Tek bakışta | 5 | O | evet |
| 7 | **Jarvis'e paylaş**: afiş/ekran görüntüsü → tarih → takvim | Elle yazmazsın | 5 | O | evet (görsel Google'a gider) |
| 8 | **Claude Code köprüsü**: "Claude bitirdi / onay bekliyor" | Başında beklemezsin | 5 | K | evet (ayar) |
| 9 | **Smart Turn**: sesinden cümlenin bittiğini anlar | Sözünü kesmez, daha hızlı | 5 | O | evet (indirme) |
| 10 | **Anlamsal yönlendirici, gölge modda** | Kaçan komutları yakalar | 4 | O | evet (indirme) |

## 3.3 Tüm liste

**Konuşma ve ses**
1. Smart Turn (ilk 10) · 2. Söz kesme (ilk 10)
3. ✅ Duraklayınca önden yazıya çevirme (HUD'da yapıldı)
4. Whisper'a oyun, uygulama, liste ve ders adlarını kendiliğinden öğretme: 4, K
5. "Onu demedim, X dedim" → yanlış duyuşu öğrenir: 4, K
6. "Tekrar et", "yavaş söyle", "ekrana yaz": 3, K
7. Kendi ses test setin (ilk 10) · 8. Anlamsal yönlendirici (ilk 10)
9. "Neden öyle yaptın?" → son kararını anlatır: 3, K
10. Pazar özeti: bu hafta anlamadığım cümleler ve önerilen kalıplar: 4, K
11. İsim söylemeden devam ederken sesini tanıma: 3, O, karar
12. ElevenLabs bütçesi: kredi ay sonuna yetsin diye yedek sese geçme: 3, K
13. Sık cevapları gece önceden seslendirme: 3, K
14. FreyaTTS (yerel Türkçe ses) ile ElevenLabs'i kör karşılaştırma: 3, O, karar

**PC**
15. Claude Code köprüsü (ilk 10) · 16. Oyun yöneticisi (ilk 10)
17. Sen kod yazarken Claude kotasını sana bırakma: 3, K, karar
18. Pilde Whisper'ı kapatma: 3, K
19. Gizlilik kapısı (ilk 10)
20. Her yerden mikrofonu kapatan tuş, görünür işaretle: 3, K
21. Çalışma oturumu: sessiz profil, ışık, Discord kapalı, sayaç, derse yazılan süre: 4, K
22. "Bugün ne kadar çalıştım, ne kadar oynadım?": 3, O, karar (gizlilik)
23. "Repo durumu", "son commit", "testleri çalıştır": 3, K
24. Gece denetimi: Spotify/SmartThings arayüzü değişmiş mi: 4, K
25. HUD'da sonuç kartları (ödev tablosu, devamsızlık çubukları): 4, O

**Telefon**
26. Yan tuş ve hızlı ayar (ilk 10) · 27. Widget (ilk 10) · 28. Paylaş/fotoğraf (ilk 10)
29. 🟡 Kalıcı hatırlatma yapıldı; PC kapalıyken çalan telefon alarmı kaldı: 4, K
30. Yatma saati: "yarın 08:30'da dersin var, alarm kurayım mı?": 4, K
31. Ajan görevi için canlı bildirim (Android 16): 2, K
32. "Bunu telefona gönder" / "bunu PC'de aç": 4, K
33. "Ödev dosyamı telefona gönder": 3, O, karar
34. Telefonda şifreli yedek: 3, O, karar
35. Eve gelince karşılama, çıkınca kilitleme: 2, O, karar

**Okul**
36. Ders programı PDF'inden sınav ve ödev tarihleri (önce özet, sonra ekle): 5, O, karar
37. Teslim tarihinden geriye çalışma planı: 4, O, karar
38. "Sıradaki dersim nerede, ne zaman?": 4, K
39. Yeni ders materyali bildirimi ve indirme: 4, O, karar
40. IEULearn duyuruları (ders iptali, sınıf değişikliği): 5, K–O
41. Kendi notlarından sesli quiz: 4, O, karar (kota)
42. Ders kaydı → özet: 4, O, karar (izin kuralları)
43. "Finalden kaç almalıyım?": 3, K
44. Yemekhane menüsü: 2, K (sayfa doğrulanmadı)
45. Otobüs/İZBAN saatleri: 3, O, karar (veri doğrulanmadı)
46. "Not al: …" ve akşam gözden geçirme: 4, K
47. "Dün ne yaptım?": 3, O, karar

**Ek (testte çıktı):** "10 dakika sonra ışığı kapat": gecikmeli komut: 4, K.

## 3.4 Yapma dediğim 10 şey

1. SmartThings API: **artık ücretli** (~4,99 $/ay, 15 Aralık 2026'dan beri). Işık uygulama üzerinden kalsın.
2. Yerel dil modelini beyin yapmak: Türkçesi zayıf, oyun ve Whisper'la bellek kavgası.
3. Home Assistant / OVOS / Leon'a taşınmak.
4. LiveKit / Pipecat üstüne kurmak.
5. Telefonda sürekli "Jarvis" dinlemek: pil ve mikrofon kısıtları.
6. Kapatma/gönderme için sadece sesle yetki.
7. WhatsApp'ın gayriresmî API'si: hesap kapatılabilir.
8. Sürekli ekran/ses kaydıyla "her şeyi hatırlama".
9. Kendi kodunu onaysız değiştiren Jarvis.
10. Gerçek kişilerin sesini kopyalamak.
