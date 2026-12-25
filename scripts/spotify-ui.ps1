# Spotify masaustu uygulamasini arayuz otomasyonuyla yonetir (API/giris yok; Deniz'in istegi, 14 Kas).
#   spotify-ui.ps1 listeler        -> sol kitapliktaki listeler, her satir "LIST <ad>"
#   spotify-ui.ps1 cal "<ad>"      -> o listenin "Cal" dugmesine basar -> "OK"
#   spotify-ui.ps1 tus cal|duraklat|sonraki|onceki  -> oynatici dugmesi -> "OK" | "ALREADY"
#   spotify-ui.ps1 ses 40 | a20 (artir) | e15 (eksilt) -> uygulamanin kendi ses cubugu -> "SES <yeni>" (Windows sesine dokunmaz)
#   spotify-ui.ps1 durum           -> "PLAYING <sarki>" | "PAUSED <sarki>"
# Hata: "ERR <neden>", cikis kodu 1. Fare kullanilmaz (UIA Invoke). Spotify kapaliysa acilir.
# Dugme adlari Spotify'in dilinden gelir (Turkce + Ingilizce desteklenir).
# Dosya bilerek ASCII: PS 5.1 BOM'suz UTF-8'i yanlis okur; Turkce harfler [char] ile yazilir.
param([Parameter(Mandatory = $true)][ValidateSet('listeler', 'cal', 'tus', 'durum', 'ses')][string]$Komut, [string]$Deger = '')

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$AE = [Windows.Automation.AutomationElement]
$chCbig = [char]0x00C7; $chCsmall = [char]0x00E7; $chObig = [char]0x00D6; $chSbig = [char]0x015E
$PLAY_PREFIX = @("${chCbig}al: ", 'Play ')            # "Cal: <liste>"
$BTN = @{
  cal      = @("${chCbig}al", 'Play')
  duraklat = @('Duraklat', 'Pause')
  sonraki  = @('Sonraki', 'Next')
  onceki   = @("${chObig}nceki", 'Previous')
}
$NOW = @("${chSbig}u anda ${chCsmall}alan: ", 'Now playing: ')

function Fail($m) { Write-Output "ERR $m"; exit 1 }

function Get-Window {
  for ($i = 0; $i -lt 30; $i++) {
    foreach ($p in Get-Process Spotify -ErrorAction SilentlyContinue) {
      if ($p.MainWindowHandle -ne 0) { return $AE::FromHandle($p.MainWindowHandle) }
    }
    if ($i -eq 0) { Start-Process 'spotify:' }
    Start-Sleep -Milliseconds 500
  }
  return $null
}

function Buttons($win) {
  $cond = New-Object Windows.Automation.PropertyCondition($AE::ControlTypeProperty, [Windows.Automation.ControlType]::Button)
  $win.FindAll('Descendants', $cond)
}

function Invoke-El($el) {
  $el.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
}

if ($Komut -eq 'ses' -and -not (Get-Process Spotify -ErrorAction SilentlyContinue)) { Fail 'kapali' }  # ses icin Spotify acilmaz
$win = Get-Window
if (-not $win) { Fail 'Spotify penceresi yok' }
# Kucultulmusse arayuz agaci bos gelebilir: geri yukle (one getirmeden)
try {
  $wp = $win.GetCurrentPattern([Windows.Automation.WindowPattern]::Pattern)
  if ($wp.Current.WindowVisualState -eq 'Minimized') { $wp.SetWindowVisualState('Normal'); Start-Sleep -Milliseconds 800 }
} catch {}

if ($Komut -eq 'ses') {
  # Sag alttaki cubuk: 0-1 araligindaki tek kaydirici (adi dile gore degisir)
  $sc = New-Object Windows.Automation.PropertyCondition($AE::ControlTypeProperty, [Windows.Automation.ControlType]::Slider)
  for ($i = 0; $i -lt 12; $i++) {
    foreach ($s in $win.FindAll('Descendants', $sc)) {
      try { $rv = $s.GetCurrentPattern([Windows.Automation.RangeValuePattern]::Pattern) } catch { continue }
      if ($rv.Current.Maximum -ne 1 -or $rv.Current.Minimum -ne 0) { continue }
      $once = [math]::Round($rv.Current.Value * 100)
      $v = [int]($Deger -replace '^[ae]', '')
      if ($Deger[0] -eq 'e') { $v = -$v }
      if ($Deger -match '^[ae]') {
        # Cubuk 10'ar ilerler: ara deger yuvarlanip yerinde kalmasin, en az bir adim oynasin
        $eski = $once
        $y = [math]::Round(($eski + $v) / 10) * 10
        if ($y -eq $eski) { $y = $eski + 10 * [math]::Sign($v) }
        $v = $y
      }
      $v = [math]::Max(0, [math]::Min(100, $v))
      $rv.SetValue($v / 100)
      for ($k = 0; $k -lt 8; $k++) { Start-Sleep -Milliseconds 40; $o = [math]::Round($rv.Current.Value * 100); if ([math]::Abs($o - $v) -le 5) { break } }
      Write-Output "SES $o $once"; exit 0
    }
    Start-Sleep -Milliseconds 300
  }
  Fail 'ses cubugu bulunamadi'
}

# Chromium agaci ilk sorguda kurulur: bos gelirse biraz bekleyip tekrar dene
$btns = $null
for ($i = 0; $i -lt 10; $i++) {
  $btns = Buttons $win
  if ($btns.Count -gt 20) { break }
  Start-Sleep -Milliseconds 700
}
if (-not $btns -or $btns.Count -le 20) { Fail 'Spotify arayuzu okunamadi' }

switch ($Komut) {
  'listeler' {
    # Kitaplikta filtre yazili kaldiysa temizle (yoksa liste eksik gelir)
    $editCond = New-Object Windows.Automation.PropertyCondition($AE::ControlTypeProperty, [Windows.Automation.ControlType]::Edit)
    $box = $win.FindAll('Descendants', $editCond) | Where-Object { $_.Current.Name -ne 'Address and search bar' } | Select-Object -First 1
    if ($box) {
      $vp = $box.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern)
      if ($vp.Current.Value) { $vp.SetValue(''); Start-Sleep -Milliseconds 800; $btns = Buttons $win }
    }
    $seen = @{}
    foreach ($b in $btns) {
      $n = $b.Current.Name
      foreach ($p in $PLAY_PREFIX) {
        if ($n.StartsWith($p)) { $name = $n.Substring($p.Length); if (-not $seen[$name]) { $seen[$name] = 1; Write-Output "LIST $name" } }
      }
    }
  }
  'cal' {
    if (-not $Deger) { Fail 'liste adi bos' }
    function Try-Play($list) {
      foreach ($b in $list) {
        foreach ($p in $PLAY_PREFIX) {
          if ($b.Current.Name -eq ($p + $Deger)) { Invoke-El $b; return $true }
        }
      }
      return $false
    }
    if (Try-Play $btns) { Write-Output 'OK'; exit 0 }
    # Kitaplik sanal liste: ekranda olmayan satirlar agacta yok. Kitapligin kendi filtre kutusunu kullan
    # (deger klavyesiz, ValuePattern ile yazilir), sonra filtreyi temizle.
    $editCond = New-Object Windows.Automation.PropertyCondition($AE::ControlTypeProperty, [Windows.Automation.ControlType]::Edit)
    $findBox = { $win.FindAll('Descendants', $editCond) | Where-Object { $_.Current.Name -ne 'Address and search bar' } | Select-Object -First 1 }
    $box = & $findBox
    if (-not $box) {
      $sb = $btns | Where-Object { $_.Current.Name -like 'Kitapl*da ara' -or $_.Current.Name -eq 'Search in Your Library' } | Select-Object -First 1
      if (-not $sb) { Fail "liste bulunamadi: $Deger" }
      Invoke-El $sb
      for ($i = 0; $i -lt 10 -and -not $box; $i++) { Start-Sleep -Milliseconds 200; $box = & $findBox }
    }
    if (-not $box) { Fail "liste bulunamadi: $Deger" }
    $val = $box.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern)
    $val.SetValue($Deger)
    $ok = $false
    for ($i = 0; $i -lt 8 -and -not $ok; $i++) { Start-Sleep -Milliseconds 400; $ok = Try-Play (Buttons $win) }
    try { $val.SetValue('') } catch {}
    if ($ok) { Write-Output 'OK'; exit 0 }
    Fail "liste bulunamadi: $Deger"
  }
  'tus' {
    $want = $BTN[$Deger]
    if (-not $want) { Fail "bilinmeyen tus: $Deger" }
    # Cal/Duraklat ayni dugme: istenen durumdaysa dokunma
    if ($Deger -in 'cal', 'duraklat') {
      $other = if ($Deger -eq 'cal') { $BTN['duraklat'] } else { $BTN['cal'] }
      $hasOther = $btns | Where-Object { $_.Current.Name -in $other } | Select-Object -First 1
      $hasWant = $btns | Where-Object { $_.Current.Name -in $want } | Select-Object -First 1
      if ($hasOther -and -not $hasWant) { Write-Output 'ALREADY'; exit 0 }
    }
    $b = $btns | Where-Object { $_.Current.Name -in $want } | Select-Object -First 1
    if (-not $b) { Fail "dugme yok: $Deger" }
    Invoke-El $b
    Write-Output 'OK'
  }
  'durum' {
    $groups = $win.FindAll('Descendants', (New-Object Windows.Automation.PropertyCondition($AE::ControlTypeProperty, [Windows.Automation.ControlType]::Group)))
    $song = ''
    foreach ($g in $groups) { foreach ($p in $NOW) { if ($g.Current.Name.StartsWith($p)) { $song = $g.Current.Name.Substring($p.Length) } } }
    $playing = $btns | Where-Object { $_.Current.Name -in $BTN['duraklat'] } | Select-Object -First 1
    Write-Output ($(if ($playing) { 'PLAYING ' } else { 'PAUSED ' }) + $song)
  }
}
