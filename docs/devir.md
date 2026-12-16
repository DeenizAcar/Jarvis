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
_Son güncelleme: 16 Ara 2026 ~19:20, Opus 5.5 (hesap 1)._

- **Yapılan iş:** kuyruk 6b **bilgisayar ajanı** (kararlar docs/yol-haritasi.md 6b). Deniz PC başında, soru sorulabilir.
- **Yazıldı (commit'lenmedi olabilir, `git status`'a bak):** `server/jarvis/agent/` → `winio.py` (GDI ekran yakalama +
  numpy PNG, SendInput fare/klavye, Unicode yazma; denendi), `uia.py` + `scripts/uia-durum.ps1` (kalıcı PowerShell,
  odak/şifre alanı/tıklanabilir öğeler; denendi ~0,5 sn), `apps.py` (Get-StartApps ile aç, WM_CLOSE ile kapat, Türkçe
  belirtme eki çıkarma; denendi), `gemini.py` (REST, model sırası, 429 → QuotaError), `overlay.py` (tkinter şerit, odak
  çalmaz, ekran görüntüsüne girmez), `stopkeys.py` (Esc×2 kancası), `core.py` (döngü + güvenlik kapısı + onay),
  `config.py` `[agent]`.
- **Bulgu:** Gemini koordinat konumlaması zayıf (görev çubuğunda Chrome yerine Store'u gösterdi, tüm modeller). Tıklama
  UIA öğe numarasıyla; koordinat yedek. `gemini-3.1-flash-lite` hızlı (~1,5 sn), `3.5-flash` 35 sn, `2.5-flash` yeni
  kullanıcıya kapalı (404).
- **Yapıldı (commit'li):** yönlendirici (`intents.py`: "X'i aç/kapat" doğrudan, "bilgisayarda …" / "X'i aç, Y" → ajan,
  "dur", evet/hayır/iptal bekleyen ajan onayına), `/api/agent/confirm`, Android 0.5.3 (agent_confirm Evet/Hayır, APK
  derlendi), `tests/test_agent.py` + test_router satırları (hepsi geçiyor), servis yeniden başlatıldı.
- **Sıradaki adım:** canlı deneme (yerel token'la `/api/chat`: "Not Defteri'ni aç", "Not Defteri'ni kapat",
  "Chrome'u aç, github.com'a git"), sorunları düzelt; sonra CLAUDE.md'ye "Bilgisayar ajanı" bölümü + test-listesi.
- **Bekleyen onay:** yok.
- **Dikkat:** canlı denemede fare/klavye gerçekten hareket eder; Deniz'e haber vererek yap.
