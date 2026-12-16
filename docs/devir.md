# Devir defteri (iki Claude hesabı arasında)

Deniz'in iki Claude hesabı var; biri limite takılınca öbürüne geçip bu repoyu açar ve **"devir"** (ya da "devral",
"devir, devam et") der. Bu dosya işi devralan oturumun ilk okuduğu yerdir. Hesaplar aynı PC'de, aynı Windows
kullanıcısı ve aynı repo klasörü (`C:\GitHub\Jarvis`): git, yerel `server/config.toml`, keyring, `%LOCALAPPDATA%\Jarvis`
ve Claude'un `~\.claude` klasörü (hafıza + oturum kayıtları) ortak.

## Devralan oturum ("devir" denince)
1. Modelini söyle (Fable ise CLAUDE.md kuralı: önce sor).
2. Bu dosyanın **"Şu anki durum"** bölümünü oku, sonra `git status`, `git log --oneline -10`, `git diff`
   (commit'lenmemiş yarım iş olabilir: önceki oturum limit yüzünden kesilmiş olabilir; at, ezme, üstüne devam et).
3. Durum bölümü eskiyse ya da oturum yarıda kesildiyse son konuşmayı oku:
   `uv --directory server run python ../scripts/son-oturum.py` (liste; 0 = büyük ihtimalle kendi oturumun) →
   `... son-oturum.py 1 40` (önceki oturumun son 40 mesajı). Deniz'in son isteği ve verdiği onaylar oradadır.
   Onaylar o sohbete özeldi: geri alınamaz/dışa dönük adımları (paylaşım, silme, yönetici komutu) yeniden sor.
4. Deniz'e 3–5 satırla "şuradan devralıyorum: …" de ve sıradaki adıma geç (ayrıca onay bekleme, Deniz "devam" dedi).

## Devreden oturum (sürekli, limit beklemeden)
Limit haber vermeden bitebilir; o yüzden devir notu **iş bitince değil, iş sürerken** güncel tutulur:
- Her anlamlı adımda (bir parça bitti, karar alındı, bir şey kırıldı, Deniz'den onay/cevap geldi) aşağıdaki
  "Şu anki durum"u güncelle. Kısa tut: ne yapılıyordu, nerede kalındı, sıradaki adım, bekleyen onay/soru, dikkat.
- Commit'lerken bu dosyayı da ekle. Yarım ama çalışan iş varsa `WIP:` önekli commit at (push yapılabilir);
  derlenmeyen/kırık iş commit'lenmez, durum notuna "commit'lenmemiş: dosyalar …" yaz.
- Deniz "devret" / "devir yaz" derse: durumu güncelle, commit + push, "diğer hesapta 'devir' de" diye bitir.

## Şu anki durum
_Son güncelleme: 16 Ara 2026, Opus 5.5 (hesap 1)._

- **Yapılan iş:** kuyruk 6b **bilgisayar ajanı** (docs/yol-haritasi.md, kararlar orada). Deniz "nereden nasıl istersen
  başla" dedi, PC başında; soru/onay sorulabilir.
- **Video işi rafta** (16 Ara): üretim/paylaşım/YouTube/TikTok kapalı, önerme.
- **Sıradaki adım:** ajan altyapısı (ekran + eylem + Gemini planlayıcı), sonra onay kapısı, yönlendirici, canlı deneme.
- **Bekleyen onay:** yok.
- **Dikkat:** —
