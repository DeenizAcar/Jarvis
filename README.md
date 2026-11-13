# Jarvis

Deniz'in kişisel asistanı. Ayrıntılı plan: [brief.md](brief.md). Kurulum: [docs/kurulum.md](docs/kurulum.md).

```
server/    PC servisi (Python 3.12, FastAPI). Çalıştırma: cd server; uv run jarvis-server
android/   Android uygulaması (Aşama 1'de başlar)
docs/      Kurulum notları, BIOS/WoL rehberi
```

Gizli bilgiler keyring'de durur: `uv run python -m jarvis.setup_credentials`.
Şifre/token koda, commit'e, log'a veya sohbete yazılmaz.
