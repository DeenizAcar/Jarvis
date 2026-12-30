# Jarvis incelemesi (31 Aralık 2026, gece)

Kod değişmedi. Çalışan Jarvis'e yalnız dışarıdan bakıldı: süreç listesi, bellek bölgelerinin boyutları (içerik okunmadan),
`service.log`, veritabanının salt okunur özeti (anahtar adları, sayılar, zaman damgaları; mesaj metni ve belirteç okunmadı).
Sayıların hepsi bu gece ölçüldü; nasıl ölçüldüğü §6'da.

## Özet

1. **Bellek sorun değil, ekran kartı belleği sorun.** 3,7 GB "özel bellek" RAM değil: sürecin RAM'de tuttuğu 248 MB.
   Kalanı ayrılmış ama dokunulmamış yer; 2,2 GB'ı ekran kartına yüklü Whisper modelinin Windows tarafındaki karşılığı,
   0,5 GB'ı numpy'nin (OpenBLAS) iş parçacığı tamponları, 1 GB'ı CUDA kütüphaneleri. Asıl bedel: 8 GB'lık ekran kartının
   2,1 GB'ı Jarvis kullanılmasa da dolu. İki küçük değişiklikle boşta 3,7 GB → 1,2 GB, ekran kartında 2,1 GB → 0,1 GB (§3).
2. **Jarvis günlük kullanılmıyor.** 28, 29, 30 Aralık'ta günde 1-3 cümle söylenmiş (25 Aralık'ta 227). Sürekli dinleme
   kapalı, küre kapalı, pano açılışta gelmiyor: konuşmak için önce panoyu açmak gerekiyor. Gece eklenen Bekçi, Kurul ve
   Haber çalışan sürümde yüklü ama bir kez bile kullanılmamış.
3. **Kendiliğinden gelen işler aksıyor.** Sabah özeti son 8 günün 3'ünde gitti (bilgisayar sabah kapalı). OBS denetimi
   26 Aralık 23:12'den beri duruyor (oturum düşmüş, tek bildirim gitmiş, bir daha hatırlatılmamış).
4. **Haber sahnesi canlıda yarım.** Üç kaynaktan ikisi sorunlu, "Galatasaray haberleri" sıfır kart döndürüyor (§2 K3).
5. Sağlam çalışanlar: Learn denetimi (son bakış 30 Ara 23:48), takvim senkronu (30 Ara 22:04, 11 etkinlik), telefona
   bildirim yolu (bekleyen yok), yönlendirici (692 cümlede 657 doğru), testler (43 dosyanın 41'i).

## 1. Günlük işler bugün ne durumda

Çalışan sürüm: `C:\GitHub\Jarvis`, dal `claude/practical-tesla-91l759`, commit `2315c12` (gece dalı 30 Ara 17:48'de
birleştirilmiş, servis aynı dakikada yeniden başlamış, süreç 35216). Bu dal `main`'den 14 commit ileride, `origin`'e göre
10 commit push'lanmamış. Telefonda büyük olasılıkla 0.8.6 var (son `/apk` indirmesi 26 Ara 13:42); 0.8.8 (31) duyurulmuş,
imzası yayınlanmış 0.8.6 ile aynı (`5922ad5e…`), yani kurulur.

| İş | Durum | Kanıt |
|---|---|---|
| Sesli komut (PC) | Çalışıyor, yavaş, az kullanılıyor | Ses tanıma: 775 parçada ortanca 453 ms. Söz bitiminden sese: 57 ölçümde ortanca 2,7 sn, %90'ı 5,4 sn altında, 23'ü 3 sn üstü, yalnız 15'i 1,5 sn altı. 20-30 Ara cevaplarının %44'ü Claude'dan (152/343), Claude ortanca 2,3 sn. Yönlendirici: 657/692 (`docs/gece-olcum.md`). KV `kulak = 0` (sürekli dinleme kapalı), küre `acik: false`. Günlük ses satırı: 28 Ara 12, 29 Ara 25, 30 Ara 6. |
| Telefon bildirimi | Yol çalışıyor | Cihaz 2'nin bildirim kaydı var, son görülme 30 Ara 22:04. Bekleyen bildirim yok (KV `notify_outbox` boş). Son okul bildirimi 26 Ara. |
| Sabah özeti | **Aksıyor** | 23-30 Ara: 8 günde 3 kez gitti (24, 28, 29). Gitmeyen günlerde servis sabah kapalı (ilk açılış 12:53-17:19). 30 Ara: ilk açılış 14:40, özet yok. |
| Learn denetimi | Çalışıyor | `learn_snapshot.fetched_at = 2026-12-30T23:48`, `check_fail_learn.count = 0`, 33 ödev, 70 test, 100 not kaydı. Yalnız bilgisayar açıkken. |
| OBS denetimi | **Durmuş** | `obs_session = expired`, `obs_snapshot.fetched_at = 2026-12-26T23:12`. `check_fail_obs.count = 0`: kod bunu hata saymıyor, tek bildirimden sonra susuyor (`school.py:327`). |
| Takvim | Çalışıyor | `calendar_snapshot.synced_at = 2026-12-30T22:04`, 11 etkinlik, aralık +15 gün. 30 Ara'da 3 senkron. |
| Spotify | Büyük olasılıkla çalışıyor, kanıt zayıf | 20-30 Ara'da 11 müzik komutu, günlükte tek hata ("liste bulunamadı: Lets Go"). 75 liste adı tanınıyor. Gece denenmedi (kural). |
| Ekranı görüp iş yapma | Yarı yarıya | 49 görev: 25 başarılı, 22 başarısız (13'ünü Deniz durdurmuş, 7'si takılmış), 2'si yarıda kesilmiş. Adım başı ortanca 3,6 sn (2,3 sn'si Gemini). Son 3 görev (27 Ara) başarılı. |
| Haber | **Canlıda yarım** | Bu gece gerçek akışlarla denendi: §2 K3. Çalışan serviste hiç kullanılmamış. |
| Bekçi | Kod ve test var, gerçek postayla denenmemiş | 50 sahte örnekte 2 kaçırma, 3 yanlış alarm (`docs/bekci.md`). `test_bekci.py` geçti. Çalışan serviste kullanılmamış. |
| Kurul | Bir kez gerçek denendi, servis içinden denenmemiş | Üç model iki turu 22,2 sn'de bitirdi (`docs/kurul-gercek.md`). `codex`, `agy`, `claude` bu kullanıcının PATH'inde var. `test_kurul.py` geçti. |

Testler (bu makinede, bu gece, tek tek): 43 dosyanın 41'i geçti. Kalan ikisi `test_rapor25b.py` ve `test_rapor25c.py`:
üçer hata, hepsi takvim silme; test verisi 25 Aralık tarihine ve yerel `config.toml`'daki ders adlarına bağlı (§2 K7).

### Yol haritasıyla karşılaştırma

`docs/yol-haritasi.md` 13 Kasım'da yazılmış, iş kuyruğu en son 16 Aralık'ta güncellenmiş. Bugünle uyuşmayan yerler:

- Kuyrukta 6b (bilgisayar ajanı) hâlâ "Deniz'in testi", 7 (1.0 kapanışı, tanışma soru-cevabı) hâlâ bekliyor. 7'nin
  yerine geçen şeyler yazılmış (`tanima.py`, `/deniz` sayfası) ama kuyrukta görünmüyor.
- 2.0'daki "Hey Jarvis" fiilen var (adla hitap, `kulak.py`), ayarda kapalı. Diyet/spor yok.
- 24-30 Aralık'ta eklenenlerin hiçbiri haritada yok: Ultron, Wispr, ders paketi, telefonda mesaj, Bekçi, Kurul, Haber.
- 27 Aralık kararı ("yeni özellik durdu, 10 komut sırayla 20'de 19") haritada yok ve uygulanmıyor: 1. komutun 20
  denemesi yapılmadı (`docs/test-listesi.md` en baş işaretsiz), öbür 9 komut seçilmedi, 30 Aralık'ta üç yeni özellik eklendi.

Haritayı güncellemek Deniz'in kararını ister (§5); ekip tek başına yeniden yazmasın.

## 2. Kusurlar (önem sırasıyla)

İlk üçü kodla, Deniz'e sormadan ve çalışan Jarvis'e dokunmadan düzeltilebilir. Hepsinde ortak kabul ölçütü: 43 test
dosyasından geçen sayısı düşmez, `scripts/olcum/run_corpus.py` aynı ortamda öncekinden kötü çıkmaz.

### K1. Sabah özeti bilgisayarın sabah açık olmasına bağlı

- **Kanıt:** yukarıdaki tablo. `briefing.CATCH_UP = 3 saat` (`briefing.py:205`), açılıştaki telafi de aynı sınırda
  (`scheduler/jobs.py:64`). Deniz'in bilgisayarı çoğu gün 12:50-17:20 arasında açılıyor.
- **Karar:** özet, o gün gönderilmemişse günün ilk açılışında 18:00'e kadar gönderilir. Neden 18:00: son 8 günün açılış
  saatleriyle 3/8 yerine 8/8 olur (en geç açılış 17:19). Telefonda özet üretmek (bilgisayarsız) daha doğru çözüm ama büyük iş, şimdi değil.
- **Dosyalar:** `server/jarvis/modules/briefing.py`, `server/jarvis/scheduler/jobs.py`, `server/jarvis/config.py`
  (`[briefing] catch_up_until = "18:00"`, boş = eski 3 saat), `server/config.example.toml`, yeni `server/tests/test_ozet_telafi.py`.
- **Adımlar:** (1) `catch_up(now)` üst sınırı `morning_time + 3 saat` yerine `catch_up_until` olsun. (2) `jobs.py:64`
  aynı sınırı kullansın. (3) Saat 12:00'den sonra bildirim başlığı "Günün özeti" olsun, metindeki "Günaydın Deniz."
  yerine "Merhaba Deniz."; sesli "günaydın" komutu ve günaydın müziği değişmez. (4) `briefing_sent` günde bir kuralı aynen kalır.
- **Kabul:** sahte saatle test: dünkü `briefing_sent` + açılış 14:40 → tam bir gönderim, başlık "Günün özeti";
  açılış 18:01 → gönderim yok; aynı gün ikinci açılış → gönderim yok; açılış 00:46 → gönderim yok (özet saatinden önce),
  aynı gün 13:37 → bir gönderim; 08:00'de açıkken eskisi gibi "Günaydın Deniz ☀️".
- **Risk:** Deniz öğleden sonra gelen özeti istemeyebilir; ayar boş bırakılınca eski davranış döner.

### K2. OBS denetimi sessizce duruyor

- **Kanıt:** dört gündür not ve devamsızlığa bakılmıyor. `_obs_expired` yalnız ilk seferde bildirim atar
  (`school.py:328-332`); `checked` atlanan denetimi hata saymaz (`school.py:445`); sabah özetinde uyarı yalnız ekranda,
  sesli değil (`briefing.py:108`). Deniz bildirimi kaçırdıysa haftalarca fark etmez.
- **Karar:** küçük düzeltme (Deniz: OBS mezuniyetle çıkacak, büyük yatırım yok). Oturum kapalı kaldıkça günde bir
  hatırlatma; güvenlik kodunu yine yalnız Deniz girer, Claude okumaz.
- **Dosyalar:** `server/jarvis/modules/school.py`, `briefing.py`, `selfcheck.py`, `server/tests/test_maintenance.py`.
- **Adımlar:** (1) `check_obs` oturum kapalıyken, KV `obs_hatirlatma` bugünün tarihi değilse `outbox.push("OBS oturumu
  kapalı", "N gündür notlara bakamıyorum. Jarvis → Panel → güvenlik kodu.", "okul", {"action": "obs_login"},
  replace=True)` atsın ve tarihi yazsın; N `obs_snapshot.fetched_at`'ten. (2) `obs_finish_login` sonrası
  `outbox.drop("OBS oturumu kapalı")`. (3) Özetin sesli kısmına tek cümle: "OBS oturumu kapalı, N gündür notlara
  bakamıyorum." (4) `selfcheck` kapalı oturumu sorun saysın.
- **Kabul:** test: `obs_session = expired`, `fetched_at` 4 gün önce → aynı gün iki `check_obs` çağrısında tam bir
  bildirim, ertesi gün bir tane daha; giriş sonrası bekleyen hatırlatma silinir; özetin `speak` metninde "OBS oturumu kapalı" geçer.
- **Risk:** yok denecek kadar az; en kötü günde bir fazladan bildirim.

### K3. Haber sahnesi gerçek akışlarla yarım çalışıyor

- **Kanıt (31 Ara 00:50 civarı, `haber.topla` gerçek ağla, hesapsız):**

  | Kaynak | Genel akış | Ekonomi | Spor |
  |---|---|---|---|
  | TRT Haber | 50 haber, 50 görselli | 49 haber | 1 haber (akışta 60 öğe var, 48 saatten yenisi az) |
  | Habertürk | sertifika hatası (3/3), sonra düzeldi | sertifika hatası | sertifika hatası |
  | NTV | 7 haber, **0 görselli** | 0 haber (akıştaki en yeni öğe 28 Ekim) | HTTP 301 (yönlendirme bilerek reddediliyor) |

  `topla("")`: 5 kart, hepsi "tek kaynak", 2'si görselsiz, ikisi aynı NTV başlığıyla başlıyor ("Son dakika deprem mi
  oldu?…"). `topla("galatasaray")`: **0 kart** (TRT spor akışında 6 Galatasaray başlığı var, hepsi 48 saatten eski).
  Deniz'in verdiği örnek buydu.
- **Nedenler:** (a) NTV görselleri `images.ntv.com.tr`'de, izinli listede (`haber.FOTO`) yok. (b) NTV bölüm adresleri
  yanlış ya da bayat. (c) Konu aramasında 48 saat sınırı dar. (d) Aynı kaynağın benzer başlıkları sayı farkı yüzünden
  birleşmiyor (`birlestir`, `nums == n` koşulu). (e) Habertürk: Python'un Windows kök sertifika deposuna bağlı
  doğrulaması ilk denemelerde başarısız oldu; aynı adrese `curl` (Schannel) gittikten sonra 3/3 başarılı. En olası
  açıklama Windows'un kök sertifikayı ilk Schannel bağlantısında indirmesi. **Emin değilim**; aralıklı bir sunucu sorunu da
  olabilir. Yan etki: bu makinede sorun benim denememle geçmiş olabilir.
- **Dosyalar:** `server/jarvis/modules/haber.py`, `server/tests/test_haber.py`, `docs/haber.md`.
- **Adımlar:** (1) `indir`: `ssl.create_default_context(cafile=certifi.where())` ile aç; hata olursa bir kez yeniden
  dene. certifi `uv.lock`'ta dolaylı bağımlılık olarak var, yeni paket inmez; `pyproject.toml`'a doğrudan eklemek
  `uv sync` ister, bu dalda kalsın. İçe aktarılamazsa varsayılan bağlama düş. (2) `FOTO`'ya `images.ntv.com.tr` ekle. (3) NTV'yi bölüm ve takım
  aramalarında kullanma (yalnız genel akış); doğru bölüm adresi bulunup 48 saat içinde öğe döndürdüğü görülürse eklenir.
  (4) Konu verildiğinde (bölüm, takım, serbest sözcük) yaş sınırı 7 gün, genel akışta 48 saat kalır; kartta tarih zaten yazıyor.
  (5) `birlestir`: aynı kaynaktan iki öğenin ortak anahtar oranı ≥ 0,8 ise sayılar farklı olsa da tek kart. (6) Testlere
  gerçek yapıya uyan sahte akış ekle: Atom biçimi, `enclosure url="https://images.ntv.com.tr/…"`, 5 günlük takım haberi,
  aynı kaynaktan iki benzer başlık.
- **Kabul:** çevrimdışı testler geçer ve şunları kapsar: NTV kartı görselli; 5 günlük "galatasaray" haberi kart olur,
  genel akışta olmaz; benzer iki başlık tek kart. Bir kez elle canlı deneme (`docs/haber.md`'ye sonuç): `topla("")`
  5 kartın en az 4'ü görselli ve en az 2 farklı kaynak; `topla("galatasaray")` en az 1 kart; aynı başlıkla başlayan iki kart yok.
- **Risk:** yaş sınırını genişletmek eski haberi "gündem" gibi sunabilir; yalnız konu aramasında genişlet.

### K4. Söz bitiminden sese ortanca 2,7 sn; cevapların %44'ü Claude'a gidiyor

- **Kanıt:** §1 tablosu. En büyük dilimler: Claude 2,3 sn (ortanca), ElevenLabs ilk üretim 0,9 sn.
- **Öneri:** `message` tablosunda Claude'un `isler` ile çevirdiği komutlardan tekrar edenleri `router/liste.py` /
  `ek_dogal.py`'ye almak (26 Ara'da yapılanın devamı). Ölçüt ve görev satırı §4, iş 4.
- **Kabul:** aynı günlük penceresinde yeniden hesaplanınca Claude'a giden komut payı %44 → %30 altı; `run_corpus`
  yanlış sayısı 22'yi geçmez.

### K5. Ekran ajanı: 47 biten görevin 22'si başarısız

- **Kanıt:** §1 tablosu; başarısızların 13'ü "Durdurdun, bıraktım" (çoğu 25 Aralık, 7-11. adımda). Adım başı 3,6 sn.
- **Öneri:** şimdi yeni ajan işi yok. 27 Aralık kararı doğru yön: sık işleri ajansız yapmak. Ajana giden cümlelerden
  modelsiz yapılabilenleri bulmak K4 ile aynı iş.
- **Kabul:** ajana giden görev sayısı azalır; ölçüm betiği (§4, iş 1) haftalık başarı oranını yazar.

### K6. Telefon geride, kod yalnız bu diskte

- **Kanıt:** telefon 26 Ara'dan beri APK indirmemiş; haber kartı alıcısı ve Kurul sonucu 0.8.7/0.8.8'de. Çalışan dal
  `origin`'e göre 10 commit ileride, `main` 14 commit geride.
- **Öneri:** Deniz telefonda "güncelleme hazır" bildirimine dokunur. Push ve `main`'e birleştirme yöneticinin işi; bu
  inceleme yalnız haber verir.

### K7. İki test dosyası tarihe ve yerel ayara bağlı

- **Kanıt:** `test_rapor25b.py` ve `test_rapor25c.py` bugün üçer hata veriyor; `docs/gece-olcum.md`'ye göre tarih
  25 Aralık ve `ING 101 = İngilizce` eşlemesi verilince geçiyorlar. Gerçek bir hatayı da saklayabilirler.
- **Kabul:** iki dosya hangi gün ve hangi `config.toml` ile çalıştırılırsa çalıştırılsın geçer (tarih ve ders adları testin içinde sabit).

### K8. Günlük gürültüsü ve bayat sayaçlar (küçük)

- 29 Ara 20:16'dan itibaren 39 kez, 10 sn arayla "Çalan ses dinlenemedi: 0x887c001e" (`voice/dongu.py:67`); aynı iş
  (`muzik_yorum.bak`, 10 sn'de bir) 29 kez "maximum number of running instances" uyarısı vermiş. Hata sürdükçe aralığı
  uzatmak yeter.
- `check_fail_youtube.count = 53`, YouTube kapalı olduğu hâlde duruyor; "YouTube <arama>" her seferinde geçersiz giriş
  uyarısıyla sonuç sayfasına düşüyor (2 kez). İşlev bozuk değil, günlük kirli.

## 3. Bellek: 3,7 GB neden, nasıl düşer

### Ne ölçüldü

Çalışan süreç (35216, 31 Ara 00:40): özel bellek 3704 MB, RAM'de 248 MB (en yüksek 1820 MB, model yüklenirken),
46 iş parçacığı. Bölge dökümü: 3428 MB özel ayrılmış yer, bunun 3119 MB'ı 32 MB'lık bloklar. Sistem: 31,7 GB RAM
(14,2 boş), ayırma sınırı 40,7 GB (11,9 boş), ekran kartı 8151 MB'ın 3955'i dolu.

"Özel bellek" ayrılmış (commit) yerdir, kullanılan RAM değildir. Windows'ta ekran kartına konan her şey için sistem
tarafında aynı boyutta yer ayrılır; o yere dokunulmadığı sürece RAM harcamaz ama ayırma sınırından ve ekran kartından düşer.

Aynı model ayrı bir deneme sürecinde yüklenip aşama aşama ölçüldü (çalışan Jarvis'e dokunulmadı):

| Aşama (bugünkü ayar: cuda, float16) | Özel bellek | RAM | Ekran kartı |
|---|---:|---:|---:|
| Boş Python | 8 MB | 16 MB | 0 |
| `faster_whisper` içe aktarıldı (491 MB'ı tek başına `numpy`) | 538 MB | 50 MB | 0 |
| Model yüklendi | 2820 MB | 224 MB | +2056 MB |
| İlk çözümleme (cuBLAS, cuDNN açılır) | 3672 MB | 698 MB | +2122 MB |
| Dört çözümleme daha | 3823 MB | 732 MB | +2079 MB |
| `model.model.unload_model()` | 1661 MB | 719 MB | ≈0 |
| `load_model()` (1,6 sn) + çözümleme | 3821 MB | 731 MB | +2079 MB |

Yani 3,7 GB'ın dökümü: model 2,2 GB + CUDA kütüphaneleri 1,0 GB + OpenBLAS 0,5 GB. Jarvis'in kendi kodu 55 MB
(`jarvis.api.app` içe aktarılınca). Sızıntı belirtisi yok: deneme süreci de aynı sayıya çıkıyor.

Seçeneklerin ölçülen etkisi (hepsi aynı betikle, tek tek):

| Ayar | Çalışırken | Model boşaltılınca | Ekran kartı (çalışırken) | 12 sn ses, 5 ışın |
|---|---:|---:|---:|---:|
| float16 (bugün) | 3823 MB | 1656 MB | 2079 MB | 469 ms |
| float16 + `OPENBLAS_NUM_THREADS=1` | 3338 MB | 1172 MB | ~2100 MB | (aynı) |
| int8_float16 | 2811 MB | 1702 MB | 1261 MB | 422 ms |
| int8_float16 + `OPENBLAS_NUM_THREADS=1` | 2326 MB | 1217 MB | 1191 MB | (aynı) |
| int8 (ekran kartında) | 2809 MB | 1700 MB | 1192 MB | 485 ms |

`OPENBLAS_NUM_THREADS`: 1 → numpy 9 MB, 2 → 42 MB, 4 → 106 MB, varsayılan → 491 MB. Süreler tek ölçüm ve gürültü
sesiyle; doğruluk ölçülmedi.

### Kararlar ve adımlar (uygulayacak model için)

**Adım 1. OpenBLAS'ı tek iş parçacığına indir (−480 MB, risksiz).**
`server/jarvis/main.py` dosyasının en başına, öbür içe aktarmalardan önce: `os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")`.
Aynı satır `server/jarvis/modules/kure.py`, `agent/overlay.py`, `modules/canli.py`, `voice/wispr.py` alt süreçleri için
gerekmez: ortam değişkeni alt süreçlere geçer. Neden zararsız: Jarvis numpy'yi ses seviyesi, yeniden boyutlama ve küre
çizimi için kullanıyor, hiçbiri BLAS çağırmaz; Whisper'ın işlemci yedeği ctranslate2'nin kendi iş parçacıklarını kullanır.

**Adım 2. Boşta modeli ekran kartından indir (boşta −2,2 GB, ekran kartı −2,1 GB).**
`server/jarvis/voice/stt.py`:
- `_son = time.monotonic()` her `transcribe`, `dur_duy`, `canli`, `parca` ve `warmup` sonunda güncellenir.
- `bosalt()`: `_lock` alınabiliyorsa (beklemeden) ve model yüklüyse `_model.model.unload_model()`; günlüğe "Whisper boşaltıldı".
- `_ensure()`: model nesnesi var ama `_model.model.model_is_loaded` yanlışsa `_model.model.load_model()` çağırır ve
  süreyi günlüğe yazar. (ctranslate2 4.9.0'da `unload_model`, `load_model`, `model_is_loaded` var; denendi.)
- `hazirla()`: beklemeyen iş parçacığında `_ensure()` çağırır.
- `bosta_bak()`: `time.monotonic() - _son > [voice] stt_bosalt_dakika * 60` ise ve aşağıdaki "kullanımda" koşullarının
  hiçbiri yoksa `bosalt()`.

"Kullanımda" (boşaltma yapılmaz): `kulak.acik()` doğru (sürekli dinleme açık); HUD son 30 sn içinde `/api/kulak?dinle=`
istemiş; Tab basılı; ders kaydı ya da deneme kaydı sürüyor; ajan görevi sürüyor.
`hazirla()` çağrılacak yerler: `/api/kulak?dinle=1|2` isteği (`app.py:319`), `/api/kulak/bas` (`app.py:364`) ve Tab'ın basılması (`modules/tus.py`),
`kulak.acik(True)`, telefondan `/api/stt`, `/api/voice`, `/api/voice/listen`, `/api/ders` isteğinin başı.
`server/jarvis/scheduler/jobs.py`: dakikada bir `stt.bosta_bak`. `server/jarvis/config.py` + `config.example.toml`:
`[voice] stt_bosalt_dakika = 10` (0 = hiç boşaltma, bugünkü davranış).
"Oyun modu" adımlarına `stt.bosalt()` eklemek iyi olur (oyun açılırken ekran kartı boşalsın); zorunlu değil.

**Adım 3. int8_float16'yı ölç, sonuç eşitse varsayılan yap (−1,0 GB, ekran kartı −0,8 GB).**
`[voice] stt_compute = "float16"` ayarı eklenir, `_load` onu kullanır. Varsayılan ancak ölçümden sonra değişir:
`scripts/olcum/ses_dogruluk.py sentez` ve `benzer_olc.py` iki ayarla çalıştırılır. Deniz'in kayıtları (`data/deneme`)
yalnız Deniz isteyince okunur; bu görevde kullanılmaz. Kural: sentez setinde doğru komut sayısı (şu an 124/196) en çok
1 düşerse ve yanlış iş sayısı (6) artmazsa varsayılan `int8_float16` olur; yoksa `float16` kalır ve sonuç yazılır.

**Yapılmayacak (şimdi):** ses tanımayı ayrı sürece taşımak. Boşta 1,2 GB'ı 0,2 GB'a indirir (CUDA kütüphaneleri ancak
süreç kapanınca bırakılıyor) ama kilit, akış ve "dur" algısını yeniden yazmak gerekir; yukarıdaki üç adım yeterli.

### Kabul ölçütü

Ölçüm çalışan Jarvis'te yapılmaz, bu daldan ikinci bir sunucu da açılmaz (zamanlayıcı, mikrofon ve gerçek bildirimler
başlar; anahtarlık ortak). Ayrı bir süreçte, geçici `JARVIS_DATA_DIR` ile yalnız `jarvis.voice.stt` içe aktarılır:
`stt.warmup()` → ölç → `stt_bosalt_dakika` küçük bir değerle `stt.bosta_bak()` → ölç → `stt.transcribe(...)` → ölç.
Ham model sayıları için aşağıdaki betik. Önce/sonra tablosu `docs/bellek-olcum.md`'ye yazılır.

| Durum | Bugün | Hedef |
|---|---:|---:|
| Boşta (son ses işinden 10 dk sonra, sürekli dinleme kapalı) özel bellek | 3,7 GB | ≤ 1,3 GB |
| Boşta ekran kartı (sunucu açılmadan öncesine göre) | +2,1 GB | ≤ +0,2 GB |
| Çalışırken özel bellek (float16) | 3,8 GB | ≤ 3,4 GB |
| Çalışırken özel bellek (int8_float16 seçilirse) | — | ≤ 2,4 GB |
| Boşaltılmış modelle ilk komutta ek bekleme (disk önbelleği sıcak) | 0 | ≤ 2,0 sn |

Ayrıca: yeni `tests/test_stt_bosalt.py` sahte modelle şunları gösterir: boşta süre dolunca boşaltılır; sürekli dinleme
açıkken, ders kaydı sürerken ve çözümleme sırasında boşaltılmaz; boşaltılmış modelle `transcribe` yeniden yükler;
`canli()` model boşken yükleme başlatmaz, boş metin döner. `test_kulak.py`, `test_hud.py`, `test_rapor25d.py`, `test_ders.py` geçer.

### Riskler

- **Soğuk disk önbelleği:** günlükte modelin yüklenmesi açılıştan hemen sonra 24-33 sn, sıcakken 3,0-3,5 sn (boşaltıp
  yeniden yükleme 1,6 sn ölçüldü). Uzun boşluktan sonra Windows dosyayı önbellekten attıysa ilk komut uzun bekler.
  Önlem: `hazirla()` kayıt başlarken çağrılır (konuşma süresi yüklemeyi örter); yükleme süresi günlüğe yazılır; 5 sn'yi
  aşan yükleme görülürse `stt_bosalt_dakika` 30'a çıkarılır.
- **Yarış:** boşaltma ve çözümleme aynı `_lock` altında olmalı; `bosalt()` kilidi bekleyerek almasın.
- **"Dur" algısı:** Jarvis konuşurken `dur_duy` çağrıldığı için `_son` taze kalır; yine de ajan görevi ve kaydırma
  sürerken boşaltma yapılmamalı ("kullanımda" listesi).
- **İşlemci yedeği:** model işlemcideyse (`_device == "cpu"`) boşaltma RAM'i gerçekten geri verir, yükleme daha uzun
  sürer; aynı kural uygulanır, süre günlükten izlenir.

### Ölçüm betiği

Depoya eklenmedi (bu görevde yalnız `docs/` yazıldı). Uygulayan model `scripts/olcum/bellek.py` olarak kaydedebilir;
`OLC_CT` ile hesap türü, `OPENBLAS_NUM_THREADS` ile tampon sayısı değişir.

```python
import ctypes, ctypes.wintypes as w, gc, importlib.util, os, subprocess, time
from pathlib import Path
CT = os.environ.get("OLC_CT", "float16")
k = ctypes.WinDLL("kernel32"); ps = ctypes.WinDLL("psapi"); k.GetCurrentProcess.restype = w.HANDLE
class PMC(ctypes.Structure):
    _fields_ = [("cb", w.DWORD), ("faults", w.DWORD)] + [(n, ctypes.c_size_t) for n in (
        "peak_ws", "ws", "a", "b", "c", "d", "pagefile", "peak_pagefile", "private")]
ps.GetProcessMemoryInfo.argtypes = [w.HANDLE, ctypes.c_void_p, w.DWORD]
def gpu():
    r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True)
    return int(r.stdout.strip() or -1)
g0 = gpu()
def olc(ad):
    c = PMC(); c.cb = ctypes.sizeof(c); ps.GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(c), c.cb)
    print(f"{ad:28s} ozel={c.private >> 20:5d} MB  ram={c.ws >> 20:5d} MB  ekran karti+={gpu() - g0:5d} MB", flush=True)
olc("bos python")
for mod in ("nvidia.cublas", "nvidia.cudnn"):
    s = importlib.util.find_spec(mod)
    d = Path(list(s.submodule_search_locations)[0]) / "bin"
    os.add_dll_directory(str(d)); os.environ["PATH"] = str(d) + os.pathsep + os.environ["PATH"]
import numpy as np
from faster_whisper import WhisperModel
olc("ice aktarildi")
yol = next(Path(os.path.expandvars(r"%LOCALAPPDATA%\Jarvis\models")).glob("models--*large-v3-turbo/snapshots/*"))
m = WhisperModel(str(yol), device="cuda", compute_type=CT, local_files_only=True); olc("model yuklendi")
ses = (np.random.default_rng(0).standard_normal(16000 * 12) * 0.05).astype("float32")
for _ in range(4):
    list(m.transcribe(ses, language="tr", beam_size=5, vad_filter=False, condition_on_previous_text=False)[0])
olc("dort cozumleme")
m.model.unload_model(); olc("bosaltildi")
t = time.monotonic(); m.model.load_model(); olc(f"yeniden yuklendi {int((time.monotonic() - t) * 1000)} ms")
```

Çalıştırma: `server\.venv\Scripts\python.exe -I bellek.py` (aynı anda yalnız bir kopya; ekran kartında çalışan Jarvis de var).

## 4. Sonraki beş iş

`docs/gorevler.md`'deki sıradaki satır (bellek + ilk üç kusur) §3 ve K1-K3'ü kapsıyor. Aşağıdakiler ondan sonrası için,
listeye aynen eklenebilir:

- [ ] [codex] Günlük ölçüm betiği `scripts/olcum/gunluk.py`: çalışan Jarvis'in `service.log` ve veritabanını YALNIZ okuyarak (`file:…?mode=ro`, mesaj metni ve belirteç yazdırmadan) şu sayıları üretir: söz bitiminden sese (ortanca, %90), Claude'a giden cevap payı, gün gün sabah özeti gitti mi, Learn/OBS/takvim son bakış yaşı, ajan görevlerinde başarı oranı ve adım süresi, süreç özel belleği ve RAM'i. Çıktı `docs/olcum-<tarih>.md`. Kabul: 31 Aralık verisinde `docs/inceleme-3112.md` §1'deki sayıları (2,7 sn, %44, 3/8, 25/47) ±%5 ile yeniden üretir; testte sahte günlükle çalışır.
- [ ] [codex] `server/tests/test_rapor25b.py` ve `test_rapor25c.py` tarihten ve yerel `config.toml`'dan bağımsız olsun: bugünün tarihi ve ders adları testin içinde sabitlenir, uygulama kodunun davranışı değişmez. Kabul: iki dosya sistem tarihi 25 Aralık 2026, 31 Aralık 2026 ve 15 Mart 2027 iken ve `config.toml` yokken 0 hata verir; 43 test dosyasının 43'ü geçer.
- [ ] [claude] Ses tanımada `int8_float16`'yı doğrulukla ölç (§3 adım 3, bellek görevinde yapılmadıysa): `scripts/olcum/ses_dogruluk.py sentez` ve `benzer_olc.py` iki ayarla, tek tek. Deniz'in kayıtlarını (`data/deneme`) okuma. Kabul: iki ayarın doğru komut, yanlış iş ve süre tablosu `docs/bellek-olcum.md`'de; doğru komut en çok 1 düştüyse ve yanlış iş artmadıysa varsayılan `int8_float16`, değilse `float16` kalır ve nedeni yazılır.
- [ ] [claude] [zor] Claude'a giden komutları yerele al: çalışan veritabanını salt okunur açıp son 14 günde `source='claude'` ve `intent` dolu cevapların önceki kullanıcı cümlelerini çıkar (metinleri belgeye ya da commit'e yazma, yalnız sayıları), iki ve daha çok kez geçen söyleyişleri `router/liste.py` / `router/ek_dogal.py` ile Claude'suz yapılır hâle getir; her biri için `tests/test_dogal.py`'ye olumlu ve olumsuz cümle. Yeni iş ekleme, ajan/mail/silme/ödeme niyetlerine dokunma. Kabul: aynı cümle kümesinde Claude'a giden komut payı %44'ten %30'un altına iner; `run_corpus.py` doğru ≥ 657, yanlış ≤ 22; `benzer_olc.py` 267 olumsuz cümlede 0 yanlış iş.
- [ ] [codex] Günlük gürültüsü: `voice/dongu.py` çalan sesi dinleyemediğinde (ör. `0x887c001e`) aynı hatayı 10 dakikada en çok bir kez yazsın ve `muzik_yorum.bak` hata sürerken 10 sn yerine 2 dakikada bir denesin; "maximum number of running instances" uyarısı çıkmasın. YouTube kapalıyken (`[youtube] enabled = false`) "YouTube <arama>" API'yi hiç denemeden sonuç sayfasını açsın. Kabul: sahte hata veren dinleyiciyle 10 dakikalık benzetimde en çok 1 uyarı satırı; `test_video.py`, `test_router.py` ve müzik yorumunu sınayan `test_rapor25c.py` geçer (önce ikinci görev).

## 5. Deniz'in kararını bekleyenler

- 27 Aralık kararı sürüyor mu? Sürüyorsa önce `docs/test-listesi.md` en baştaki 20 deneme ve öbür 9 komutun seçimi; yeni özellik (haber gibi) ondan sonra.
- Konuşma yolu: sürekli dinleme ve küre kapalı. Açık kalacak biri seçilmezse Jarvis günlük kullanılmaz; hangisi (küre, Tab, pano açılışta)?
- OBS güvenlik kodu: telefonda Jarvis → Panel (dört gündür bekliyor).
- Telefonda 0.8.8 güncellemesi.
- Özet öğleden sonra da gelsin mi (K1 varsayılanı: 18:00'e kadar).
- 27 Aralık'tan kalan soru: Ultron silmeden önce sorsun mu (`docs/devir.md`).
- Yol haritasının yeniden yazılması (§1 sonu).

## 6. Yöntem ve sınırlar

- Yapılanlar: süreç ve modül listesi; `VirtualQueryEx` ile bölge boyutları (bellek içeriği okunmadı); `nvidia-smi`;
  `service.log` ve `service.log.1` (13 Kas - 31 Ara, 20.071 satır) üzerinde sayım; `jarvis.db` salt okunur (KV anahtar
  adları ve zaman damgaları, mesaj sayıları, cihaz son görülme; `token_hash`, `fcm_token` ve mesaj metni okunmadı);
  `agent_runs` 49 dosyanın bitiş durumu ve süreleri; yerel `config.toml` (e-posta maskeli); 43 test dosyası tek tek;
  bellek deneyi ayrı süreçte beş ayarla, sırayla; üç haber kaynağına hesapsız gerçek istek; APK imza karşılaştırması
  (yayınlanmış 0.8.6 indirildi, geçici klasöre).
- Yapılmayanlar: çalışan Jarvis'e komut gönderilmedi (yerel belirteç gerektirir), durdurulmadı; ses, ışık, müzik, fare
  denenmedi; gerçek Gmail, OBS, Learn, Spotify hesabına girilmedi; Deniz'in deneme kayıtları (`data/deneme`) açılmadı;
  Android kodu ve HUD ayrıntılı okunmadı; Bekçi ve Kurul'un iç mantığı yeniden ölçülmedi, sayılar `docs/bekci.md` ve
  `docs/kurul-gercek.md`'den.
- Emin olmadıklarım: Habertürk sertifika hatasının nedeni (K3); telefondaki sürüm (günlükten çıkarım); Spotify'ın bugünkü
  durumu; `int8_float16`'nın Türkçe komutlarda doğruluğu (ölçülmedi); ekran kartı sayıları `nvidia-smi` toplamından farkla
  alındı, başka programlar ±100 MB oynatmış olabilir.
- Zaman damgaları yerel saat. Sabah özeti sayımı "Sabah özeti gönderildi/sırada bekliyor" günlük satırına dayanıyor; bu
  satır 23 Aralık'tan önce yoktu, o yüzden pencere 23-30 Aralık.
