# SmartThings Windows uygulamasindan isik parlakligini ayarlar (API/token yok; 14 Kas).
#   smartthings-isik.ps1 durum   -> "LEVEL <yuzde>"
#   smartthings-isik.ps1 <0-100> -> "OK <okunan yuzde>"
# Hata: "ERR <neden>", cikis kodu 1.
# Uygulamadaki "Isiklar" ozet penceresinin parlaklik cubugu (DimmerSlider) UIA'da deger kabul etmiyor;
# artirmada once tutamac suruklenir, sonra cubukta orana gore tiklanir, okunan yuzdeye gore en fazla
# 4 kez duzeltilir. Fare ~1-2 sn kullanilir.
# Konumdaki TUM isiklari etkiler (Deniz'de tek isik var: "Deniz Oda"). Oturum kilitliyken calismaz.
# Dosya bilerek ASCII.
param([Parameter(Mandatory = $true)][string]$Hedef)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
Add-Type @'
using System; using System.Runtime.InteropServices;
public static class StInput {
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT p);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, UIntPtr e);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  public struct POINT { public int X; public int Y; }
}
'@
[void][StInput]::SetProcessDPIAware()
$AE = [Windows.Automation.AutomationElement]
$root = $AE::RootElement
$TC = [Windows.Automation.Condition]::TrueCondition
$APP = 'shell:AppsFolder\SAMSUNGELECTRONICSCO.LTD.SmartThingsWindows_3c1yjt4zspk6g!App'
function Fail($m) { Write-Output "ERR $m"; exit 1 }
function ById($p, $id) { $p.FindFirst('Descendants', (New-Object Windows.Automation.PropertyCondition($AE::AutomationIdProperty, $id))) }

$target = $null
if ($Hedef -ne 'durum') {
  $n = 0
  if (-not [int]::TryParse($Hedef, [ref]$n) -or $n -lt 0 -or $n -gt 100) { Fail "gecersiz hedef: $Hedef" }
  $target = $n
}

function Get-Win { $root.FindAll('Children', $TC) | Where-Object { $_.Current.Name -eq 'SmartThings' -and $_.Current.ClassName -eq 'ApplicationFrameWindow' } | Select-Object -First 1 }
$w = Get-Win
if (-not $w) {
  Start-Process $APP
  for ($i = 0; $i -lt 30 -and -not $w; $i++) { Start-Sleep -Milliseconds 500; $w = Get-Win }
}
if (-not $w) { Fail 'SmartThings penceresi acilmadi' }
$hwnd = [IntPtr]$w.Current.NativeWindowHandle
[void][StInput]::ShowWindow($hwnd, 9)
[void][StInput]::SetForegroundWindow($hwnd)
Start-Sleep -Milliseconds 500

# "Isiklar" ozet penceresi acik degilse ac
$slider = ById $w 'DimmerSlider'
if (-not $slider -or $slider.Current.IsOffscreen) {
  $sum = $null
  for ($i = 0; $i -lt 20 -and -not $sum; $i++) {
    $sum = $w.FindAll('Descendants', (New-Object Windows.Automation.PropertyCondition($AE::ControlTypeProperty, [Windows.Automation.ControlType]::ListItem))) |
      Where-Object { $_.Current.Name -like 'I*klar,*' -or $_.Current.Name -like 'Lights,*' } | Select-Object -First 1
    if (-not $sum) { Start-Sleep -Milliseconds 500 }
  }
  if (-not $sum) { Fail 'Isiklar karti bulunamadi' }
  $sum.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
  for ($i = 0; $i -lt 10; $i++) { Start-Sleep -Milliseconds 300; $slider = ById $w 'DimmerSlider'; if ($slider -and -not $slider.Current.IsOffscreen) { break } }
}
if (-not $slider) { Fail 'parlaklik cubugu bulunamadi' }

function Read-Level { $t = ById $slider 'SelectedColorHSVValue'; if ($t) { [int]$t.Current.Name } else { -1 } }

if ($target -eq $null) { Write-Output "LEVEL $(Read-Level)"; [void][StInput]::ShowWindow($hwnd, 6); exit 0 }

# Isik kapaliyken cubuk calismaz: once ac/kapat dugmesi (Invoke, fare yok). Hedef 0 = kapat.
function Is-Off { $s = ById $w 'Status'; $s -and ($s.Current.Name -eq 'Kapal' + [char]0x0131 -or $s.Current.Name -eq 'Off') }
function Toggle-Power { $b = ById $w 'ActionButton'; if (-not $b) { Fail 'ac/kapat dugmesi yok' }; $b.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke(); Start-Sleep -Milliseconds 2500 }
if ($target -eq 0) {
  if (-not (Is-Off)) { Toggle-Power }
  Write-Output "OK 0"
  [void][StInput]::ShowWindow($hwnd, 6)
  exit 0
}
if (Is-Off) { Toggle-Power; $slider = ById $w 'DimmerSlider' }

$old = New-Object StInput+POINT
[void][StInput]::GetCursorPos([ref]$old)
try {
  $r = $slider.Current.BoundingRectangle
  $frac = [Math]::Min(0.99, [Math]::Max(0.01, $target / 100.0))
  $level = -1
  # Artirmada cubuga tiklama her zaman tutmuyor (16 Ara: 10 -> 50 dort tiklamada kalmadi). Once tutamaci
  # (mevcut seviyenin konumu) basili tutup hedefe adim adim surukle; sonra asagidaki tiklama dongusu duzeltir.
  $cur = Read-Level
  if ($cur -ge 0 -and $target -gt $cur + 4) {
    $y = [int]($r.Y + $r.Height / 2)
    $x0 = [int]($r.X + $r.Width * [Math]::Min(0.99, [Math]::Max(0.01, $cur / 100.0)))
    $x1 = [int]($r.X + $r.Width * $frac)
    [void][StInput]::SetCursorPos($x0, $y); Start-Sleep -Milliseconds 120
    [StInput]::mouse_event(0x0002, 0, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 120
    for ($s = 1; $s -le 12; $s++) {
      [void][StInput]::SetCursorPos([int]($x0 + ($x1 - $x0) * $s / 12), $y); Start-Sleep -Milliseconds 25
    }
    Start-Sleep -Milliseconds 80
    [StInput]::mouse_event(0x0004, 0, 0, 0, [UIntPtr]::Zero)
    Start-Sleep -Milliseconds 1200
    $level = Read-Level
  }
  for ($try = 0; $try -lt 4; $try++) {
    if ($level -ge 0 -and [Math]::Abs($level - $target) -le 4) { break }
    $x = [int]($r.X + $r.Width * $frac); $y = [int]($r.Y + $r.Height / 2)
    [void][StInput]::SetCursorPos($x, $y); Start-Sleep -Milliseconds 120
    [StInput]::mouse_event(0x0002, 0, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 60
    [StInput]::mouse_event(0x0004, 0, 0, 0, [UIntPtr]::Zero)
    Start-Sleep -Milliseconds 1200
    $level = Read-Level
    if ($level -lt 0 -or [Math]::Abs($level - $target) -le 4) { break }
    $frac = [Math]::Min(0.995, [Math]::Max(0.005, $frac + ($target - $level) / 100.0))
  }
  Write-Output "OK $level"
}
finally {
  [void][StInput]::SetCursorPos($old.X, $old.Y)
  [void][StInput]::ShowWindow($hwnd, 6)  # simge durumuna kucult
}
