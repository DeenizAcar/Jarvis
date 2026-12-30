# Bellek ölçümü (31 Aralık 2026, gece)

`docs/inceleme-3112.md` §3'teki düzeltmenin öncesi ve sonrası. Çalışan Jarvis'e dokunulmadı: ölçüm ayrı bir süreçte, geçici veri
klasörüyle, yalnız ses tanımayı çalıştırarak yapıldı (`scripts/olcum/bellek.py`). "Önce" sütunu `763aac9` sürümünün kopyasıdır.
Her sürüm iki kez ölçüldü. Ekran kartı sayısı toplamdan farktır, başka programlar yüzünden ±200 MB oynuyor.

| Durum | Önce | Sonra | Hedef |
|---|---:|---:|---:|
| Jarvis içe aktarıldı, özel bellek | 547 MB | 66 MB | |
| Çalışırken özel bellek | 3877 MB | 3392 MB | ≤ 3,4 GB ✓ |
| Boşta özel bellek | 3877 MB (hiç inmiyor) | **1241 MB** | ≤ 1,3 GB ✓ |
| Çalışırken ekran kartı | +2,2 GB | +2,2 GB | |
| Boşta ekran kartı | +2,2 GB | **+0,0 ve +0,2 GB** (iki ölçüm) | ≤ +0,2 GB, biri sınırda |
| Boşaltılmış modelle ilk söz | | 2,2 ve 2,4 sn | |
| Bunun ek beklemesi (yüklü modelde 0,33-0,39 sn) | 0 | 1,8 ve 2,0 sn | ≤ 2,0 sn, biri sınırda |

RAM'de tutulan yer (deneme sürecinde ~790 MB) boşaltmayla hemen azalmıyor; Windows onu gerektikçe geri alıyor.

## Ne değişti

- `jarvis/main.py`: `OPENBLAS_NUM_THREADS=1`. numpy'nin kullanılmayan tamponları gitti (−0,48 GB).
- `jarvis/voice/stt.py`: 10 dakika ses işi olmazsa model ekran kartından iner (`[voice] stt_bosalt_dakika`, 0 = hiç inmesin).
  Sürekli dinleme açıkken, HUD dinletirken, Tab basılıyken, ders ya da deneme kaydı, ajan görevi, kaydırma, haber ve Kurul sürerken inmez.
- Model, konuşma başlarken arkada geri yüklenir: Tab, bas-konuş, HUD'un dinlemeye başlaması, telefondan ses gelmesi. Yani ek beklemenin
  çoğu konuşurken geçer. Kısa Tab basışı (yazı yazarken) modeli yüklemez, yalnız basılı tutmak yükler.
- Ekran kartı o an doluysa (oyun) işlemciye düşer; sonraki boşaltmadan sonra kartı yeniden dener.

Açılıştan uzun süre sonra, model dosyası Windows'un disk önbelleğinden çıkmışsa ilk yükleme daha uzun sürebilir (günlükte soğuk açılış
24-33 sn görülmüştü). Bu gece ölçülemedi. `service.log`'da "Whisper geri yüklendi (… sn)" 5'i aşarsa `stt_bosalt_dakika = 30` yapılmalı.

## int8_float16 denendi, varsayılan olmadı

| | float16 | int8_float16 |
|---|---:|---:|
| Çalışırken özel bellek | 3392 MB | 2377 MB |
| Çalışırken ekran kartı | +2,2 GB | +1,2 GB |
| Boşaltılmış modelle ilk söz | 2,2-2,4 sn | 3,4 sn |
| Bozulmuş sentez seste doğru komut (200) | 122 | 122 |
| Aynı sette yanlış iş | 4 | **5** |
| Komut olmayan sözde yanlış iş (48) | 0 | 0 |

Kural "yanlış iş artmasın" idi, bir arttı; varsayılan `float16` kaldı. Fark tek örnek, kesin bir kötüleşme sayılmaz.
İsteyen `[voice] stt_compute = "int8_float16"` ile 1 GB daha kazanır. Deniz'in kendi kayıtları kullanılmadı.
