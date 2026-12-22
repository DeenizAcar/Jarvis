# 2. Hız raporu ve "100 kat" değerlendirmesi

## 2.1 Kısa cevap: 100 kat oldu mu?

**Bazı parçalarda evet, bütünde hayır.** Konuşmayı bitirdiğin andan cevabı duyduğun ana kadar geçen süre ~1,3 sn'den tahminen ~0,9 sn'ye iner
(basit komut). Bunu 100 kat hızlandırmak mümkün değil: sürenin çoğu konuşmanın bittiğini anlamak, yazıya çevirmek, Claude'un düşünmesi ve ses üretmek.
Asıl kazanç, PC yoğunken yaşanan **saniyelerce takılmanın** kalkması.

| Ölçüm | Önce | Sonra | Kat | Not |
|---|---|---|---|---|
| Servisin basit isteğe cevabı, PC yoğunken | ortanca 2,5 sn, en çok 10 sn | ortanca 2,3 ms, en çok 14 ms | ~1000× | önce: takıldığı anlar; uyanıkken eskiden de 2–10 ms'ydi |
| 800 boşluklu mesaj | 9,7–22 sn | 0 ms | >1000× | hata düzeltmesi |
| "X'i aç" (saatte bir liste yenilenirken) | 1,8 sn | 0,24 ms | >1000× | ölçüldü (295 uygulama); servis açılınca ilk liste arka planda hazırlanır |
| Telefonun ilk durum isteği | 8–11 sn | beklemez | >100× | kod gereği; canlıda ölçülmedi |
| Servis açılınca HUD'un hazır olması | ortanca 21 sn (en çok 13 dk) | ~1 sn | ~20× | Tailscale beklenmiyor |
| HUD çizimi, boşta (kare başına) | 2,84 ms | 0,21 ms | 13× | önce/sonra aynı anda ölçüldü |
| HUD çizimi, konuşurken | 2,68 ms | 0,81 ms | 3,3× | aynı |
| Kodun yüklenmesi, PC %74 yükte | 8,0 sn | 2,8 sn | 2,8× | öncelik A/B testi |
| Cümle bitti → yazıya çevirmeye başlama | 800 ms | 380 ms | 2,1× | kod gereği |
| Fan gürültüsünde gereksiz ses parçası (10 dk) | 39 | 0 | – | sahte mikrofonla |
| Komutları kalıpla anlama | %65 | %95 | – | aynı 678 cümle |

## 2.2 En büyük sebep: servis düşük öncelikle çalışıyordu

Görev Zamanlayıcı, kurduğu her işi varsayılan olarak **düşük öncelikle** başlatır: işlemci "normalin altında", disk ve bellek "düşük".
Oyun, derleme ya da oturum açılışı sırasında Windows Jarvis'i en sona bırakıyor, belleğini diske atıyordu. Girişte Whisper'ın yüklenmesi
ortanca **61 sn**, en kötü **279 sn** sürmüş; aynı model elle başlatınca 3 sn.

- ✅ Servis açılır açılmaz kendini normal önceliğe alıyor (`jarvis/prio.py`). Yönetici izni gerekmiyor. Canlıda doğrulandı.
- Asıl sınav **bir sonraki oturum açılışı**: Whisper'ın girişte kaç saniyede yüklendiği henüz ölçülmedi.

## 2.3 Bir sesli komutun süresi nereye gidiyor

| Adım | Önce | Sonra (tahmin) |
|---|---|---|
| Konuşmanın bittiğini anlama | 800 ms | 380 ms |
| Yazıya çevirme | 406 ms (en kötü 21 sn) | ~400 ms (yeniden deneme 6'dan 2'ye indi) |
| Komutu anlama | 1–5 ms | aynı |
| Ses üretme: önbellekte / yeni | 12 ms / 780 ms | aynı |
| **Basit komut toplam** | **~1,3 sn** | **~0,9 sn** |
| **Claude'a giden soru toplam** | **~5,1 sn** | **~4,7 sn** |

Claude sorularında "bakıyorum" sesi artık 1 sn yerine 0,55 sn'de giriyor, yani sessizlik daha kısa.

## 2.4 Whisper ayarı karşılaştırması

27 kayıt (temiz, iki seviye gürültülü, saf gürültü): yeniden deneme 6'dan 2'ye inince metin **26/27 aynı**, "emin değil" sayısı değişmedi.
Kayıtlar Jarvis'in kendi sesiydi, senin sesin değil. Kendi sesinle test seti kurmak [03](03-yenilikler.md) içinde 7. fikir.

## 2.5 Sıradaki hız işleri (yapılmadı)

| İş | Kazanç | Zorluk | Neden bekliyor |
|---|---|---|---|
| Sesi üretilirken çalmak (akış) | yeni cümlede ~0,5 sn | orta | sesli deneme ister, gündüz |
| Işık/Spotify için sürekli açık PowerShell | komut başına ~0,7 sn (ölçüldü: 828 → 27 ms) | orta | ışık denemesi ister, gündüz |
| Işık betiğindeki sabit beklemeler | ~1 sn (tahmin) | küçük | aynı |
| Claude cevabını cümle cümle okumak | ilk ses ~1,5 sn (tahmin) | orta | ayrı iş |
| Tur sonunu anlayan küçük model (Smart Turn) | erken kesme azalır | orta | 8 MB indirme: senin kararın |

## 2.6 Uğraşmaya değmeyenler

Kalıp eşleştirme (1–5 ms), ayar okuma, veritabanı, anahtar okuma, ekran kartı belleği (8 GB'ın 3,9'u dolu). Bunlar zaten hızlı.

## 2.7 Tekrar ölçmek için

`scripts/olcum/`: `bench_live.py` (servis), `hud_ab.py` (HUD), `stt_ab.py` (Whisper), `run_corpus.py` (678 cümle). Ham rapor: [ek/ham-performans.md](ek/ham-performans.md).
