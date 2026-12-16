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

function Get-Snap([int]$Budget) {
    $out = @{ window = $null; focus = $null; elements = @() }
    $f = $AE::FocusedElement
    if ($f -eq $null) { return $out }
    $out.focus = @{ name = [string]$f.Current.Name; type = ($f.Current.ControlType.ProgrammaticName -replace 'ControlType\.', '');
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
    $out.window = @{ title = [string]$w.Current.Name; process = $procName; rect = (Get-Rect $w) }
    # Genislik oncelikli gezinti, sure ve sayi sinirli
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $queue = New-Object System.Collections.Queue
    $queue.Enqueue($w)
    $seen = 0
    $els = New-Object System.Collections.ArrayList
    while ($queue.Count -gt 0 -and $sw.ElapsedMilliseconds -lt $Budget -and $els.Count -lt 120 -and $seen -lt 4000) {
        $node = $queue.Dequeue()
        $c = $Walker.GetFirstChild($node)
        while ($c -ne $null -and $sw.ElapsedMilliseconds -lt $Budget) {
            $seen++
            $cur = $c.Current
            if (-not $cur.IsOffscreen) {
                if ($Wanted -contains $cur.ControlType) {
                    $rect = Get-Rect $c
                    $name = [string]$cur.Name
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
    $budget = 2500
    $parts = $line.Split(' ')
    if ($parts.Count -gt 1) { $budget = [int]$parts[1] }
    try { $json = (Get-Snap $budget) | ConvertTo-Json -Depth 6 -Compress } catch { $json = '{"error":"snap"}' }
    [Console]::Out.WriteLine($json)
    [Console]::Out.Flush()
}
