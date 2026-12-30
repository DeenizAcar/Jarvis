# Gece planı (30 Aralık 2026)

Önce `CLAUDE.md` ve `docs/ozat-karsilastirma.md`. Bu kopya `C:/GitHub/Jarvis-gece`; Deniz'in çalışan Jarvis'i `C:/GitHub/Jarvis`'te, ona DOKUNMA.
Sınırlar (hepsi zorunlu): servis başlatma/durdurma yok, hoparlörden ses yok, ışık/müzik/fare/klavye yok, gerçek Gmail'e bağlanma yok, bildirim yok, gerçek mesaj yok. Testler sahte veriyle (`jarvis.testguard` kuralları).
`halilozat/jarvis` deposundan kod, metin ya da liste kopyalanmaz. Kaynak kod gizlidir: push yalnız Deniz'in özel deposuna, onu da yönetici yapar.
Var olan komutların anlaşılması bozulmaz: yönlendirici ölçümü (`scripts/olcum`, `tests/test_router.py`) önceki sonuçtan kötü çıkarsa iş bitmiş sayılmaz.

## 1. Bekçi (`modules/bekci.py`)
- Komutlar: "bu mail güvenli mi", "panodaki mesaj güvenli mi", "tıklasaydım ne olurdu". Kendiliğinden uyarı ayarla açılır, varsayılan KAPALI.
- Saf ve testli puanlama (0-100), her puanın Türkçe tek satır gerekçesi: görünen yazı ile gerçek adres farklı, benzer harfli/karışık alfabeli alan adı, marka adı var ama resmî adres değil, kısaltılmış link, aciliyet + ödeme isteği, farklı Reply-To, SPF/DKIM/DMARC sonucu, riskli ek.
- Linkler hiçbir zaman tarayıcıda açılmaz. Ağdan yalnız alan adı bilgisi (RDAP) sorulabilir, zaman aşımlı ve isteğe bağlı; yerel ağa istek gitmez. Alan adı dışında hiçbir şey dışarı çıkmaz.
- Marka-resmî adres listesi kısa olsun; yalnız emin olunanlar. Emin olunmayan marka listeye girmez.
- Dil dürüst olsun: "tehlikeli görünüyor, çünkü..." ya da "belirgin bir sorun görmedim"; asla "güvenli, tıkla" demez. Silmez, taşımaz, cevap yazmaz.

## 2. Kurul (`modules/kurul.py`)
- "kurula sor: ..." ya da "üçünüz ne dersiniz: ...". Soru Claude, Codex ve Gemini'ye ayrı ayrı gider (Claude mevcut köprüden, `codex exec` salt okunur, `agy -p` araçsız), birbirlerini görmeden kısa cevap verirler. Sonra tek tur: her biri ötekilerin cevabını görüp en önemli itirazını yazar.
- Sonuç: sesli 2-3 cümle (ortak nokta, asıl ayrılık, öneri) ve ekranda üç sütunlu kart. Uzlaşma yoksa "uzlaşamadılar" der, uydurma ortaklık yok. Biri limitteyse ya da cevap vermezse açıkça yazılır, kalanlarla sürer.
- Bütçe: soru başına en çok 6 kısa çağrı, toplam 90 saniye, iptal edilebilir ("dur"). Kişisel hafıza, mail ve okul verisi öteki şirketlerin modellerine GİTMEZ; yalnız sorulan cümle gider ve kartta bu yazar. Şifre, kart ve anahtar gibi görünen metin varsa sormadan reddeder.
- Testler sahte üç cevapla; gerçek deneme en çok bir kez.
