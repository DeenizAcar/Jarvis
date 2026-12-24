# Windows OCR. Reads PNG bytes from stdin, prints one JSON line per text line, nothing touches the disk.
# Based on Open Ultron's ocr.ps1 (Apache 2.0, see android/UCUNCU-TARAF.md). Keep this file ASCII.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding $false
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Globalization, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Wait-Op($op, $type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $null = $t.Wait(20000); $t.Result }
$in = [Console]::OpenStandardInput()
$mem = New-Object IO.MemoryStream
$in.CopyTo($mem)
$mem.Position = 0
$ras = [System.IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream($mem)
$decoder = Wait-Op ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($ras)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Wait-Op ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$tr = New-Object Windows.Globalization.Language 'tr'
$engine = if ([Windows.Media.Ocr.OcrEngine]::IsLanguageSupported($tr)) { [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($tr) } else { [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
$result = Wait-Op ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
foreach ($line in $result.Lines) {
    $w = foreach ($x in $line.Words) { $r = $x.BoundingRect; , @($x.Text, [int]$r.X, [int]$r.Y, [int]$r.Width, [int]$r.Height) }
    ConvertTo-Json -Compress -Depth 4 -InputObject @{ w = @($w) }
}
