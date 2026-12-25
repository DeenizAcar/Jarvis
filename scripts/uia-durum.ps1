# Jarvis bilgisayar ajani: one gelen pencerenin UI Automation ozeti (odak + tiklanabilir ogeler).
# Kalici surec: stdin'den her satirda bir istek ("snap" ya da "snap <sure_ms>"), stdout'a tek satir JSON.
# ASCII kalmali (PS 5.1 BOM'suz UTF-8'i yanlis okur). Sifre alanlarinin DEGERI okunmaz (sadece IsPassword).
$ErrorActionPreference = 'SilentlyContinue'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$AE = [System.Windows.Automation.AutomationElement]
$CT = [System.Windows.Automation.ControlType]
$Walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
$Wanted = @($CT::Button, $CT::Edit, $CT::Hyperlink, $CT::MenuItem, $CT::ListItem, $CT::TabItem, $CT::CheckBox,
            $CT::ComboBox, $CT::RadioButton, $CT::TreeItem, $CT::SplitButton, $CT::DataItem, $CT::Document)

function Get-Rect($el) {
    $r = $el.Current.BoundingRectangle
    if ($r.IsEmpty -or $r.Width -lt 2 -or $r.Height -lt 2) { return $null }
    return @([int]$r.Left, [int]$r.Top, [int]$r.Right, [int]$r.Bottom)
}

# Adsiz simge dugmeleri: yardim metni ya da kimlik ad yerine gecer ("(adsiz: sendButton)"). Yoksa model onu
# goremez, koordinatla tiklar ve guvenlik kapisi neye basildigini bilemez.
function Get-Label($info) {
    $n = [string]$info.Name
    if ($n.Trim().Length -gt 0) { return $n }
    $h = [string]$info.HelpText
    if ($h.Trim().Length -gt 0) { return $h }
    $t = $info.ControlType
    if ($t -eq $CT::Button -or $t -eq $CT::SplitButton -or $t -eq $CT::MenuItem -or $t -eq $CT::Hyperlink) {
        $id = [string]$info.AutomationId
        if ($id.Length -gt 40) { $id = $id.Substring(0, 40) }
        return ('(ads' + [char]0x131 + 'z: ' + $id + ')')
    }
    return ''
}

$Browsers = @('chrome', 'msedge', 'firefox', 'opera', 'brave', 'vivaldi', 'arc', 'chromium')
# Sayfa belgesinin degeri = tam adres (Chromium ve Firefox). Kimlik bilgisi tasiyabilen ?... kismi atilir.
# Chrome sayfa agacini ILK sorudan bir sure sonra kurar: o ana kadar sifre alani da gorunmez. Bu yuzden en cok 1,5 sn
# beklenir; yine okunamazsa page = $false doner ve Python tarafi hicbir sey gondermez. Adres cubugu sadece adres icin yedek.
function Get-Page($win) {
    $res = @{ url = ''; page = $false }
    $vis = New-Object System.Windows.Automation.PropertyCondition($AE::IsOffscreenProperty, $false)
    $dc = New-Object System.Windows.Automation.AndCondition(
        (New-Object System.Windows.Automation.PropertyCondition($AE::ControlTypeProperty, $CT::Document)), $vis)
    $VP = [System.Windows.Automation.ValuePattern]::Pattern
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    while ($true) {
        try {
            $d = $win.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $dc)
            if ($d -ne $null) {
                $v = [string]$d.GetCurrentPattern($VP).Current.Value
                if ($v.Length -gt 0) { $res.url = ($v -split '[?#]')[0]; $res.page = $true; return $res }
            }
        } catch {}
        if ($sw.ElapsedMilliseconds -gt 1500) { break }
        Start-Sleep -Milliseconds 150
    }
    foreach ($id in @('OmniboxViewViews', 'urlbar-input')) {
        try {
            $or = New-Object System.Windows.Automation.OrCondition(
                (New-Object System.Windows.Automation.PropertyCondition($AE::ClassNameProperty, $id)),
                (New-Object System.Windows.Automation.PropertyCondition($AE::AutomationIdProperty, $id)))
            $e = $win.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $or)
            if ($e -ne $null) { $res.url = ([string]$e.GetCurrentPattern($VP).Current.Value -split '[?#]')[0]; break }
        } catch {}
    }
    return $res
}

$Max = 420
$Cond = $null
function Get-Fast($win) {
    if ($script:Cond -eq $null) {
        $types = @()
        foreach ($t in $Wanted) {
            $types += New-Object System.Windows.Automation.PropertyCondition($AE::ControlTypeProperty, $t)
        }
        $or = New-Object System.Windows.Automation.OrCondition(,[System.Windows.Automation.Condition[]]$types)
        $vis = New-Object System.Windows.Automation.PropertyCondition($AE::IsOffscreenProperty, $false)
        $script:Cond = New-Object System.Windows.Automation.AndCondition($or, $vis)
    }
    $cr = New-Object System.Windows.Automation.CacheRequest
    $cr.AutomationElementMode = [System.Windows.Automation.AutomationElementMode]::None
    foreach ($pr in @($AE::NameProperty, $AE::ControlTypeProperty, $AE::BoundingRectangleProperty, $AE::IsPasswordProperty,
                    $AE::HelpTextProperty, $AE::AutomationIdProperty)) {
        $cr.Add($pr)
    }
    $cr.Push()
    try { $all = $win.FindAll([System.Windows.Automation.TreeScope]::Descendants, $script:Cond) } finally { $cr.Pop() }
    $res = New-Object System.Collections.ArrayList
    # Acilan pencere/menu sayfa agacinin SONUNDA olur (25 Ara: takvimin "Kapat" dugmesi 120. ogeden sonraydi, ajan gormedi):
    # cok oge varsa bastan 60, gerisi sondan alinir.
    $n = $all.Count; $i = -1
    foreach ($e in $all) {
        $i++
        if ($n -gt $Max -and $i -ge 60 -and $i -lt ($n - $Max + 60)) { continue }
        $cc = $e.Cached
        $r = $cc.BoundingRectangle
        if ($r.IsEmpty -or $r.Width -lt 2 -or $r.Height -lt 2) { continue }
        $name = Get-Label $cc
        if ($name.Length -eq 0 -and $cc.ControlType -ne $CT::Edit) { continue }
        if ($name.Length -gt 80) { $name = $name.Substring(0, 80) }
        [void]$res.Add(@{ type = ($cc.ControlType.ProgrammaticName -replace 'ControlType\.', '');
                          name = $name; password = [bool]$cc.IsPassword;
                          rect = @([int]$r.Left, [int]$r.Top, [int]$r.Right, [int]$r.Bottom) })
    }
    return ,$res
}

function Get-Snap([int]$Budget) {
    $out = @{ window = $null; focus = $null; elements = @() }
    $f = $AE::FocusedElement
    if ($f -eq $null) { return $out }
    $out.focus = @{ name = (Get-Label $f.Current); type = ($f.Current.ControlType.ProgrammaticName -replace 'ControlType\.', '');
                    password = [bool]$f.Current.IsPassword; rect = (Get-Rect $f) }
    # Odaktan yukari: masaustunun dogrudan cocugu = ust duzey pencere
    $root = $AE::RootElement
    $w = $f
    for ($i = 0; $i -lt 60; $i++) {
        $p = $Walker.GetParent($w)
        if ($p -eq $null -or [System.Windows.Automation.Automation]::Compare($p, $root)) { break }
        $w = $p
    }
    $procName = ''
    try { $procName = (Get-Process -Id $w.Current.ProcessId).ProcessName } catch {}
    $out.window = @{ title = [string]$w.Current.Name; process = $procName; rect = (Get-Rect $w); url = ''; password = $false }
    if ($script:FocusOnly) { return $out }
    # Hassas pencere denetimi (privacy.py): tarayicida hangi adres acik, gorunen sifre alani var mi
    if ($Browsers -contains $procName) {
        $pg = Get-Page $w
        $out.window.url = $pg.url
        $out.window.page = $pg.page
    }
    try {
        $pw = New-Object System.Windows.Automation.AndCondition(
            (New-Object System.Windows.Automation.PropertyCondition($AE::IsPasswordProperty, $true)),
            (New-Object System.Windows.Automation.PropertyCondition($AE::IsOffscreenProperty, $false)))
        $out.window.password = ($w.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $pw) -ne $null)
    } catch {}
    # Hizli yol (Skydive raporu A5): tek FindAll + CacheRequest, ozellikler tek seferde gelir.
    # Hata verirse ya da bos donerse asagidaki yavas gezintiye duser.
    if (-not $script:Slow) {
        try {
            $fast = Get-Fast $w
            if ($fast.Count -gt 0) { $out.elements = $fast; return $out }
        } catch {}
    }
    # Genislik oncelikli gezinti, sure ve sayi sinirli
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $queue = New-Object System.Collections.Queue
    $queue.Enqueue($w)
    $seen = 0
    $els = New-Object System.Collections.ArrayList
    while ($queue.Count -gt 0 -and $sw.ElapsedMilliseconds -lt $Budget -and $els.Count -lt $Max -and $seen -lt 4000) {
        $node = $queue.Dequeue()
        $c = $Walker.GetFirstChild($node)
        while ($c -ne $null -and $sw.ElapsedMilliseconds -lt $Budget) {
            $seen++
            $cur = $c.Current
            if (-not $cur.IsOffscreen) {
                if ($Wanted -contains $cur.ControlType) {
                    $rect = Get-Rect $c
                    $name = Get-Label $cur
                    if ($rect -ne $null -and ($name.Length -gt 0 -or $cur.ControlType -eq $CT::Edit)) {
                        if ($name.Length -gt 80) { $name = $name.Substring(0, 80) }
                        [void]$els.Add(@{ type = ($cur.ControlType.ProgrammaticName -replace 'ControlType\.', '');
                                          name = $name; password = [bool]$cur.IsPassword; rect = $rect })
                    }
                }
                $queue.Enqueue($c)
            }
            $c = $Walker.GetNextSibling($c)
        }
    }
    $out.elements = $els
    return $out
}

while ($true) {
    $line = [Console]::In.ReadLine()
    if ($line -eq $null -or $line -eq 'quit') { break }
    $script:Slow = $line.StartsWith('slow')
    if ($script:Slow) { $line = $line.Substring(4).Trim(); if ($line -eq '') { $line = 'snap' } }
    $script:FocusOnly = $line.StartsWith('focus')
    $budget = 2500
    $parts = $line.Split(' ')
    if ($parts.Count -gt 1) { $budget = [int]$parts[1] }
    try { $json = (Get-Snap $budget) | ConvertTo-Json -Depth 6 -Compress } catch { $json = '{"error":"snap"}' }
    [Console]::Out.WriteLine($json)
    [Console]::Out.Flush()
}
