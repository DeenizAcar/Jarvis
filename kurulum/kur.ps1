# Kurulum sihirbazi calistirir: Python'u ve paketleri (surumleri uv.lock'ta sabit) kurulu klasore indirir.
# ASCII kalmali (PowerShell 5.1). Yarida kalirsa yeniden calistirmak zararsiz: eksikler tamamlanir.
param(
    [Parameter(Mandatory)][string]$Kok,
    [string]$Onbellek = ''          # bos = kurulu klasorde gecici, is bitince silinir
)
$ErrorActionPreference = 'Stop'
$Host.UI.RawUI.WindowTitle = 'Jarvis kurulumu: gerekli parcalar indiriliyor'
$Kok = $Kok.TrimEnd('\')
$sunucu = Join-Path $Kok 'server'
$uv = Join-Path $Kok 'arac\uv.exe'
$gecici = -not $Onbellek
if ($gecici) { $Onbellek = Join-Path $Kok '.uv-onbellek' }

foreach ($ad in 'VIRTUAL_ENV', 'UV_PROJECT_ENVIRONMENT', 'UV_PYTHON', 'UV_INDEX_URL', 'UV_DEFAULT_INDEX', 'PYTHONPATH', 'PYTHONHOME') {
    Remove-Item "Env:$ad" -ErrorAction SilentlyContinue
}
$env:UV_CACHE_DIR = $Onbellek
$env:UV_PYTHON_INSTALL_DIR = Join-Path $Kok 'python'
$env:UV_PYTHON_PREFERENCE = 'only-managed'   # bilgisayardaki baska Python'a dokunma, ona bagli kalma
$env:UV_PYTHON_INSTALL_BIN = '0'
$env:UV_PYTHON_INSTALL_REGISTRY = '0'
$env:UV_NO_CONFIG = '1'
$env:UV_HTTP_TIMEOUT = '120'

$arg = @('sync', '--frozen', '--no-dev', '--python', '3.12', '--project', $sunucu)
$kart = @(Get-CimInstance Win32_VideoController -ErrorAction SilentlyContinue | Where-Object { $_.Name -match 'NVIDIA' })
if ($kart.Count -eq 0) {
    # Ses tanima islemcide calisir (stt.py kendisi duser); 2 GB'lik ekran karti dosyalari gerekmez.
    Write-Host 'NVIDIA ekran karti yok: ses tanima islemcide calisacak (daha yavas).'
    $arg += @('--no-install-package', 'nvidia-cublas-cu12', '--no-install-package', 'nvidia-cudnn-cu12',
        '--no-install-package', 'nvidia-cuda-nvrtc-cu12')
} else {
    Write-Host "Ekran karti: $($kart[0].Name)"
}
Write-Host 'Python ve paketler indiriliyor. Internet hizina gore birkac dakika surebilir, bu pencereyi kapatma.'
Write-Host ''

$ErrorActionPreference = 'Continue'   # uv ilerlemeyi stderr'e yazar; cikti yakalanirsa PowerShell 5.1 bunu hata sayip durur
$tamam = $false
foreach ($deneme in 1..3) {
    & $uv @arg
    if ($LASTEXITCODE -eq 0) { $tamam = $true; break }
    if ($deneme -lt 3) { Write-Host "Olmadi, yeniden deneniyor ($deneme/3)..."; Start-Sleep -Seconds 5 }
}
if (-not $tamam) { exit 1 }

# Ilk kurulumda ornek ayarlardan config.toml. Var olan ayara dokunulmaz.
$ayar = Join-Path $sunucu 'config.toml'
if (-not (Test-Path $ayar)) {
    $utf8 = New-Object System.Text.UTF8Encoding($false)
    $metin = [IO.File]::ReadAllText((Join-Path $sunucu 'config.example.toml'), $utf8)
    # Bilgisayar acilinca kendiliginden pencere ve ses acilmasin
    $metin = [regex]::Replace($metin, '(?m)^hud_on_login = true ', 'hud_on_login = false')
    [IO.File]::WriteAllText($ayar, $metin, $utf8)
}

Write-Host 'Son kontrol...'
$env:JARVIS_NO_SCHEDULER = '1'
$env:PYTHONUTF8 = '1'
Push-Location $sunucu
& (Join-Path $sunucu '.venv\Scripts\python.exe') -c 'import jarvis.main, jarvis.api.app, jarvis.voice.stt, faster_whisper'
$kod = $LASTEXITCODE
Pop-Location
if ($kod -ne 0) { exit 2 }
if ($gecici) { Remove-Item -LiteralPath $Onbellek -Recurse -Force -ErrorAction SilentlyContinue }
exit 0
