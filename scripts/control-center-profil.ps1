# Control Center 3.0 (Clevo) guc profilini tepsi menusunden degistirir.
#   control-center-profil.ps1 durum                      -> "CURRENT <profil>"
#   control-center-profil.ps1 performance|entertainment|quiet -> "OK <profil>" | "ALREADY <profil>"
# Hata: "ERR <neden>", cikis kodu 1.
#
# Uygulamanin belgelenmis bir komut satiri / API'si yok; menu kendi cizdigi icin UI Automation ogeleri de
# yok. Bu yuzden Deniz'in elle yaptiginin aynisi yapilir: tepsi simgesine sag tik, satira tik.
# Satir yerleri menu yuksekligine oranla bulunur, isaretli profil onay isaretinin piksellerinden okunur.
# Fan egrisine ya da baska ayara dokunulmaz. Oturum kilitliyken calismaz.
# (Dosya bilerek ASCII: Windows PowerShell 5.1 BOM'suz UTF-8'i yanlis okur.)
param([Parameter(Mandatory = $true)][ValidateSet('durum', 'performance', 'entertainment', 'quiet')][string]$Profil)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Drawing
Add-Type @'
using System; using System.Runtime.InteropServices;
public static class JarvisInput {
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT p);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, UIntPtr e);
  [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte sc, uint f, UIntPtr e);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  public struct POINT { public int X; public int Y; }
}
'@
[void][JarvisInput]::SetProcessDPIAware()

$TrayIconName = 'Control Center 3.0'
# Satirin menu yuksekligine orani (menu: Open / Performance / Entertainment / Quiet / OSD / Language)
$ROWS = [ordered]@{ performance = 0.257; entertainment = 0.406; quiet = 0.550 }
$AE = [Windows.Automation.AutomationElement]
$root = $AE::RootElement

function Find-One($parent, $scope, [hashtable]$props) {
  $conds = foreach ($k in $props.Keys) { New-Object Windows.Automation.PropertyCondition($AE::"${k}Property", $props[$k]) }
  $cond = if (@($conds).Count -gt 1) { New-Object Windows.Automation.AndCondition($conds) } else { @($conds)[0] }
  $parent.FindFirst($scope, $cond)
}
function Press-Esc { [JarvisInput]::keybd_event(0x1B, 0, 0, [UIntPtr]::Zero); [JarvisInput]::keybd_event(0x1B, 0, 2, [UIntPtr]::Zero) }
function Click-At([int]$x, [int]$y, [switch]$Right) {
  [void][JarvisInput]::SetCursorPos($x, $y); Start-Sleep -Milliseconds 150
  if ($Right) { [JarvisInput]::mouse_event(0x0008, 0, 0, 0, [UIntPtr]::Zero); [JarvisInput]::mouse_event(0x0010, 0, 0, 0, [UIntPtr]::Zero) }
  else { [JarvisInput]::mouse_event(0x0002, 0, 0, 0, [UIntPtr]::Zero); [JarvisInput]::mouse_event(0x0004, 0, 0, 0, [UIntPtr]::Zero) }
}
function Fail($msg) { Write-Output "ERR $msg"; exit 1 }

$fn = Get-Process FnKey -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $fn) { Fail 'FnKey calismiyor (Control Center tepsi uygulamasi)' }

$old = New-Object JarvisInput+POINT
[void][JarvisInput]::GetCursorPos([ref]$old)
$overflowOpened = $false
try {
  $tray = Find-One $root 'Children' @{ ClassName = 'Shell_TrayWnd' }
  if (-not $tray) { Fail 'gorev cubugu bulunamadi (oturum kilitli olabilir)' }
  $icon = Find-One $tray 'Descendants' @{ Name = $TrayIconName }
  if (-not $icon) {
    # Gizli simgeler paneli: tepsideki "ok" dugmesi
    $chevron = Find-One $tray 'Descendants' @{ ClassName = 'SystemTray.NormalButton'; AutomationId = 'SystemTrayIcon' }
    if (-not $chevron) { Fail 'gizli simgeler dugmesi bulunamadi' }
    # Dugme paneli acip kapatir (toggle): panel zaten aciksa ilk basis kapatir, o yuzden iki tur.
    for ($try = 0; $try -lt 2 -and -not $icon; $try++) {
      $chevron.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
      $overflowOpened = $true
      for ($i = 0; $i -lt 8 -and -not $icon; $i++) {
        Start-Sleep -Milliseconds 200
        $ovf = Find-One $root 'Children' @{ ClassName = 'TopLevelWindowForOverflowXamlIsland' }
        if ($ovf) {
          $cand = Find-One $ovf 'Descendants' @{ Name = $TrayIconName }
          if ($cand -and $cand.Current.BoundingRectangle.Width -gt 0) { $icon = $cand }
        }
      }
    }
  }
  if (-not $icon) { Fail 'tepside Control Center simgesi yok' }

  $r = $icon.Current.BoundingRectangle
  Click-At ([int]($r.X + $r.Width / 2)) ([int]($r.Y + $r.Height / 2)) -Right

  # Menu: FnKey'in WinForms acilir penceresi
  $menu = $null
  for ($i = 0; $i -lt 20 -and -not $menu; $i++) {
    Start-Sleep -Milliseconds 150
    foreach ($w in $root.FindAll('Children', (New-Object Windows.Automation.PropertyCondition($AE::ProcessIdProperty, $fn.Id)))) {
      $b = $w.Current.BoundingRectangle
      if ($w.Current.ClassName -like 'WindowsForms10.Window*' -and $b.Height -gt 120 -and $b.Width -gt 100) { $menu = $w; break }
    }
  }
  if (-not $menu) { Fail 'menu acilmadi' }
  Start-Sleep -Milliseconds 250
  $m = $menu.Current.BoundingRectangle
  $mw = [int]$m.Width; $mh = [int]$m.Height

  # Isaretli satir: onay isareti sutununda arka plandan belirgin farkli pikseller
  $bmp = New-Object Drawing.Bitmap $mw, $mh
  $g = [Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen([int]$m.X, [int]$m.Y, 0, 0, $bmp.Size); $g.Dispose()
  $bg = $bmp.GetPixel([int]($mw * 0.09), [int]($mh * 0.08))  # "Open" satirinin onay sutunu: hep bos
  $current = $null; $best = 0
  foreach ($name in $ROWS.Keys) {
    $cy = [int]($mh * $ROWS[$name]); $n = 0
    for ($y = $cy - [int]($mh * 0.045); $y -le $cy + [int]($mh * 0.045); $y++) {
      for ($x = [int]($mw * 0.04); $x -le [int]($mw * 0.15); $x++) {
        $p = $bmp.GetPixel($x, $y)
        if ([Math]::Abs($p.R - $bg.R) + [Math]::Abs($p.G - $bg.G) + [Math]::Abs($p.B - $bg.B) -gt 200) { $n++ }
      }
    }
    if ($n -gt $best) { $best = $n; $current = $name }
  }
  $bmp.Dispose()
  if ($best -lt 8) { $current = $null }

  if ($Profil -eq 'durum') {
    Press-Esc
    if ($current) { Write-Output "CURRENT $current" } else { Fail 'isaretli profil okunamadi' }
  }
  elseif ($current -eq $Profil) {
    Press-Esc
    Write-Output "ALREADY $Profil"
  }
  else {
    Click-At ([int]($m.X + $mw * 0.45)) ([int]($m.Y + $mh * $ROWS[$Profil]))
    Write-Output "OK $Profil"
  }
}
catch { Press-Esc; Fail $_.Exception.Message }
finally {
  Start-Sleep -Milliseconds 250
  [void][JarvisInput]::SetCursorPos($old.X, $old.Y)
  if ($overflowOpened) {
    $ovf = Find-One $root 'Children' @{ ClassName = 'TopLevelWindowForOverflowXamlIsland' }
    if ($ovf -and -not $ovf.Current.IsOffscreen) { Press-Esc }
  }
}
