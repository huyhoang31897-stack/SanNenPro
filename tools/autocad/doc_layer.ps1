# Liệt kê đối tượng theo layer trong một bản vẽ DWG (qua ObjectDBX của AutoCAD, không mở file lên màn hình; AutoCAD chưa mở thì tự khởi động ẩn).
#   powershell -ExecutionPolicy Bypass -File doc_layer.ps1 -File "C:\Temp\ban_ve.dwg" [-Block "TEN BLOCK"]
# Không có -Block: đọc Model Space. Có -Block: đọc bên trong định nghĩa block (bản vẽ khảo sát hay gom hết điểm vào 1 block).
# Mỗi dòng: layer | loại đối tượng | số lượng | 3 mẫu đầu (chữ, tọa độ).
param([Parameter(Mandatory)][string]$File, [string]$Block, [string]$DbxVersion = "24")
$moi = $false
try { $a = [Runtime.InteropServices.Marshal]::GetActiveObject("AutoCAD.Application") }
catch {   # AutoCAD chưa mở: tự khởi động một phiên chạy ẩn, xong việc thì đóng
  try { $a = New-Object -ComObject AutoCAD.Application; $a.Visible = $false; $moi = $true }
  catch { throw "Không mở được AutoCAD. Cài AutoCAD hoặc mở AutoCAD rồi chạy lại." }
}
for ($r = 0; $r -lt 60; $r++) { try { $x = $a.GetInterfaceObject("ObjectDBX.AxDbDocument.$DbxVersion"); break } catch { Start-Sleep -Milliseconds 500 } }
if (-not $x) { throw "Không tạo được ObjectDBX.AxDbDocument.$DbxVersion (kiểm tra -DbxVersion theo bản AutoCAD)" }
$x.Open($File)
foreach ($e in $x.ModelSpace) { if ($e.ObjectName -eq 'AcDbBlockReference') { $p = $e.InsertionPoint; "BLOCK {0} @{1:F2},{2:F2}" -f $e.EffectiveName, $p[0], $p[1] } }
$src = if ($Block) { $x.Blocks.Item($Block) } else { $x.ModelSpace }
$h = @{}
foreach ($e in $src) {
  $k = "{0} | {1}" -f $e.Layer, $e.ObjectName
  if (-not $h.ContainsKey($k)) { $h[$k] = @(0, '') }
  $h[$k][0]++
  if ($h[$k][0] -le 3) {
    try {
      if ($e.ObjectName -in 'AcDbText', 'AcDbMText') { $p = $e.InsertionPoint; $h[$k][1] += ("[{0} @{1:F2},{2:F2},{3:F3}]" -f $e.TextString, $p[0], $p[1], $p[2]) }
      elseif ($e.ObjectName -eq 'AcDbPoint') { $p = $e.Coordinates; $h[$k][1] += ("[{0:F2},{1:F2},{2:F3}]" -f $p[0], $p[1], $p[2]) }
      elseif ($e.ObjectName -eq 'AcDbPolyline') { $h[$k][1] += ("[kín={0} đỉnh={1} S={2:F1}]" -f $e.Closed, ($e.Coordinates.Count / 2), $e.Area) }
    } catch {}
  }
}
$h.GetEnumerator() | Sort-Object Name | ForEach-Object { "{0} | {1} | {2}" -f $_.Name, $_.Value[0], $_.Value[1] }
if ($moi) { $a.Quit() }
