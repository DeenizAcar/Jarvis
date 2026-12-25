# Jarvis-Kurulum-<surum>.exe uretir: .\kurulum\derle.ps1   (Inno Setup 6 ve uv ister). ASCII kalmali.
# Pakete yalniz commit'lenmis dosyalar girer: config.toml, veritabani, kayitlar ve anahtarlar giremez.
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe") |
    Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw 'Inno Setup 6 yok: winget install --id JRSoftware.InnoSetup -e' }
$uv = (Get-Command uv.exe).Source
$gradle = Get-Content (Join-Path $repo 'android\app\build.gradle.kts') -Raw
$surum = [regex]::Match($gradle, 'versionName = "([\d.]+)"').Groups[1].Value
if (-not $surum) { throw 'Surum okunamadi (android\app\build.gradle.kts)' }

$icerik = 'server', 'hud', 'scripts', 'kurulum', 'Jarvis.bat', ':(exclude)server/tests', ':(exclude)scripts/olcum',
    ':(exclude)scripts/son-oturum.py', ':(exclude)kurulum/derle.ps1', ':(exclude)kurulum/jarvis.iss'
if (git -C $repo status --porcelain -- server hud scripts kurulum Jarvis.bat) { throw 'Once commit et: pakete yalniz commit''lenmis dosyalar girer.' }

$cikti = Join-Path $repo 'dist'
$sahne = Join-Path $cikti 'paket'
if (Test-Path $sahne) { Remove-Item -LiteralPath $sahne -Recurse -Force }
New-Item -ItemType Directory -Force (Join-Path $sahne 'arac') | Out-Null
$tar = Join-Path $cikti 'paket.tar'
git -C $repo archive --format=tar -o $tar HEAD -- @icerik
if ($LASTEXITCODE) { throw 'git archive olmadi' }
& "$env:SystemRoot\System32\tar.exe" -xf $tar -C $sahne
if ($LASTEXITCODE) { throw 'tar acilmadi' }
Remove-Item -LiteralPath $tar
Copy-Item $uv (Join-Path $sahne 'arac\uv.exe')
Set-Content (Join-Path $sahne 'arac\uv-lisans.txt') 'uv, (c) Astral Software Inc., MIT ya da Apache-2.0. https://github.com/astral-sh/uv' -Encoding ascii

& $iscc /Qp "/DSurum=$surum" "/DKaynak=$sahne" "/O$cikti" (Join-Path $PSScriptRoot 'jarvis.iss')
if ($LASTEXITCODE) { throw 'Derleme olmadi' }
Get-Item (Join-Path $cikti "Jarvis-Kurulum-$surum.exe") | Select-Object FullName, Length
