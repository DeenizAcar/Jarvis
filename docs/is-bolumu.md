# İş bölümü (24 Ara, Ultron turu)

Ortak dal: `ultron`. Her alt ajan kendi worktree'sinde, kendi dalında çalışır; **push ve main'e alma yok**, birleştirmeyi yönetici sohbet yapar.

| Sohbet | İş | Dokunduğu dosyalar |
|---|---|---|
| yönetici | HUD ve küre görünümü, sabah önerileri, kendini geliştirme, birleştirme, yayın | `hud/`, `modules/kure.py`, `kart.py`, `voice/`, `router/ek_gelisim.py`, ortak dosyalar, belgeler |
| hafiza-dosya | kendiliğinden hafıza, dosya bulma + özetleme | `router/ek_hafiza.py`, yeni modüller, `modules/kisisel.py`, `tests/test_hafiza.py` |
| pc-beceri | PC kamerası, bakım, uygulama süresi | `router/ek_pc.py`, yeni modüller, `tests/test_pcbeceri.py` |
| telefon | Ultron modu, renkler, Pilot serbestliği, modern arayüz (APK 0.7.0 / 21) | `android/` |

Kurallar: `modules/ultron.py` (`aktif()`; Ultron'da YALNIZ ödeme sorulur, Jarvis'te silme/kapatma/geri alınamaz işler `pending.ask` ile sorulur).
Güvenilmeyen içerik (dosya, ekran, fotoğraf) Claude'a yalnız `kopru().tek(...)` ile gider. Yan etkili fonksiyona `@real_effect`.
Test (`server/` içinden): `P=/c/GitHub/Jarvis/server/.venv/Scripts/python.exe; export PYTHONPATH="$(pwd -W)" PYTHONUTF8=1; "$P" tests/test_X.py`.
Yeni kalıptan sonra `test_router.py` ve `../scripts/olcum/run_corpus.py`. Canlı servise (`C:\GitHub\Jarvis`, port 8765) dokunma.
