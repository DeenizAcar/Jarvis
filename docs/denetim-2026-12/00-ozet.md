# Jarvis büyük denetim: özet (22–23 Aralık 2026)

5 inceleme paralel çalıştı (sunucu, telefon + HUD, bilgisayar ajanı + ses, yönlendirici, hız); ayrıca bir araştırma yapıldı.

## Beş cümlede

1. **18–22 Aralık arasında 25 okul bildirimi sana ulaşmadı**; sebep bulundu, artık kaybolmuyorlar.
2. Jarvis'in PC yoğunken saniyelerce takılmasının sebebi Windows'un onu düşük öncelikle çalıştırmasıydı; düzeldi (2,5 sn → 2 ms).
3. PC'yi yanlışlıkla kapatabilen, fareyi durduk yere alan ve ajanı onaysız iş yapmaya götüren 24 ciddi sorun kapatıldı.
4. 678 cümlelik denemede komutları anlama %65'ten %95'e çıktı (kalıplar bu cümlelere göre düzeltildi, gerçekte daha düşük olabilir).
5. "100 kat hız" bazı parçalarda var, bütün sesli komutta yok: ~1,3 sn → tahminen ~0,9 sn.

## Raporlar

| Dosya | İçinde |
|---|---|
| [01-bulgular.md](01-bulgular.md) | Bulunan her sorun, kanıtı ve durumu; denenmeyenler |
| [02-hiz.md](02-hiz.md) | Önce/sonra ölçümleri, 100 kat değerlendirmesi, sıradaki hız işleri |
| [03-yenilikler.md](03-yenilikler.md) | 47 fikir, ilk 10, yapılmaması gereken 10 |
| [04-yapilacaklar-ve-kararlar.md](04-yapilacaklar-ve-kararlar.md) | Senin yapacakların, gündüz test listesi, 11 karar, açık işler |
| [ek/](ek/) | İncelemelerin ham raporları (dosya ve satır numaralarıyla) |

## Şimdi yapman gereken

PC'de Tailscale "giriş yapılmamış" durumunda takılı ve telefon günlerdir çevrimdışı. İkisi düzelmeden telefona hiçbir bildirim gelmez
(kaybolmaz, bekler). Adımlar: [04, bölüm 4.1](04-yapilacaklar-ve-kararlar.md).
