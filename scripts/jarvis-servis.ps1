# Jarvis PC servisini yonetir. (Mesajlar bilerek ASCII: PowerShell 5.1 BOM'suz UTF-8'i bozuyor.)
#
#   .\scripts\jarvis-servis.ps1 kur      # YONETICI Terminal: oturum acilinca otomatik baslat
#   .\scripts\jarvis-servis.ps1 kaldir   # YONETICI Terminal: otomatik baslatmayi kaldir
#   .\scripts\jarvis-servis.ps1 baslat   # simdi baslat (pencere acilmaz)
#   .\scripts\jarvis-servis.ps1 durdur   # durdur (uv sync oncesi sart)
#   .\scripts\jarvis-servis.ps1 durum    # calisiyor mu + son log satirlari
#   .\scripts\jarvis-servis.ps1 log      # logu canli izle (Ctrl+C ile cik)
#   .\scripts\jarvis-servis.ps1 hud      # PC'de HUD penceresini ac
#   .\scripts\jarvis-servis.ps1 acilis   # HUD'u sesli acilis ozetiyle ac (oturum acilisi testi)
param(
    [Parameter(Position = 0)]
    [ValidateSet('kur', 'kaldir', 'baslat', 'durdur', 'durum', 'log', 'hud', 'acilis')]
    [string]$Komut = 'durum'
)

$ErrorActionPreference = 'Stop'
$TaskName = 'Jarvis'
$ServerDir = Join-Path (Split-Path $PSScriptRoot -Parent) 'server'
$Exe = Join-Path $ServerDir '.venv\Scripts\jarvis-service.exe'
$LogFile = Join-Path $env:LOCALAPPDATA 'Jarvis\logs\service.log'
$StopEventName = 'Local\JarvisServiceStop'

function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    return ([Security.Principal.WindowsPrincipal]$id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Get-Supervisor {
    # jarvis-service.exe (baslatici) ve onun pythonw'si
    return @(Get-Process -Name 'jarvis-service' -ErrorAction SilentlyContinue)
}

function Get-JarvisProcesses {
    # Servise ait butun surecler: yolu server\.venv altinda olanlar
    $venv = (Join-Path $ServerDir '.venv').ToLower()
    return @(Get-CimInstance Win32_Process | Where-Object {
        $_.ExecutablePath -and $_.ExecutablePath.ToLower().StartsWith($venv)
    })
}

function Wait-Server([int]$Seconds) {
    # Sunucu cevap verene kadar bekler; servis hic calismiyorsa beklemez.
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ($true) {
        try {
            Invoke-WebRequest -UseBasicParsing -TimeoutSec 3 'http://127.0.0.1:8765/health' | Out-Null
            return $true
        } catch { }
        if ((Get-Supervisor).Count -eq 0 -or (Get-Date) -ge $deadline) { return $false }
        Start-Sleep -Milliseconds 500
    }
}

function Require-Exe {
    if (-not (Test-Path $Exe)) {
        throw "Bulunamadi: $Exe  ->  once: cd $ServerDir ; uv sync"
    }
}

switch ($Komut) {
    'kur' {
        if (-not (Test-Admin)) { throw 'Bu komut YONETICI Terminal ister (Baslat''a sag tik -> Terminal (Yonetici)).' }
        Require-Exe
        $user = "$env:USERDOMAIN\$env:USERNAME"
        # --login: oturum acilisinda HUD penceresi + sesli acilis ozeti (config: [briefing] hud_on_login)
        $action = New-ScheduledTaskAction -Execute $Exe -Argument '--login' -WorkingDirectory $ServerDir
        $trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
        # Interactive: sadece oturum acikken, kullanicinin kendi hesabiyla (keyring okunabilsin). Yukseltilmis degil.
        $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
        $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
            -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) `
            -Priority 4  # varsayilan 7 = dusuk islemci/disk onceligi (servis yine de kendini normale alir: prio.py)
        Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal `
            -Settings $settings -Description 'Jarvis PC servisi (oturum acilinca, pencere-siz)' -Force | Out-Null
        Write-Host "Gorev kuruldu: '$TaskName' -> kullanici $user, oturum acilinca."
        Write-Host "Simdi baslatmak icin (normal Terminal): .\scripts\jarvis-servis.ps1 baslat"
    }
    'kaldir' {
        if (-not (Test-Admin)) { throw 'Bu komut YONETICI Terminal ister.' }
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host "Gorev kaldirildi. (Calisan servis durmadi; durdurmak icin: durdur)"
    }
    'baslat' {
        Require-Exe
        if ((Get-Supervisor).Count -gt 0) { Write-Host 'Zaten calisiyor.'; break }
        # Gorev Zamanlayici uzerinden: Start-Process ile baslatilan servis, onu baslatan terminalin /
        # Claude oturumunun alt sureci olur ve o kapaninca olur (16 Ara: hesap degisince Jarvis kapandi).
        # Gorevin --login argumani sadece [briefing] hud_on_login acikken HUD acar (yerelde kapali).
        $task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        if ($task) { Start-ScheduledTask -TaskName $TaskName }
        else { Start-Process -FilePath $Exe -WorkingDirectory $ServerDir }
        Start-Sleep -Seconds 3
        if ((Get-Supervisor).Count -gt 0) { Write-Host "Baslatildi. Log: $LogFile" }
        else { Write-Host "Baslamadi. Loga bak: $LogFile" }
    }
    'durdur' {
        if ((Get-Supervisor).Count -eq 0) {
            Write-Host 'Servis calismiyor.'
        } else {
            try {
                $ev = [System.Threading.EventWaitHandle]::OpenExisting($StopEventName)
                [void]$ev.Set()
                $ev.Dispose()
            } catch {
                Write-Host 'Durdurma sinyali gonderilemedi, zorla kapatilacak.'
            }
            $deadline = (Get-Date).AddSeconds(20)
            while ((Get-Supervisor).Count -gt 0 -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 500 }
            if ((Get-Supervisor).Count -gt 0) {
                Write-Host 'Kendiliginden kapanmadi, zorla kapatiliyor.'
                & taskkill.exe /IM jarvis-service.exe /T /F | Out-Null
                Start-Sleep -Seconds 1
            }
            Write-Host 'Servis durduruldu.'
        }
        $left = Get-JarvisProcesses
        if ($left.Count -gt 0) {
            Write-Host 'UYARI: server\.venv altindan hala calisan surecler var (uv sync kilitlenebilir):'
            $left | ForEach-Object { Write-Host ("  pid {0}  {1}" -f $_.ProcessId, $_.CommandLine) }
        }
    }
    'durum' {
        $task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        if ($task) { Write-Host "Otomatik baslatma: kurulu ($($task.State))" } else { Write-Host 'Otomatik baslatma: kurulu DEGIL' }
        $sup = Get-Supervisor
        if ($sup.Count -gt 0) { Write-Host ("Servis: calisiyor (pid {0})" -f (($sup | ForEach-Object Id) -join ', ')) }
        else { Write-Host 'Servis: calismiyor' }
        Get-JarvisProcesses | ForEach-Object { Write-Host ("  pid {0}  {1}" -f $_.ProcessId, $_.Name) }
        if (Test-Path $LogFile) {
            Write-Host "--- $LogFile (son 15 satir) ---"
            Get-Content $LogFile -Tail 15 -Encoding UTF8
        }
    }
    { $_ -in 'hud', 'acilis' } {
        # HUD'u cercevesiz Edge penceresinde acar (mikrofon icin 127.0.0.1 sart). Ayri profil:
        # servisin oturum acilisinda actigi pencereyle ayni (mikrofon izni bir kez verilir).
        # 'acilis': oturum acilisindaki gibi sesli acilis ozetiyle acar (test icin).
        $hudProfile = Join-Path $env:LOCALAPPDATA 'Jarvis\hud_profile'
        $url = 'http://127.0.0.1:8765/hud'
        if ($Komut -eq 'acilis') { $url += '#greet' }
        # Servis yeni basladiysa sunucu ~25 sn sonra hazir olur; beklemeden acilan pencere hata sayfasi gosterir.
        if (-not (Wait-Server 90)) { Write-Host "Sunucu cevap vermiyor, HUD acilmadi. Once: baslat. Log: $LogFile"; break }
        Start-Process 'msedge.exe' -ArgumentList "--app=$url", "--user-data-dir=`"$hudProfile`"", `
            '--window-size=1360,860', '--start-maximized', '--autoplay-policy=no-user-gesture-required', '--no-first-run', '--no-default-browser-check'
    }
    'log' {
        Get-Content $LogFile -Tail 30 -Wait -Encoding UTF8
    }
}
