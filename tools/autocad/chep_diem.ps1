# Chép điểm đo cao độ từ bản vẽ khảo sát mới sang bản vẽ san nền đã làm, lưu thành file mới.
#   powershell -ExecutionPolicy Bypass -File chep_diem.ps1 -Nguon khao_sat.dwg -Block "TEN BLOCK" -Dich san_nen_cu.dwg -Ra san_nen_moi.dwg
# - Nguồn: đối tượng POINT có cao độ Z (thường nằm trong 1 block) và chữ số hiệu điểm (layer POINTNUMBER).
# - Đích: chữ cao độ cũ ở -LayerDiem được chuyển sang -LayerCu và đóng băng (không xóa); điểm mới ghi thành TEXT
#   giá trị mét (3 số lẻ) tại đúng X, Y trên -LayerDiem; số hiệu điểm ghi lên -LayerSoHieu (màu 8).
# - -BoQua "x,y;x,y": bỏ các điểm mốc nằm xa khu đất (sai số 1 m).
# - Không ghi đè file đích; mở file kết quả trong AutoCAD để kiểm tra trước khi tính.
param([Parameter(Mandatory)][string]$Nguon, [string]$Block, [Parameter(Mandatory)][string]$Dich, [Parameter(Mandatory)][string]$Ra,
      [string]$LayerDiem = "CAO DO TU NHIEN", [string]$LayerCu = "CAO DO TU NHIEN CU", [string]$LayerSoHieu = "SO HIEU DIEM",
      [string]$LayerNguonSoHieu = "POINTNUMBER", [string]$BoQua = "", [double]$CaoChu = 0.5, [string]$DbxVersion = "24")
$moi = $false
try { $a = [Runtime.InteropServices.Marshal]::GetActiveObject("AutoCAD.Application") }
catch {   # AutoCAD chưa mở: tự khởi động một phiên chạy ẩn, xong việc thì đóng
  try { $a = New-Object -ComObject AutoCAD.Application; $a.Visible = $false; $moi = $true }
  catch { throw "Không mở được AutoCAD. Cài AutoCAD hoặc mở AutoCAD rồi chạy lại." }
}
function Mo($f) {
  for ($r = 0; $r -lt 60; $r++) { try { $x = $a.GetInterfaceObject("ObjectDBX.AxDbDocument.$DbxVersion"); break } catch { Start-Sleep -Milliseconds 500 } }
  if (-not $x) { throw "Không tạo được ObjectDBX.AxDbDocument.$DbxVersion (kiểm tra -DbxVersion theo bản AutoCAD)" }
  $x.Open($f); $x
}
$skip = @(); foreach ($s in ($BoQua -split ';' | Where-Object { $_ })) { $v = $s -split ','; $skip += ,@([double]$v[0], [double]$v[1]) }
$n = Mo $Nguon
$src = if ($Block) { $n.Blocks.Item($Block) } else { $n.ModelSpace }
$pts = @(); $nums = @()
foreach ($e in $src) {
  if ($e.ObjectName -eq 'AcDbPoint') { $pts += ,@($e.Coordinates[0], $e.Coordinates[1], $e.Coordinates[2]) }
  elseif ($e.ObjectName -eq 'AcDbText' -and $e.Layer -eq $LayerNguonSoHieu) { $p = $e.InsertionPoint; $nums += ,@($p[0], $p[1], $e.TextString) }
}
$d = Mo $Dich
$cu = $d.Layers.Add($LayerCu); $sh = $d.Layers.Add($LayerSoHieu); $sh.color = 8
$moved = 0
foreach ($e in @($d.ModelSpace)) { if ($e.ObjectName -eq 'AcDbText' -and $e.Layer -eq $LayerDiem) { $e.Layer = $LayerCu; $moved++ } }
if ($moved) { $cu.Freeze = $true }
function Bo($x, $y) { foreach ($q in $skip) { if ([Math]::Abs($x - $q[0]) -lt 1 -and [Math]::Abs($y - $q[1]) -lt 1) { return $true } }; $false }
$added = 0; $sk = 0
foreach ($q in $pts) {
  if (Bo $q[0] $q[1]) { $sk++; continue }
  $t = $d.ModelSpace.AddText(('{0:0.000}' -f $q[2]).Replace(',', '.'), [double[]]@($q[0], $q[1], 0), $CaoChu); $t.Layer = $LayerDiem; $added++
}
foreach ($s in $nums) { if (Bo $s[0] $s[1]) { continue }; $t = $d.ModelSpace.AddText($s[2], [double[]]@($s[0], $s[1], 0), $CaoChu * 0.7); $t.Layer = $LayerSoHieu }
$d.SaveAs($Ra)
"Đã chuyển $moved chữ cao độ cũ sang [$LayerCu], thêm $added điểm mới vào [$LayerDiem], bỏ $sk điểm. Lưu: $Ra"
if ($moi) { $a.Quit() }
