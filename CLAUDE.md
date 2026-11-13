# Jarvis — Claude Code notları

Plan: [brief.md](brief.md). Kurulum ve doğrulamalar: [docs/kurulum.md](docs/kurulum.md).
Deniz'le **Türkçe** konuş.

## Çalışma şekli
- brief.md §9'daki aşamaları sırayla yap. Her aşamanın sonunda kabul kriterlerini kendin doğrula,
  sonra **Deniz test etsin diye dur**. Test geçince commit at. Push için sor.
- Durum: **Aşama 0 tamam.** Sıradaki: **Aşama 1** (Android sohbet ekranı + niyet yönlendirici + FCM).

## Güvenlik (brief §8'e ek, deneyerek öğrenildi)
- Gizli bilgiyi (şifre, token) sohbette, ekran görüntüsünde, dosyada, log'da isteme. Deniz
  **Windows Terminal**'de girer: `uv run python -m jarvis.setup_credentials <anahtar> --pano`
  (değeri kopyalar, **yapıştırmaz**; araç panodan alıp keyring'e yazar ve panoyu temizler).
  Komut satırına yapıştırılan değer PowerShell geçmişine düşer. Eski konsol (conhost)
  penceresinde kopyala/yapıştır güvenilir değil.
- Sistem/güvenlik ayarlarını (güvenlik duvarı, WoL, Hızlı Başlatma, BIOS) Claude değiştirmez:
  tam komutu hazırla, Deniz **yönetici Terminal**'de çalıştırır. Yeni bir port açılacaksa yeni kural
  gerekir; mevcut kural sadece 8765 / Tailscale arayüzü / 100.64.0.0/10.

## PC servisi (`server/`, Python 3.12, uv)
- `uv run jarvis-server` → sadece Tailscale IP'sini dinler (PC: 100.119.168.10:8765,
  telefon S24 FE: 100.101.51.1). `--host 127.0.0.1` yerel test için.
- Uzun süre çalışacak süreçleri (sunucu vb.) **Terminal panelinde** başlat; Bash arka plan işi
  Claude Code oturumu yeniden başlayınca ölüyor.
- `server/config.toml` git'e girmez; `[brain] model = "opus"`.

## claude -p köprüsü (`jarvis/brain/claude_bridge.py`)
- Abonelik token'ı keyring'de (`claude_oauth_token`, `claude setup-token`, 1 yıl), alt sürece
  `CLAUDE_CODE_OAUTH_TOKEN` olarak verilir. ANTHROPIC_* değişkenleri alt sürece geçirilmez.
- `claude.exe` doğrudan çağrılır (`.cmd` yok), komut stdin'den gider. `--bare` **kullanılmaz**
  (abonelik girişini okumaz). Yerleşik araçlar kapalı (`--tools ""`), `--strict-mcp-config`.
- Çalışma klasörü repo **dışında** (`%LOCALAPPDATA%\Jarvis\brain_workspace`): Claude üst
  klasörlerdeki CLAUDE.md'leri de okur, bu dosya beyne sızmamalı.
- Hesap **Pro**: kota dar. Basit komutlar yönlendiricide kalmalı (brief §2.4).

## Android
- Android Studio: `C:\Program Files\Android\Android Studio`; SDK: `%LOCALAPPDATA%\Android\Sdk`
  (API 34–36). `adb` PATH'te değil: `%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe`.
- Sistem Java'sı 25 (Gradle/AGP ile uyumsuz olabilir). Gradle için
  `JAVA_HOME=C:\Program Files\Android\Android Studio\jbr` (JDK 21) kullan.

## Bilinen kararlar
- YouTube: doğrulanmamış projelerden yüklemeler artık private'a kilitlenmiyor →
  kod `privacyStatus=private`'ı her zaman kendisi gönderir, public'e asla izin vermez.
- `jarvis/mcp_server/` (brief'teki `mcp/` yerine): `mcp` kütüphanesiyle ad çakışmasın diye.
