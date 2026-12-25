# SmartThings Windows uygulamasindan isik parlakligini ayarlar (API/token yok; 14 Kas).
#   smartthings-isik.ps1 durum   -> "LEVEL <yuzde>"
#   smartthings-isik.ps1 <0-100> -> "OK <okunan yuzde>"
# Hata: "ERR <neden>", cikis kodu 1.
# Uygulamadaki "Isiklar" ozet penceresinin parlaklik cubugu (DimmerSlider) UIA'da deger kabul etmiyor:
# fareyle ayarlanir (~1 sn), okunan yuzdeye gore en fazla 4 kez duzeltilir.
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
  [DllImport("user32.dll")] public static extern IntPtr WindowFromPoint(POINT p);
  [DllImport("user32.dll")] public static extern IntPtr GetAncestor(IntPtr h, uint f);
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

# Deger oturana kadar bekler, en cok ~1,2 sn (sabit bekleme her isigi yavaslatiyordu)
function Wait-Level { for ($k = 0; $k -lt 9; $k++) { $l = Read-Level; if ([Math]::Abs($l - $target) -le 2) { break }; Start-Sleep -Milliseconds 100 }; $l }

# Lambanin elektrigi ya da baglantisi kesikse ugrasma (25 Ara: 'kapali' deyip 9 sn deniyordu). Uygulama yeni acildiysa bir an boyle gorunebilir.
function Is-Offline { $s = ById $w 'Status'; $s -and ($s.Current.Name -eq ([char]0x00C7 + 'evrimd' + [char]0x0131 + [char]0x015F + [char]0x0131) -or $s.Current.Name -eq 'Offline') }
for ($k = 0; $k -lt 6 -and (Is-Offline); $k++) { Start-Sleep -Milliseconds 400 }
if (Is-Offline) { [void][StInput]::ShowWindow($hwnd, 6); Fail 'cevrimdisi' }

if ($target -eq $null) { Write-Output "LEVEL $(Read-Level)"; [void][StInput]::ShowWindow($hwnd, 6); exit 0 }

# Isik kapaliyken cubuk calismaz: once ac/kapat dugmesi (Invoke, fare yok). Hedef 0 = kapat.
function Is-Off { $s = ById $w 'Status'; $s -and ($s.Current.Name -eq 'Kapal' + [char]0x0131 -or $s.Current.Name -eq 'Off') }
function Toggle-Power { $b = ById $w 'ActionButton'; if (-not $b) { Fail 'ac/kapat dugmesi yok' }; $b.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke(); Start-Sleep -Milliseconds 2500 }
$once = if (Is-Off) { 0 } else { Read-Level }
if ($target -eq 0) {
  if ($once -ne 0) { Toggle-Power }
  Write-Output "OK 0 $once"
  [void][StInput]::ShowWindow($hwnd, 6)
  exit 0
}
if (Is-Off) { Toggle-Power; $slider = ById $w 'DimmerSlider' }

$old = New-Object StInput+POINT
[void][StInput]::GetCursorPos([ref]$old)
# Cubugun huyu (25 Ara, denenerek): dolu kismin SAGINA tiklama kabul edilmez, tutamac en sagdayken surukleme de tutmaz.
# Azaltma = tiklama. Artirma = tutamaci saga surukleme; tutamac 82'den yukaridaysa once 80'e tiklanir.
$r = $slider.Current.BoundingRectangle
$y = [int]($r.Y + $r.Height / 2)
function Move-To($x) { [void][StInput]::SetCursorPos([int]$x, $y); [StInput]::mouse_event(0x0001, 1, 0, 0, [UIntPtr]::Zero) }
# Deniz fareyi kullaniyorsa ya da ustte baska pencere varsa TIKLANMAZ (25 Ara: tiklama yandaki pencereye gidebiliyordu)
function Press($x) {
  [void][StInput]::SetCursorPos([int]$x, $y); Start-Sleep -Milliseconds 120
  $p = New-Object StInput+POINT; [void][StInput]::GetCursorPos([ref]$p)
  if ([Math]::Abs($p.X - [int]$x) -gt 3 -or [Math]::Abs($p.Y - $y) -gt 3 -or [StInput]::GetAncestor([StInput]::WindowFromPoint($p), 2) -ne $hwnd) { throw 'mesgul' }
  [StInput]::mouse_event(0x0002, 0, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 70
}
function Release { [StInput]::mouse_event(0x0004, 0, 0, 0, [UIntPtr]::Zero) }
try {
  $level = Read-Level
  $frac = [Math]::Max(0.01, $target / 100.0)
  for ($try = 0; $try -lt 4 -and [Math]::Abs($level - $target) -gt 2; $try++) {
    if ($target -lt $level) {
      Press ($r.X + $r.Width * $frac); Release
    } else {
      if ($level -gt 82) {
        Press ($r.X + $r.Width * 0.80); Release
        for ($k = 0; $k -lt 8 -and $level -gt 82; $k++) { Start-Sleep -Milliseconds 80; $level = Read-Level }
      }
      $x0 = $r.X + $r.Width * [Math]::Max(0.01, $level / 100.0)
      $x1 = $r.X + $r.Width * $(if ($target -ge 98) { 1.08 } else { $frac })
      Press $x0
      for ($s = 1; $s -le 14; $s++) { Move-To ($x0 + ($x1 - $x0) * $s / 14); Start-Sleep -Milliseconds 25 }
      Start-Sleep -Milliseconds 80
      Release
    }
    Start-Sleep -Milliseconds 200
    $level = Wait-Level
    if ($level -lt 0) { break }
    if ([Math]::Abs($level - $target) -gt 2) { $frac = [Math]::Min(1.05, [Math]::Max(0.005, $frac + ($target - $level) / 100.0)) }
  }
  Write-Output "OK $level $once"
}
catch { if ("$_" -like '*mesgul*') { Write-Output 'ERR mesgul' } else { Write-Output "ERR $_" } }
finally {
  [void][StInput]::SetCursorPos($old.X, $old.Y)
  [void][StInput]::ShowWindow($hwnd, 6)  # simge durumuna kucult
}
