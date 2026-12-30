# Kurul gerçek model denemesi · 30 Aralık 2026

**Küçük bir masaüstü uygulaması için SQLite mı düz JSON mu?**

`jarvis.modules.kurul.sor` bir kez doğrudan çağrıldı. Üç üye iki turda da yanıt verdi. **Toplam süre 22,20 saniye** oldu. Hata veya zaman aşımı görülmedi. İkinci deneme yapılmadı.

| Üye | İlk görüş | İtiraz |
| --- | ---: | ---: |
| Claude | 3,67 sn | 3,28 sn |
| Codex | 5,50 sn | 4,95 sn |
| Gemini | 9,67 sn | 12,51 sn |

Üye süreleri istemci süreçlerinin çalışma süresidir. Her turda üçü aynı anda çalıştı. Toplam süre, işlevin çağrılmasından sonucun dönmesine kadar ölçüldü.

## İlk görüşler

- **Claude** — Verileriniz büyüyecek veya sorgulanacaksa SQLite, yalnızca birkaç ayar saklayacaksanız düz JSON kullanın.
- **Codex** — Küçük masaüstü uygulaman için güvenilir veri saklama ve kolay sorgulama sağlayan SQLite’ı öneririm.
- **Gemini** — Veri bütünlüğü ve sorgulama için SQLite kullanın, yalnızca basit yapılandırma ayarlarında düz JSON tercih edin.

## İtirazlar

- **Claude** — Codex, yalnızca birkaç ayar saklanacaksa düz JSON'un daha basit ve yeterli olacağını atlıyor.
- **Codex** — Veri hacmi küçük olsa bile sık güncellemelerde JSON kullanmak veri bütünlüğünü riske atabilir.
- **Gemini** — Codex basit ayarlarda JSON sadeliğini dışlarken, Claude ani çökmelerdeki veri bütünlüğü riskini atlıyor.

İki üye Gemini’nin önerisini seçti. Üç üye aynı öneriye oy vermediği için Kurul “Uzlaşamadılar” dedi.

## Deneme koşulları

Claude köprüsünde Sonnet, Codex için salt okunur geçici oturum ve Gemini için resmî `agy` istemcisinin araçsız ajanı kullanıldı. Geçici profiller repo içinde tutuldu. Claude ve Codex için üst dizinlerdeki proje talimatlarının yüklenmesi kapatıldı. Jarvis servisi başlatılmadı, ses çalınmadı ve bildirim gönderilmedi.
