## Yönlendirici stres testi

**Dosyalar** (`C:\Users\deniz\AppData\Local\Temp\claude\s\739759906719\scratchpad\router\`): `corpus.txt`, `run_corpus.py`, `harness.py` (sahteler; alt süreç ve ağ kapalı), `fuzz_seq.py`, `seq.py`, `wake_test.py`, `probe.py`, `probe2.py`, `result.txt`.
Çalıştırma: `cd /c/GitHub/Jarvis/server && PYTHONIOENCODING=utf-8 uv run --no-sync python <tam yol>\run_corpus.py`

**Bildirmem gerekenler**
- İlk corpus koşusunda `school.learn_snapshot()` sahte değildi. Boş geçici DB yüzünden gerçek IEULearn'e bağlandı (salt okuma, gerçek ödev ve not sayıları çıktıda göründü, geçici DB'ye yazıldı). Sonra ağ kapatıldı. Aynı yol `tests/test_router.py` içinde de açık olabilir (doğrulanmadı).
- Yanlışlıkla boş `server/probe.txt` oluşturdum, sonra sildim.
- `git status`'ta android, `agent/*`, `voice/tts.py` ve başka dosyalarda değişiklik var. Benim değil; `router/`, `wake.py`, `commands.py` temiz.

## Sayılar
- 678 cümle: 374 pozitif, 304 negatif.
- Ham sonuç: 506 doğru, 49 yanlış, 123 kaçan, 0 istisna.
- Pozitif 242/374 (%65). Negatif 264/304 (%87).
- 49 yanlışın 8'i tasarım gereği ya da tartışmalı (`test`, `ne yapıyorsun`, `kilitle`, `uyusun`, `duraklat`, `karıştır`, `karıştır aç`, `spotify'ı kapat`). Bunlar çıkınca 41 gerçek yanlış kalıyor; negatif yaklaşık %89.

## 16 Aralık düzeltmeleri
**Tutuyor:** eski/süresi dolmuş "evet", "ekranı kapat", "ceviz", eşzamanlı ajan görevi (0/200), "YouTube'u kapat/açmasana", "Spotify'ı aç", sistem sesi, "kapıyı çal", sessize al, "ödevlerim hakkında mail yaz", "chrome kapat" sorusu, "ekranda ne yazıyor".
**Kısmen:** ajanın kolay başlaması, "X çal" ve ödev/not kalıpları (aşağıda).

## Sıra ve güvenlik hataları (hepsi yeniden üretildi; `seq.py`)
| # | Yeniden üretim → sonuç | Yer (`router/intents.py`) | Düzeltme |
|---|---|---|---|
| 1 | Ajan çalışırken `bilgisayarı kapat` → `iptal` ("Görevi durdurdum", güç sorusu DURUYOR) → `evet` → **PC kapanır** | `_iptal` :410 (erken dönüş; `_ANSWER` temizliği atlatıyor) | ajan dallarından önce `pending.clear()` |
| 2 | Ajan onayı beklerken `bilgisayarı kapat` → `evet` (ajana gider) → `evet` → PC kapanır | `_onay` :389 | aynı |
| 3 | `bilgisayarı uyut, sonra bana bir fıkra anlat` → **uyku çalışır**, cevap yine Claude'a gider. `dün eve geldim, sonra ışığı kapat` → ışık kapanır. `sesi kıs, sonra da bana haberleri anlat` → ses kısılır, Claude aynı şeyi `run` ile tekrarlayabilir (tekrar kısmı doğrulanmadı) | `route` :1356-1365 (`all(replies)` yan etkilerden SONRA) | çalıştırmadan önce her parçanın bir kalıba uyduğunu kontrol et |
| 4 | `bilgisayarı kapat, sonra ışığı kapat` → "Emin misin? Işığı kapattım." → `evet` hiçbir şey yapmaz (ikinci parça soruyu siler) | :1359 ve `_route_one` :1376 | birleşik komutun sonraki parçalarında `pending.clear()` yapma |
| 5 | Ajan çalışırken `dur artık`, `tamam dur`, `durdur şunu`, `ya dur bir dakika` → **durmaz**, "göreve ekledim" | `ajan_dur` :1295 | `^((tamam\|ya\|hayır) )?(dur\|durdur\|yeter\|bırak)( (artık\|şunu\|bir dakika))?$` |
| 6 | Güç sorusu `kapat` iken `evet uyut` / `evet kilitle` → **kapatır**. close_app sorusunda `evet uyut` → chrome kapanır | `_ONAY` :384, `_onay` | "evet X" fiilini `p` eylemiyle eşleştir |
| 7 | İki eşzamanlı `evet` → güç eylemi **198/200 kez iki kez**, SQLAlchemy `DELETE ... 0 were matched` uyarısı | `router/pending.py:take` | kilit |

Küçük: `evet lütfen`, `evet evet`, `olur`, `tamam` onay sayılmıyor ve soruyu düşürüyor (güvenli ama sinir bozucu). `hayır kapatma`, `yok hayır` sessizce düşüyor. `jarvis` ve `...` soruyu düşürmüyor.

## ReDoS (kritik)
`_THEN` (:1353), `route()` içinde ham metne uygulanıyor. Art arda boşlukta patlıyor:
- 200 boşluk 56 ms, 400 boşluk 410 ms, **800 boşluk 9,7-22 sn**.
- `"saat"+" "*800+"kaç"` yeterli. `ChatIn` sınırı 4000 karakter; bu boyda fiilen takılır (süre dış kestirim). `re` GIL'i tuttuğu için sunucunun donması beklenir (doğrulanmadı).
- Düzeltme: `route()` başında `text = re.sub(r"\s+", " ", text)` (boşluk sadeleşince 4000'de 0 ms ölçüldü).

Diğer yavaşlar:
- `"ışığı aç, sonra "*300` → 2,9 sn ve eylem 300 kez çalışıyor (parça sayısını sınırla).
- Diğer 5000 karakterlik girdiler 22-190 ms; emoji, noktalama, `\x00`, ZWSP sorunsuz. 1500 rastgele cümlede 0 istisna, en kötü 50 ms.
- Corpus'ta 20-55 ms olanlar yalnız güç onayı ve ilk `apps.resolve` (DB/G-Ç, regex değil).

## Yanlış eşleşmeler (tehlikeye göre; regex önerileri `_THEN` dışında DENENMEDİ)
| Cümle → olan (beklenen: Claude, aksi yazılmadıkça) | Yer | En küçük düzeltme |
|---|---|---|
| `bilgisayarda bunu yapma`, `bilgisayarda hiçbir şey yapma`, `bilgisayarda chrome'u açma`, `ekranda film var kapatma`, `bilgisayarda bir sorun var / virüs olabilir / film izlemek istiyorum / oyun oynayacağım / ödev yapıyorum / python öğrenmek istiyorum`, `ekranda bir hata çıktı / bir çizik var`, `pc de fps düşüyor / ses yok / oyun açılmıyor` → **ajan fare ve klavyeyi alıyor** | `_AJAN` :748 | task emir fiiliyle bitsin: `(?P<task>.{3,}? (aç\|yaz\|bul\|tıkla\|kapat\|seç\|ara\|oynat\|durdur\|indir\|gir\|yap\|başlat))$` |
| `not defteri aç kapa oynama` → ajan; `chrome aç ve spotify aç` → ajan (beklenen iki yerel açma) | `_AJAN` 2. dal | `rest` tek başına yerel komutsa parçalara böl; olumsuzla biteni reddet |
| `youtube'u açar mısın / açsana`, `youtube'a gir` → **"açar mısın" aranıyor** (beklenen ana sayfa); `youtube aç ve sesi aç` → "aç ve sesi" aranıyor | `_YOUTUBE` :459 | fiil grubuna `açar mısın\|açsana\|açın\|gir\|git` |
| `youtube'u açtım`, `youtube bozuk`, `youtube çok yavaş bugün`, `youtube açtırma`, `youtube'u açınca donuyor`, `youtube'da bir video izledim`, `youtube premium almalı mıyım` → arama açılıyor | `_YOUTUBE`, `_YT_DEGIL` :456 | `q` varsa açık arama fiili zorunlu (`youtube'da kedi videoları` kaybolur) |
| `google ne zaman kuruldu`, `google hakkında bilgi ver`, `google mı bing mi daha iyi`, `google beni dinliyor`, `google bunu biliyor mu`, `google adamın biri`, `google sheets formülü yaz`, `google çeviri gibi ... yazmak istiyorum`, `googleda arama`, `google'da ne arayayım`; `google takvimi aç` (beklenen site) → Google araması | `_ARA` :985-987 | `^google (?P<q3>.+?) (ara\|arat)$`; q5'e `(?!arama$\|ne )` |
| `zil çal`, `islık çal`, `hırsız araba çal`, `yarın konserde gitar çal`, `bunu çal`, `beni çal`, `saati çal`, `hadi ışığı aç artık çal` → Spotify araması. `bana duman çalar mısın`, `ya bi sezen aksu çal` → sorgu "bana duman" / "ya bi sezen aksu" | `_MUSIC["cal"]` :600 | baştaki `(bana\|ya\|bi\|hadi\|şey) ` at; hariç listesine `zil\|ıslık\|islık\|bunu\|beni\|saati`; q'da `aç\|kapat` varsa reddet |
| `annem ödevim var mı diye sordu`, `ödevim var mı diye sorma bana`, `dün ödev var mı diye baktım`, `ödev var mı bilmiyorum`, `hocam ödevlerim yetişmedi…`, `ödevlerim yüzünden uyuyamadım / bitince çıkalım`, `testlerim kötü geçti…`, `notlarım yüzünden babam kızdı`, `…notlarım hiç iyi değil`, `notlarım kayboldu defterimi…`, `devamsızlığım yüzünden…`, `devamsızlığım silinir mi` → okul verisi sesli okunuyor | :1232-1239 (çıpasız `\b`) | iyelikli tek kelimeleri çıpala: `^(ya \|hani \|benim )?(ödevlerim\|testlerim\|notlarım\|devamsızlığım)( (ne\|neler\|kaç\|ne durumda\|söyle\|oku))?$`; ayrıca `diye\|yüzünden\|bilmiyorum` hariç |

## Kaçanlar (123), gruplar ve öneri
1. **Dolgu sözcükleri** (`ya, abi, tamam, hadi, şey, hemen, artık, be, bi, bakayım, bana, benim için, rica ediyorum, bi zahmet, jarvis hadi`): `ışığı aç ya`, `abi ışığı kapat`, `artık bilgisayarı kapat`, `saat kaç oldu ya`, `şu an saat kaç`. `_POLITE` (:1313) baştan ve sondan atsın.
2. **Ekler** (`açsana, kapatsana, söndürsene, uyutsana, yükseltsene, kapatalım, açalım, açın, kapatın, kilitleyin, azaltalım`): `_variants`'ta `-sana/-sene/-alım/-elim/-ın/-yin` köke indirilsin.
3. **Yazım ve Whisper:** `arttır`, `kapa`, `kapatt`, `ac`, `isigi`, `ışıgı`, `ışığıaç`, `sat kaç`, `saatkaç`, `yutup`, `chat gpt`, `volume'u`, `sessizden çık`. `arttır→artır`, `kapa→kapat`, son çare aksansız eşleştirme.
4. **Zaman:** `10 dakikaya`, `yarım saate`, `10 dakika kur`, `5 dakikaya alarm kur`, `bana 20 dakika sonra X hatırlat`, `bana su içmeyi 1 saat sonra hatırlat`, `yarın saat 9da beni uyandır` (`_SAAT_HATIRLAT` :1053'te `uyandır` yok), `akşam 8de` (sabah/akşam desteği yok).
5. **Takvim:** `bu akşam ne var`, `yarın programım nasıl`, `bugün etkinliğim var mı`, `yarın dersim var mı`, `bugün kaçta dersim var`, `hafta sonu planım var mı`, `yarın bir şeyim var mı`, `yarın ne var ya`.
6. **Hava:** `yarın yağmur var mı`, `yağmur yağacak mı bugün`, `yarın yağmurlu mu`, `izmir'de hava nasıl`.
7. **"sonra"sız birleşik** (`X ve Y`, `X, Y`, `X ardından Y`): `ışığı aç ve müziği aç`, `sesi kıs ve müziği aç`, `ışığı kapat, müziği durdur`, `ışığı kapat ardından…`. Parçaların hepsi yerelse böl (önce madde 3 düzeltilmeli).
8. **Ses, müzik, ışık:** `sesi fulle`, `sesi yarıya indir`, `ışığı yarıya indir`, `odayı aydınlat`, `devam et`, `bu şarkıyı geç`, `bu çalan ne`, `hangi şarkı bu`, `müziği sustur`, `spotify sesini yüzde 40 yap`.
9. **Sohbet ve okul:** `bugün hangi gün`, `ne günü`, `beni duyuyor musun`, `yardım et`, `sağ olasın`, `eline sağlık`, `hadi iyi geceler`, `günün özetini ver`, `özet geç bakalım`, `yaklaşan sınav var mı`, `ödevleri söyle`, `netflix açalım`, `maillerime bak`, `indirilenleri gösterir misin`, `hangi oyunlar yüklü`, `google'dan … diye ara`.

## wake.py (92 cümle, 23 sapma)
- **Kaçan:** `Ya / Peki / E / Şimdi / Lan / Günaydın Jarvis …` duyulmuyor. `_START` önekine bu sözcükleri ekle; `günaydın` komutta kalmalı. `Jarvis'ciğim`, `Jar vis`, `Yarvis`, `Javis`, `Jarwis`, `Charvis` de kaçıyor (Whisper bunları gerçekten üretiyor mu doğrulanmadı).
- **Yanlış tetik:** sonda bahsetme (`arkadaşlar bu Jarvis`, `benim projemin adı Jarvis`, `bunu yapan Jarvis`) ve başta (`Jarvis ne güzel isim diye…`, `Jarvis değil de başka bir şey`). Kural gereği kaçınılması zor. `ceviz`, `servis`, `derviş`, `Travis` temiz.
- Takip penceresindeki 4 tetik (`annem yemeğe çağırıyor` vb.) tasarım gereği.
- Regex yavaşlığı yok (en çok 1 ms).
- **Tutarsızlık:** `_route_one` yalnız düz "jarvis" atıyor. `Carvis ışığı aç` ve `Cervis saat kaç` doğrudan `route()`'a gelirse (bas-konuş yolu) Claude'a gidiyor. `wake._NAME` ortak kullanılsın.
