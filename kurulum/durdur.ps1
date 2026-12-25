# Yalniz BU klasorden calisan Jarvis'i kapatir (guncelleme, kaldirma ve "Jarvis'i durdur" kisayolu). ASCII kalmali.
param([Parameter(Mandatory)][string]$Kok)
$Kok = $Kok.TrimEnd('\')
$yerler = @("$Kok\server\.venv\", "$Kok\python\")
function Bul {
    @(Get-CimInstance Win32_Process | Where-Object {
        $yol = $_.ExecutablePath
        $yol -and @($yerler | Where-Object { $yol.StartsWith($_, [StringComparison]::OrdinalIgnoreCase) }).Count
    })
}
$acik = Bul
if ($acik.Count -eq 0) { exit 0 }
if (@($acik | Where-Object { $_.Name -eq 'jarvis-service.exe' }).Count) {
    try {
        $olay = [System.Threading.EventWaitHandle]::OpenExisting('Local\JarvisServiceStop')
        [void]$olay.Set()
        $olay.Dispose()
    } catch { }
    $son = (Get-Date).AddSeconds(20)
    while ((Bul).Count -gt 0 -and (Get-Date) -lt $son) { Start-Sleep -Milliseconds 500 }
}
Bul | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Milliseconds 500
if ((Bul).Count -gt 0) { exit 1 }
exit 0
