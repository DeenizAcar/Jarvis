Ölçüm betikleri (23 Ara 2026). `server/` klasöründen: `PYTHONIOENCODING=utf-8 uv run --no-sync python ../scripts/olcum/<ad>.py`
- `bench_live.py`: çalışan servise 20 `/health` isteği (sadece okur). Beklenen: ortanca < 10 ms.
- `hud_ab.py`: HUD çizim maliyeti, eski sürüm (`caa5dcd^`) ile şimdiki. Görünmez, sessiz Edge.
- `stt_ab.py`: Whisper yeniden deneme ayarı (TTS önbelleğindeki seslerle, ~1 dk, ekran kartı kullanır).
- `run_corpus.py` + `corpus.txt` + `harness.py`: 678 cümlelik yönlendirici denemesi. Her şey sahte; `JARVIS_NO_SCHEDULER=1` ve geçici
  `JARVIS_DATA_DIR` ile çalıştır.
- `benzer_olc.py` + `benzer_set.txt`: sesi benzeyen komut tanıma (birkaç sn). `ses_dogruluk.py deniz sentez`: Deniz'in kayıtları ve bozulmuş sentetik ses (~2 dk).
- `hud_gor.py <resim klasörü>`: HUD'u gerçek Chrome'da sahte kulakla dener, resim çeker (~25 sn; canlı yazı, okuma, görev, gösteri).
