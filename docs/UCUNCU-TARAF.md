# Üçüncü taraf kod (PC tarafı)

**Open Ultron** — Copyright 2026 Nitish, [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0). Aşağıdaki parçalar oradan
uyarlandı (çevrildi, kısaltıldı, Jarvis'e göre değiştirildi):

| Jarvis | Open Ultron | Değişiklik |
|---|---|---|
| `server/jarvis/voice/efekt.py` | `src/ultron/ultron_voice.py` (`fx`) | scipy yerine numpy; perde hız değişimiyle |
| `server/jarvis/modules/telefon.py` (Pilot talimatı) | `PilotRules.kt` | Türkçe arayüz, ek kurallar |
| `hud/index.html` (parçacık küresi) | `frontend/src/lib/neuralOrb.ts`, `orbStates.ts` | fikir ve durum biçimleri; WebGL2 kodu yeniden yazıldı |

Telefon tarafı: [android/UCUNCU-TARAF.md](../android/UCUNCU-TARAF.md). Öteki özelliklerde yalnız fikir alındı, kod alınmadı.

- **webgl-noise** (Ian McEwan, Ashima Arts; Stefan Gustavson), MIT: `hud/index.html` içindeki simplex gürültü fonksiyonu (`gur`) uyarlandı. https://github.com/ashima/webgl-noise
