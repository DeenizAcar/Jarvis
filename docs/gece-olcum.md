# Gece ölçümü — Bekçi ve Kurul

30 Aralık 2026 · Dalın çıktığı `dd9b54b` ile `b63700c` karşılaştırıldı. Başlangıç sürümü Git arşivinden alındı. İki sürümde de aynı 692 cümle kullanıldı.

## Yönlendirici

| run_corpus.py | Başlangıç | Gece |
|---|---:|---:|
| Doğru | 657 | 657 |
| Yanlış yönlendirme veya beklenmeyen işlem (WRONG) | 22 | 22 |
| Kaçırılan komut (MISSED) | 12 | 12 |
| İstisna (EXC) | 1 | 1 |
| Doğru komut | 362/385 | 362/385 |
| Doğru reddedilen cümle | 295/307 | 295/307 |

Yanlış giden komut sayısı artmadı. Hata veren cümleler de aynı kaldı. Her iki sürümde “ekranda ne yazıyor” için test düzeneği ekranı okuyacak PowerShell çağrısını engelledi. Bu cümle istisna olarak sayıldı. Yönlendirici kodu değiştirilmedi.

Ölçümde `scripts/olcum/harness.py` Başlat menüsünü salt okunur tarıyor. Bu nedenle farklı Windows ortamlarının sonuçları doğrudan karşılaştırılamaz. Örneğin korumalı ortamda gece dalı 650 doğru verdi. Tabloda iki sürümün de aynı yerel uygulama listesini görebildiği koşu kullanıldı.

`benzer_olc.py` iki sürümde de 267 olumsuz cümlede 0 yanlış işlem ve 0 gereksiz soru buldu. `test_router.py` başlangıçta 238, gece dalında 243 kontrolü hatasız tamamladı. Eklenen beş kontrol Bekçi ve Kurul komutlarını kapsıyor.

## Sunucu testleri

Python 3.12.12 ile `server/tests/test_*.py` dosyalarının her biri ayrı süreçte, sırayla çalıştırıldı. `JARVIS_NO_SCHEDULER=1`, geçici veri dizinleri ve dış bağlantıları engelleyen Python denetimi kullanıldı. Gerçek Gmail, servis ve model çağrıları denenmedi.

| Tam koşu | Başlangıç | Gece |
|---|---:|---:|
| Geçen test dosyası | 36/40 | 38/42 |
| Başarısız dosya | 4 | 4 |
| Başarısız kontrol | 11 | 11 |

Yeni `test_bekci.py` (4 test) ve `test_kurul.py` (10 test) ilk koşuda geçti. İki sürümde aynı kontroller başarısız oldu. Aşağıdaki koşullarla yalnız bu dört dosya tekrar çalıştırıldığında iki sürümde de dördü geçti. Değişiklikler deneme süreçleriyle sınırlı kaldı.

| Dosya | İlk koşuda hata | Ek koşuldaki test verisi |
|---|---:|---|
| test_dogal.py | 1 | Başlat menüsünde sahte Google Chrome kaydı |
| test_liste.py | 4 | Sahte Discord kaydı ve Claude çalıştırılabilir dosyası için sahte yol. Süreç başlatma engeli korundu. |
| test_rapor25b.py | 3 | Ders ayarlarında `ING 101` için “İngilizce” eşlemesi |
| test_rapor25c.py | 3 | Aynı ders eşlemesi ve 25 Aralık 2026 tarihi. 30 Aralık'ta “Deneme” etkinliği arama aralığının dışında kalıyor. |

## Android ve elle deneme

Her iki sürümde de `gradle --offline --no-daemon --max-workers=1 :app:testDebugUnitTest` ile 20/20 test geçti. XML sonuçlarında 9 komut, 5 mesaj ve 6 Pilot kuralı testi var. Atlanan test yok.

[Deniz için beş deneme](test-listesi.md#gece-bekçi-ve-kurul) hazır. İki örneğin puanları (70 ve 0) ile Kurul sorularının gizlilik süzgecinden geçip geçmediği yerelde doğrulandı. Gerçek cihazda ses, pano ve HUD akışı denenmedi.
