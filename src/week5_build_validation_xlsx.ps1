$ErrorActionPreference = 'Stop'
# Builds reports/week5/calculation_validation.xlsx with Microsoft Excel (COM). Usage: powershell -File src\week5_build_validation_xlsx.ps1
$root = Split-Path -Parent $PSScriptRoot
$out  = Join-Path $root 'reports\week5\calculation_validation.xlsx'
$png  = Join-Path $root 'reports\week5\figures\excel_validation.png'

# Dashboard values: computeOffer output recorded in reports/week5/calculation_validation.csv (start 2026-11-27)
$tests = @(
  @{n='TEST1'; p=10000000; r=14; m=12; q=12.9; mfNet=1260000.0000000002; mfReal=-0.26572187776793266; actNet=1260000.0000000002; actReal=-0.26572187776793266},
  @{n='TEST2'; p=5000000;  r=12; m=6;  q=12.9; mfNet=270000;             mfReal=-1.6017714791851545;  actNet=267780.82191780827; actReal=-1.684624312612737},
  @{n='TEST3'; p=20000000; r=13; m=24; q=12.9; mfNet=4680000;            mfReal=-1.607127886633719;   actNet=4686410.95890411;   actReal=-1.5943492865385878}
)

$xl = New-Object -ComObject Excel.Application
Start-Sleep -Seconds 4; $xl.DisplayAlerts = $false
$wb = $xl.Workbooks.Add(-4167); Start-Sleep -Seconds 2
$ws = $wb.Worksheets.Item(1); $ws.Name = 'Shalgalt'
$ws.Cells.Font.Name = 'Calibri'; $ws.Cells.Font.Size = 10

function Set-Hdr($row, $labels) { for ($i=0; $i -lt $labels.Count; $i++) { $c=$ws.Cells.Item($row, $i+1); $c.Value2=$labels[$i]; $c.Font.Bold=$true; $c.WrapText=$true; $c.Interior.Color=0xEDE3D9 } }

$ws.Cells.Item(1,1).Value2 = 'Тооцооны баталгаажуулалт: Excel томьёо ба dashboard (computeOffer)'
$ws.Cells.Item(1,1).Font.Bold = $true; $ws.Cells.Item(1,1).Font.Size = 13
$ws.Cells.Item(2,1).Value2 = 'Шар нүд = оролт (өөрчилж болно). Бусад тоог Excel-ийн томьёо бодно. Dashboard-ийн утга нь computeOffer-ийн 2026-11-27-ны гаралт (reports/week5/calculation_validation.csv). Татвар 10%.'

# Inputs
$ws.Cells.Item(4,1).Value2 = '1. Оролт'; $ws.Cells.Item(4,1).Font.Bold = $true
Set-Hdr 5 @('Тест','Үндсэн дүн (₮)','Жилийн хүү (%)','Хугацаа (сар)','Инфляц (%)','Эхлэх огноо','Дуусах огноо','Хоног (ACT)')
for ($i=0; $i -lt 3; $i++) {
  $r = 6+$i; $t = $tests[$i]
  $ws.Cells.Item($r,1).Value2 = $t.n
  $ws.Cells.Item($r,2).Value2 = [double]$t.p; $ws.Cells.Item($r,3).Value2 = [double]$t.r; $ws.Cells.Item($r,4).Value2 = [double]$t.m; $ws.Cells.Item($r,5).Value2 = [double]$t.q
  $ws.Cells.Item($r,6).Formula = '=DATE(2026,11,27)'
  $ws.Cells.Item($r,7).Formula = "=EDATE(F$r,D$r)"
  $ws.Cells.Item($r,8).Formula = "=G$r-F$r"
  $ws.Range("B${r}:F${r}").Interior.Color = 0x99FFFF
}
$ws.Range('F6:G8').NumberFormat = 'yyyy-mm-dd'; $ws.Range('H6:H8').NumberFormat = '0'; $ws.Range('B6:B8').NumberFormat = '#,##0'

function Block($top, $title, $interest, $netKey, $realKey, $method) {
  $ws.Cells.Item($top,1).Value2 = $title; $ws.Cells.Item($top,1).Font.Bold = $true
  $hdr = @('Тест','Нийт хүү (₮)','Татвар (₮)','Цэвэр орлого (₮)','Эцсийн дүн (₮)','Жилчилсэн бодит өгөөж (%)','Dashboard цэвэр орлого (₮)','Зөрүү (₮)','PASS / FAIL (|зөрүү| < 0.5 ₮)','Dashboard бодит өгөөж (%)','Зөрүү (п.п.)','PASS / FAIL (< 0.0001)')
  if ($method -eq 'act') { $hdr += @('months/12-оос зөрүү (₮)','Ангилал') }
  Set-Hdr ($top+1) $hdr
  for ($i=0; $i -lt 3; $i++) {
    $r = $top+2+$i; $in = 6+$i; $t = $tests[$i]
    $ws.Cells.Item($r,1).Formula = "=A$in"
    $ws.Cells.Item($r,2).Formula = ($interest -replace '#', "$in")
    $ws.Cells.Item($r,3).Formula = "=B$r*0.1"
    $ws.Cells.Item($r,4).Formula = "=B$r-C$r"
    $ws.Cells.Item($r,5).Formula = "=B$in+D$r"
    $ws.Cells.Item($r,6).Formula = "=((E$r/B$in)^(12/D$in)/(1+E$in/100)-1)*100"
    $ws.Cells.Item($r,7).Value2 = [double]$t[$netKey]
    $ws.Cells.Item($r,8).Formula = "=G$r-D$r"
    $ws.Cells.Item($r,9).Formula = "=IF(ABS(H$r)<0.5,""PASS"",""FAIL"")"
    $ws.Cells.Item($r,10).Value2 = [double]$t[$realKey]
    $ws.Cells.Item($r,11).Formula = "=J$r-F$r"
    $ws.Cells.Item($r,12).Formula = "=IF(ABS(K$r)<0.0001,""PASS"",""FAIL"")"
    if ($method -eq 'act') {
      $mf = 12+$i
      $ws.Cells.Item($r,13).Formula = "=D$r-D$mf"
      $ws.Cells.Item($r,14).Formula = "=IF(ABS(M$r)<0.5,""Ижил"",""Арга зүйн ялгаа: ""&H$in&"" хоног"")"
    }
  }
  $last = $top+4
  $ws.Range("B$($top+2):E$last").NumberFormat = '#,##0.00'
  $ws.Range("G$($top+2):H$last").NumberFormat = '#,##0.00'
  $ws.Range("F$($top+2):F$last").NumberFormat = '0.0000'
  $ws.Range("J$($top+2):K$last").NumberFormat = '0.0000'
  if ($method -eq 'act') { $ws.Range("M$($top+2):M$last").NumberFormat = '#,##0.00' }
}
Block 10 '2. months/12 (багшийн томьёо) ↔ dashboard month_fraction' '=B#*C#/100*D#/12' 'mfNet' 'mfReal' 'mf'
Block 16 '3. ACT/365 (dashboard-д харагдах «Жишээ тооцоо») ↔ dashboard ACT/365' '=B#*C#/100*H#/365' 'actNet' 'actReal' 'act'

$ws.Cells.Item(22,1).Value2 = 'Тайлбар: Жилчилсэн бодит өгөөж = ((Эцсийн/Үндсэн)^(12/сар) / (1+инфляц) − 1) × 100 (Фишер). ACT/365 блок нь хоногийг EDATE-ээр бие даан тоолно; months/12-оос зөрөх нь арга зүйн ялгаа, тооцооны алдаа биш.'
$ws.Columns.Item(1).ColumnWidth = 9
for ($c=2; $c -le 12; $c++) { $ws.Columns.Item($c).ColumnWidth = 15 }
$ws.Columns.Item(13).ColumnWidth = 15; $ws.Columns.Item(14).ColumnWidth = 26
$ws.Rows.Item(5).RowHeight = 30; $ws.Rows.Item(11).RowHeight = 42; $ws.Rows.Item(17).RowHeight = 42
$ws.Range('A1:N22').VerticalAlignment = -4108
foreach ($rg in @('A5:H8','A11:L14','A17:N20')) { $ws.Range($rg).Borders.LineStyle = 1; $ws.Range($rg).Borders.Color = 0xBFBFBF }

$xl.CalculateFull()
$res = @()
foreach ($r in 12,13,14,18,19,20) {
  $row = [ordered]@{ row=$r; test=$ws.Cells.Item($r,1).Text; net=$ws.Cells.Item($r,4).Value2; diff=$ws.Cells.Item($r,8).Value2; pf=$ws.Cells.Item($r,9).Text; real=$ws.Cells.Item($r,6).Value2; rdiff=$ws.Cells.Item($r,11).Value2; rpf=$ws.Cells.Item($r,12).Text }
  if ($r -ge 18) { $row.vsMonths = $ws.Cells.Item($r,13).Value2; $row.cls = $ws.Cells.Item($r,14).Text }
  $res += New-Object PSObject -Property $row
}
$days = @($ws.Cells.Item(6,8).Value2, $ws.Cells.Item(7,8).Value2, $ws.Cells.Item(8,8).Value2)

# Picture of the used range
$ws.Range('A1:N22').CopyPicture(1, -4147) | Out-Null
$co = $ws.ChartObjects().Add(0, 0, $ws.Range('A1:N22').Width + 4, $ws.Range('A1:N22').Height + 4)
$co.Activate() | Out-Null
$co.Chart.Paste() | Out-Null
$co.Chart.Export($png) | Out-Null
$co.Delete()
$ws.Range('A1').Select() | Out-Null

$wb.SaveAs($out, 51)
$wb.Close($false); $xl.Quit()
[System.Runtime.Interopservices.Marshal]::ReleaseComObject($xl) | Out-Null

# Remove the Office user name from document properties (creator / lastModifiedBy) before publishing.
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
$zip = [System.IO.Compression.ZipFile]::Open($out, 'Update')
$entry = $zip.GetEntry('docProps/core.xml')
$sr = New-Object System.IO.StreamReader($entry.Open()); $xml = $sr.ReadToEnd(); $sr.Close()
$xml = $xml -replace '<dc:creator>[^<]*</dc:creator>', '<dc:creator>Deposit Dashboard</dc:creator>' -replace '<cp:lastModifiedBy>[^<]*</cp:lastModifiedBy>', '<cp:lastModifiedBy>Deposit Dashboard</cp:lastModifiedBy>'
$entry.Delete()
$sw = New-Object System.IO.StreamWriter($zip.CreateEntry('docProps/core.xml').Open(), (New-Object System.Text.UTF8Encoding $false)); $sw.Write($xml); $sw.Close()
$zip.Dispose()
"days: " + ($days -join ', ')
$res | Format-Table -AutoSize | Out-String -Width 250
