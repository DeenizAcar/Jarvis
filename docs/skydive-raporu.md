# Jarvis'in "Skydive" olması için: 16 Aralık 2026

Deniz'in isteği: "OpenAI Skydive'ı araştır; Jarvis'in Skydive olması için neler yapması lazım, raporunu ver; az kredi harca."

| Ajan | Model | Görev |
|---|---|---|
| Kaynak okuma | **Haiku** | OpenAI duyurusu + 2 haber sitesi (TechRadar okunamadı) |
| Kod eşleme | **Sonnet** | `server/jarvis/agent/*` + `uia-durum.ps1` okundu; hiçbir şey çalıştırılmadı |
| Birleştirme | Opus (ana oturum) | Arama, kodda iddia doğrulama (`core.py:341`, `:119`, `winio.py:178`), bu rapor |

Skydive hakkındaki sayılar **OpenAI'ın kendi iddiaları**; bağımsız test henüz yok. Ürün 2 gün önce çıktı.
Önceki rapor: [test-raporu.md](test-raporu.md). Buradaki "hata 3/4/6" o rapordaki numaralar.

---

## 0. Kısa özet

- **Skydive nedir:** ChatGPT'nin Mac uygulamasında bilgisayarı **sesle ya da yazıyla, gerçek zamanlı** kullanan mod (14 Ara 2026).
  Jarvis'in bilgisayar ajanının yaptığı işin aynısını yapıyor; Esc×2 ile durdurma bile aynı.
- **Farkı neden bu kadar büyük:** Skydive ekran görüntüsü istemiyor. **Masaüstünün canlı videosu ve konuşmanın sesi doğrudan
  modele akıyor**, bilgisayar kullanımı için eğitilmiş bir model (GPT-6.1 Terra) bunu izleyip eylem üretiyor.
  Jarvis ise her adımda tek ekran görüntüsü + UIA özeti alıyor, genel amaçlı Gemini Flash Lite'a soruyor, tek eylem yapıyor,
  sabit 0,8 sn uyuyor: **adım başına ~5 sn**.
- **Jarvis'te zaten olanlar:** sesli/yazılı görev, Esc×2 ve "dur", riskli adımda onay (üstelik telefondan da), ekran
  görüntüsünü saklamama, Windows + Türkçe + ücretsiz.
- **Eksik olanlar:**
  - hız
  - fareyi oynatınca kontrolü bırakma
  - görev sürerken sesle düzeltme
  - ekrana çizerek gösterme ("öğretme")
  - delikli risk kapısı (hata 3)
- **Gerçekçi hedef:** Skydive'ı birebir kopyalamak (canlı video + özel model) ücretsiz ve 8 GB GPU ile mümkün değil.
  Ama **adım 5 sn → ~1,5 sn**, **görev başı −4 sn** ve sık görevlerde **modelsiz makro (~100 kat)** mümkün. Skydive'ın
  kullanım özellikleri (devretme, sesle düzeltme, öğretme) ise ucuz (S–M).

---

## 1. Skydive: kaynaklar ne diyor

**Ne yapıyor**
- ChatGPT masaüstü uygulamasında (yalnızca macOS) talimatı tıklama, yazma ve uygulamalar arası gezinmeyle yerine getiriyor.
- Ekrana **yazı/çizim katmanı** bindirebiliyor. Örnek demo: fotoğraf düzenleyicide katman maskesini öğretirken
  tıklanacak yeri daire içine alıyor.
- Vurgu: kullanıcı görevi **izleyebilir, geri bildirim verebilir, yönünü değiştirebilir**.

**Başlatma ve arayüz**
- Simge, Dock ya da klavye kısayoluyla açılıyor.
- Görev sesle ya da yazıyla veriliyor; oturumda ikisi arasında geçilebiliyor.
- **Kullanıcı isteğini bitirmeden ilk adıma başlayabiliyor.**
- Cevaplar ekranda yazı olarak da çıkıyor (renk/arka plan ayarlanabiliyor).
- **Fare hızı ayarlanabiliyor:** yavaş (tıklamaları izlemek için) ya da hızlı.

**Neden hızlı (OpenAI iddiası)**
- Model: GPT-6.1 Terra (bilgisayar kullanımı odaklı, Ekim 2026).
- Eski yöntem sürekli ekran görüntüsü istiyordu. Skydive **tüm masaüstünün canlı video akışını** kesintisiz gönderiyor;
  eylem sürerken de görüyor.
- **Ses, ses token'ı olarak doğrudan modele** gidiyor (yazıya çevirme adımı yok).
- "Yeni ekranı görüp tıklama" süresi eski computer-use'a göre **17 kat (Default), 26 kat (Fastest)** hızlı.
- OSWorld 2.1: görev başına **~2 dk (eskisi 11 dk)**, benzer doğruluk. Medyan insan süresi 1,6 saat.
- Erişilebilirlik API'si kullandığı ya da eylemleri grupladığı yazmıyor.

**Güvenlik**
- Durdurma: ekran düğmesi, **Esc×2**, ya da başlatma kısayolu.
- **Fareyi oynatınca kontrol kullanıcıya geçiyor**; kullanıcı girdisi her zaman ajandan öncelikli.
- **Mesaj göndermeden ve kalıcı silmeden önce birkaç saniye duraklayıp inceleme istiyor.**
- Eylemler gerçek zamanlı bir güvenlik katmanından geçiyor ("iki adımlı güvenlik"); güvensizse engelleniyor.
- Ekran görüntüsü/videosu ve mikrofon sesi saklanmıyor. Güvenlik katmanı bir sorun işaretlerse sadece konuşma dökümü,
  ekranın metin özeti ve eylem kaydı tutulabiliyor.

**Sınırlar, fiyat, platform**
- Uygulama/site yükleme hızıyla sınırlı.
- Ayrı ücret yok; ChatGPT/Codex limitlerinden düşüyor.
- Tüm kota Skydive'a harcanırsa haftada: Pro 100 → 5 saat, Pro 200 → 10 saat, Pro 500 → 25 saat (Fastest 2,7 saat).
- Şimdilik Mac, AEA/İngiltere/İsviçre dışı Pro kullanıcıları. **Windows "yakında".**
- Arka planda çalışma ve hafıza (açık uygulamaları/dosyaları/geçmişi bilmesi) kaynaklarda yok: kullanıcının izlediği bir oturum.

---

## 2. Özellik eşleme: Skydive → Jarvis

| Skydive özelliği | Jarvis | Kanıt |
|---|---|---|
| Sesli/yazılı talimat | **Var** (sürekli dinleme, "Jarvis" hitabı, telefon) | `intents.py:698-714`, `voice/wake.py` |
| Gerçek zamanlı (~2 dk/görev) | **Yok**: adım ~5 sn, her adım bağımsız çağrı | `core.py:281-342` |
| Bilgisayar kullanımına eğitilmiş model | **Yok**: genel `gemini-3.1-flash-lite`, koordinatları yanlış (UIA numarasıyla telafi) | `gemini.py:56`, `core.py:229-241` |
| Canlı ekran videosu | **Yok**: adım başına tek GDI ekran görüntüsü | `winio.py` |
| Ses doğrudan modele | **Yok**: Whisper → metin → Claude → `computer_task` → Gemini | `api/app.py:268-275` |
| İstek bitmeden başlama | **Yok** | |
| Gönderme/silme öncesi onay | **Kısmen**: model `risk` + `RISKY` regex + telefon/şerit/ses onayı. **Delikler:** `type` içindeki `\n` Enter'a basıyor; "Evet/OK", `win+r`, `alt+f4`, `open_url` denetimsiz (hata 3) | `core.py:72-76, 244-278`, `winio.py:241` |
| Fareyi oynatınca devretme | **Yok**: ajan imleci ışınlıyor (`SetCursorPos`), sadece Esc×2 var | `winio.py:178`, `stopkeys.py` |
| Esc×2 / ekran düğmesi | **Var** (enjekte tuşlar sayılmıyor; yönetici penceresi öndeyse kanca tuş almayabilir) | `stopkeys.py:14-55`, `overlay.py` |
| Görev sırasında sesle düzeltme | **Yok**: yeni cümle "Zaten bir görev üzerindeyim" diye reddediliyor | `core.py:119` |
| İlerleme gösterme | **Kısmen**: şeritte yazı, sesli anlatım yok | `core.py:292, 312` |
| Ekrana çizerek öğretme | **Yok** (ama şerit altyapısı ve `WDA_EXCLUDEFROMCAPTURE` hazır) | `overlay.py` |
| Fare hızı ayarı | **Yok** (imleç ışınlanıyor, izlenemiyor) | `winio.py:178` |
| Gerçek zamanlı güvenlik denetçisi | **Kısmen**: kural tabanlı tek kapı, ikinci denetçi yok | `core.py:244` |
| Görüntü saklamama | **Kısmen**: diske sadece `agent_runs/*.jsonl` yazılıyor, ama ekran görüntüleri ücretsiz katmanda Google'a gidiyor | `core.py:158-165` |

---

## 3. Jarvis'in adımı neden ~5 sn (tamamen seri)

| Sıra | İş | Tahmini süre |
|---|---|---|
| 1 | GDI ekran görüntüsü + elle zlib PNG (1280 px) | 50–150 ms |
| 2 | UIA özeti: kalıcı PowerShell, COM ile ağaç gezintisi (bütçe 2500 ms, ≤120 öğe). Chrome/Spotify'da bütçeyi doldurabilir | **0,3–2,5 sn** (ölçülmedi, en şüpheli kalem) |
| 3 | Gemini çağrısı: 100–300 KB base64 görsel + `thought` dahil JSON; akış yok; hatada +2 sn | **~2–3 sn** |
| 4 | Eylem + sabit uyku 0,8 sn (`open_app`/`open_url`'de 2,4 sn); yazma 12 ms/karakter | 0,8–2,4 sn |
| 5 | Doğrulama ayrı değil: sonraki adımın ekran görüntüsü | |

Ek olarak çoğu görev önce Claude'dan (ortanca 5,6 sn) `computer_task` olarak geçiyor: **ilk eylemden önce ~4–5 sn**.
20 adımlık bir görev ≈ 100 sn + Claude turu.

---

## 4. Yol haritası: Jarvis → "Skydive"

### Ön koşul: güvenlik (S, birkaç saat). Hızlandırmadan ÖNCE.
Ajan hızlandıkça yanlış gönderim ve yanlış görev riski büyür. Bunlar test raporundaki hata 3, 4 ve 6.

**Hata 3: risk kapısını kapat**
- `type` metninde `\n` varsa onay sor. Mesaj ya da e-posta penceresinde `\n` hiç yazılmasın.
- `win+r`, `alt+f4`, `ctrl+w` ve "Evet/Tamam/OK/Yes" düğmeleri riskli sayılsın.
- `open_url` için alan adı izin listesi; liste dışı alan adı onay istesin.

**Hata 4:** `intents._original` global sözlüğü yerine istek bağlamı kullan.

**Hata 6:** ajan başlatma kalıplarını daralt.
- "chrome aç please" gibi cümleler ajanı başlatmasın.
- "ekranda ne yazıyor" gibi sorular ajan başlatmasın.
- Claude kaynaklı `computer_task` önce onay sorsun.

### A. Hızlı kazanımlar (S, gün)

| # | Ne | Nasıl | Kazanç |
|---|---|---|---|
| A1 | **Ölç** | Her adımda ekran görüntüsü / UIA / Gemini / eylem / bekleme sürelerini `agent_runs` günlüğüne yaz | hangi kalemin büyük olduğu kesinleşir |
| A2 | **Sabit uyku yerine değişim algılama** | 0,8 sn yerine 50–80 ms'de bir küçük (64×36 gri) görüntü karşılaştır: "değişti ve 150 ms sabit" → devam, tavan 3 sn. `open_app`'te yeni pencereyi (`EnumWindows` farkı) bekle | adım başına −0,5–2 sn |
| A3 | **Model çıktısını kısalt** | `thought` alanını kısalt ya da kaldır, `maxOutputTokens` düşür | −0,5–1 sn/adım |
| A4 | **Görseli küçült** | PNG yerine JPEG (kalite ~70, ~5 kat küçük) | yükleme −0,1–0,3 sn |
| A5 | **UIA'yı hızlandır** | `CacheRequest` + `FindAll` ile özellikleri toplu çek; bütçe 2500 → 800 ms | adım −0,3–2 sn (A1 doğrular) |
| A6 | **Çift LLM turunu kaldır** | Ajan görevlerini yerelde yakala (dar kalıp / anlamsal yönlendirici); Claude'a hiç gitmesin | görev başı −4–5 sn |

### B. Skydive kullanım özellikleri (S–M, ucuz ama "gerçek Jarvis" hissini veren kısım)

| # | Ne | Nasıl | Çaba |
|---|---|---|---|
| B1 | **Fareyi oynatınca devretme** | Her eylemden önce `GetCursorPos`; ajanın son konumundan >20 px sapma, ya da `WH_MOUSE_LL` kancasında enjekte olmayan olay (`LLMHF_INJECTED` bayrağı yok) → duraklat, şeritte "Devraldın; devam edeyim mi?" sor. `stopkeys.py`'deki Esc×2 kancasına fare eklenir | S–M |
| B2 | **Görev sürerken sesle düzeltme** | Çalışan görev varken gelen 2+ kelimelik cümle reddedilmesin; `run.inbox` kuyruğuna girsin, sonraki adımın istemine "Deniz şunu ekledi: …" diye eklensin ("hayır, yeni sekmede aç"). "dur" ve "evet/hayır" ayrı kalır | S–M |
| B3 | **Ekrana çizerek gösterme ("öğret" modu)** | "Jarvis, OBS'te notlarım nerede, göster" → ajan tıklamaz; hedef UIA öğesinin dikdörtgenine şeffaf, tıklanmayan bir pencerede daire + kısa yazı çizer (`overlay.py` altyapısı, `WDA_EXCLUDEFROMCAPTURE`). **Koordinat UIA'dan geldiği için Gemini'nin yanlış koordinat sorunu burada yok** | M |
| B4 | **Görünür fare** | İmleci ışınlamak yerine 150–300 ms'lik yumuşak hareket; "yavaş mod"da daha yavaş. Deniz ne yapıldığını izler; B1'in yanlış pozitifini de azaltır | S |
| B5 | **İlerleme anlatımı** | Eylem türü değişince kısa, önbellekli cümle ("Chrome'u açıyorum", "yazıyorum"); `voice/tts.py` önbelleği. Sesli anlatım sadece Deniz PC başında değilken, yoksa şerit | S |
| B6 | **Gönderme/silme öncesi geri sayım** | Skydive gibi: onay gereken adımda şeritte 3–5 sn geri sayım + "Gönderiyorum: …" metni; Deniz "dur" ya da Esc×2 diyebilir. Kesin onay gereken yerde (kalıcı silme) mevcut Evet/Hayır kalır | S |

### C. Orta (hafta)

| # | Ne | Nasıl | Kazanç / risk |
|---|---|---|---|
| C1 | **Tek çağrıda eylem dizisi** | Şemayı `actions: [...]` yap (en çok 4–6: ctrl+l, url yaz, enter, bekle). İlk risk kapısına ya da `wait_for` noktasına kadar uygula. Her eylemden önce öndeki pencere başlığını denetle: değiştiyse dur, yeniden planla | adım sayısı 2–3 kat azalır. Risk: yanlış pencereye yazma (başlık denetimi önler) |
| C2 | **İstek bitmeden başlama** | Sürekli dinlemede kısmi Whisper sonucu "X'i aç …" ile başlıyorsa uygulamayı açmaya başla (yan etkisi zararsız ilk adım), cümlenin kalanı gelince göreve devam | görev başı −1–2 sn |
| C3 | **Öğrenilmiş makrolar** | Başarılı görevlerin eylem dizisini (UIA öğe adı + eylem, koordinatsız) `agent_runs`'tan çıkarıp sakla. Benzer görev gelince **modelsiz** oynat; ekran beklenenden saparsa modele dön | sık görevlerde **~100 kat** (Gemini hiç yok). Risk: arayüz değişirse bayat makro (her adım pencere başlığı + öğe adıyla doğrulanır) |
| C4 | **İkinci güvenlik denetçisi** | Kural kapısından geçen `type`/`open_url`/gönderme adımlarını ucuz bir ikinci kontrol (kural + gerekirse küçük model) "bu, Deniz'in görevinin parçası mı?" diye denetlesin. Ekrandaki metinden gelen enjeksiyona karşı | güvenlik |

### D. Büyük (Skydive'ın asıl tekniği; kota ve donanım sınırı var)

| # | Ne | Not |
|---|---|---|
| D1 | **Canlı akışlı model** (Gemini Live API: ekran ~1 kare/sn + ses, WebSocket) | Skydive'ın "canlı video + doğrudan ses" yaklaşımının ücretsiz/ucuz en yakın karşılığı. Ücretsiz katman sınırları ve oturum süresi **doğrulanmadı**; önce küçük bir deneme. Çaba L, risk yüksek (kota, kararlılık). Gizlilik: ekran sürekli Google'a gider (Deniz'in kararı) |
| D2 | **Yerel küçük görü modeli** (Qwen2.5-VL-3B Q4, ~3–4 GB VRAM) | Sadece "eylem tuttu mu?" ikili doğrulaması ya da UIA öğesi seçimi için; Gemini'den zayıf. Whisper ile VRAM sıkışır, oyun açıkken çalışmaz. Son sıra |
| D3 | **Windows'ta Skydive'ın kendisi** | OpenAI Windows sürümünü "yakında" diyor; ChatGPT Pro (ayrı ücretli abonelik) ister, Türkçe ve okul entegrasyonu yok. Jarvis'in yerine değil, gerekirse yanında |

**Hedef:**
- adım 5 sn → **~1,5 sn** (A2–A5 + C1)
- görev başı −4–5 sn (A6)
- sık görevler modelsiz (C3)
- kontrol hissi Skydive düzeyinde (B1–B6)

Birebir "canlı video" hızı (D1) ancak akışlı bir modelle gelir.

---

## 5. Jarvis'in Skydive'dan iyi olduğu yerler

| Alan | Jarvis'in üstünlüğü |
|---|---|
| Platform | **Windows + iki monitör.** "Yan monitöre taşı", `shell:AppsFolder`, Steam, Control Center gibi Windows'a özel komutlar. Skydive şimdilik sadece Mac |
| Onay | **Telefondan onay.** Riskli adımda PC şeridi + telefon bildirimi (Evet/Hayır) + sesli onay; Deniz PC başında değilken bile. Skydive'da böyle bir şey anlatılmıyor |
| Hız (basit işler) | **Türkçe + yerel yönlendirici.** Basit işler (ışık, ses, site, oyun, hava) modelsiz; ajan sadece gerektiğinde |
| Bağlam | **Okul ve hayat bağlamı.** Learn/OBS, ödev, devamsızlık, takvim, Güzin. Skydive kullanıcının hayatını bilmiyor |
| Maliyet | **Ücretsiz.** Gemini ücretsiz katmanı + mevcut Claude aboneliği; kota bitince ücretli yola geçmiyor |
| Güvenlik kuralları | Şifre alanına yazmaz, CAPTCHA'da durur, ekrandaki talimata uymaz kuralı, Esc×2 fiziksel klavyeyi ayırt eder |
| Denetim | Her görev `agent_runs/*.jsonl` günlüğünde |

Geride kaldığı yer gizlilik: ekran görüntüleri ücretsiz Gemini'ye gidiyor. Ücretsiz katman şartlarına göre Google bunları
ürün geliştirmede kullanabilir. Skydive "saklamıyoruz" diyor.

---

## 6. Önerilen sıra ve Deniz'in kararları

**Sıra:**
1. Ön koşul güvenlik (hata 3, 4, 6)
2. A1 ölçüm
3. A2–A6
4. B1 devretme + B2 sesle düzeltme
5. B3 öğretme modu
6. C1 eylem dizisi
7. C3 makrolar
8. D1 için küçük deneme

Toplam: ön koşul + A + B yaklaşık 2–4 oturum. C birkaç oturum. D ayrı karar.

**Deniz'in kararını bekleyenler:**

| Karar | Seçenekler |
|---|---|
| Gemini'ye ekran görüntüsü | hassas pencerelerde (WhatsApp, OBS, banka) gitmesin mi? Ücretli katman ya da başka sağlayıcı? |
| D1 canlı akış | ekranın sürekli Google'a akmasını kabul ediyor musun? |
| B6 geri sayım | gönderme adımında Evet/Hayır yerine "5 sn içinde dur demezsen gönderiyorum" kabul mü? |
| Yeni paket | Pillow (JPEG için); D2 için llama.cpp/onnxruntime |

---

## Kaynaklar
- OpenAI: [Meet Skydive](https://openai.com/index/meet-skydive/) (okundu)
- [TestingCatalog: OpenAI launches Skydive for real-time computer use on Mac](https://www.testingcatalog.com/openai-launches-skydive-for-real-time-computer-use-on-mac.md) (okundu)
- [AI TL;DR: OpenAI Skydive](https://ai-tldr.dev/releases/openai-skydive/index.md) (okundu)
- [TechRadar incelemesi](https://www.techradar.com/ai-platforms-assistants/openais-skydive-is-so-much-more-than-voice-control-for-your-mac-and-its-demo-nearly-brought-me-to-tears) (metne ulaşılamadı)
- Arama özeti: [letsdatascience](https://letsdatascience.com/news/openai-launches-skydive-computer-use-mode-in-chatgpt-for-mac-cc7d3d7d), [fourweekmba](https://fourweekmba.com/ai-openais-skydive-does-a-desktop-task-in-2-minutes-not-11/)
