# BÀN GIAO SANNENPRO - CẬP NHẬT 08/12/2026

Tài liệu bàn giao cho người (hoặc AI) tiếp tục làm SanNenPro: thay đổi mới nhất, quy trình đầy đủ từ bản vẽ khảo sát đến báo cáo gửi đi, ca tính thực tế vừa làm và các việc còn mở.

## 1. Tình trạng

| Mục | Nội dung |
|---|---|
| Phiên bản chương trình | SanNenPro 2.4 (`sannen.py`) |
| Kiểm tra | `python test_sannen.py`, dòng cuối `TONG: 58 / 58` |
| Bản Windows tải về (exe) | Vẫn là 2.3, chưa đóng gói lại các thay đổi bên dưới |
| Repo | Public. Chỉ đưa code và tài liệu, không đưa bản vẽ, tọa độ, file kết quả của dự án |

## 2. Thay đổi ngày 08/12/2026

| Commit | Nội dung |
|---|---|
| `7b87fdf` | Thêm `baocao_a3.py` (bộ bản vẽ báo cáo A3). Bảng tính Excel, PDF tóm tắt bỏ kiểu trình bày nhiều màu (tiêu đề nền xanh đậm, bản đồ cầu vồng, ô tô màu) |
| `5cbd6d8` | Mặt bằng và 3D tô xanh (đắp) / đỏ (đào) đậm dần theo chiều dày; thêm `render3d.py` dựng ảnh 3D; bảng ký hiệu viết tắt; sửa trang PDF hiện màu đen trên điện thoại |
| `bc272b4` | Mặt bằng A3 ghi cao độ cạnh từng điểm đo; điểm ngoài ranh đánh số N1, N2... và có bảng tọa độ |
| (bản này) | `BAN_GIAO.md`, công cụ `tools/`, 3 phép kiểm tra cho báo cáo A3 |

Quy ước trình bày đang dùng (người dùng đã duyệt):

- Bảng: kẻ ô đen, dòng tiêu đề nền xám nhạt (D9D9D9), chữ đen. Không tô màu dòng, không nền xanh đậm.
- Mặt bằng, 3D: đắp xanh lá (#d8efd5 đến #155d27), đào đỏ (#f9d5d0 đến #8e1c16), đậm dần theo chiều dày ô. Đường cong cân bằng: đắp xanh, đào đỏ.
- Mặt bằng DXF/DWG: hatch đắp màu 3, đào màu 1, trong suốt 50%.
- Lời văn: chỉ ghi số liệu, nguồn và thông số. Không viết câu kiểu "đề nghị", "mang tính tham khảo", "cách đọc...".
- Mọi trang PDF phải có nền trắng. Vùng trong suốt bị trình xem trên điện thoại (Telegram, Zalo) hiện thành màu đen.

## 3. Cấu trúc file

| File | Vai trò |
|---|---|
| `sannen.py` | Tính khối lượng: đọc DWG/DXF, TIN, lưới ô, cân bằng, kiểm tra số liệu; xuất Excel, DXF/DWG mặt bằng, PDF tóm tắt A4, JSON, 3D (với `--3d`) |
| `baocao_a3.py` | Bộ bản vẽ báo cáo A3 từ thư mục kết quả, dùng khung tên PDF của dự án |
| `render3d.py` | Ảnh 3D khối đắp, đào, nền đất (PyVista, dựng ngoài màn hình). Không có `pyvista` thì báo cáo bỏ trang 3D |
| `sannen3d.py`, `sannen3d_view.html` | Mô hình 3D DWG, IFC, LandXML, HTML xem trên trình duyệt |
| `tools/autocad/doc_layer.ps1` | Liệt kê layer, đối tượng trong DWG (cả bên trong block) qua AutoCAD |
| `tools/autocad/chep_diem.ps1` | Chép điểm đo từ bản vẽ khảo sát mới sang bản vẽ san nền đã làm |
| `tools/gui_telegram.py` | Gửi tin và file qua Telegram bot (token đọc từ file .env, không nằm trong repo) |
| `test_sannen.py` | 58 phép kiểm tra có đáp số độc lập |

## 4. Quy trình đầy đủ (Windows, có AutoCAD)

Yêu cầu: Python 3.10 trở lên, `pip install -r requirements.txt` (có `pyvista` cho trang 3D), AutoCAD đã cài (các script tự dùng phiên AutoCAD đang mở, chưa mở thì tự khởi động ẩn rồi đóng). Đã chạy được với AutoCAD 2023 (ObjectDBX bản `24`, accoreconsole tại `C:\Program Files\Autodesk\AutoCAD 2023\accoreconsole.exe`).

Làm trong thư mục tạm (ví dụ `C:\Temp\sn2`), không sửa file gốc trên OneDrive.

**Bước 1. Xem bản vẽ khảo sát mới**

```powershell
Copy-Item "<thư mục dự án>\khao_sat.dwg" C:\Temp\sn2\new.dwg
powershell -ExecutionPolicy Bypass -File tools\autocad\doc_layer.ps1 -File C:\Temp\sn2\new.dwg
```

Bản vẽ khảo sát thường gom hết vào 1 block đặt tại 0,0. Thấy dòng `BLOCK <tên> @0.00,0.00` thì chạy lại với `-Block "<tên>"`. Cần thấy: POINT có cao độ Z (layer POINT), chữ cao độ (LEVEL), chữ số hiệu điểm (POINTNUMBER).

**Bước 2. Chép điểm sang bản vẽ đã làm, lưu file mới**

```powershell
powershell -ExecutionPolicy Bypass -File tools\autocad\chep_diem.ps1 -Nguon C:\Temp\sn2\new.dwg -Block "<tên block>" `
  -Dich C:\Temp\sn2\old.dwg -Ra C:\Temp\sn2\work.dwg -LayerCu "CAO DO TU NHIEN <ngày đo cũ>" -LayerSoHieu "SO HIEU DIEM <ngày đo mới>" `
  -BoQua "<x mốc>,<y mốc>"
```

Kiểm tra: chữ cao độ trên layer khảo sát khớp Z của POINT (ca 08/12: 116/116 khớp). Bỏ các mốc nằm xa khu đất.

**Bước 3. Tính khối lượng**

```powershell
$env:PYTHONIOENCODING="utf-8"
python sannen.py C:\Temp\sn2\work.dwg --td 3.2 --step 5 --k 1 --layer "pts=CAO DO TU NHIEN" --layer "bdy=0" `
  --project "<tên hạng mục>" --3d --out C:\Temp\sn2\KetQua
```

- Chỉ định layer bằng `--layer` khi bản vẽ có nhiều layer cao độ (layer cũ đã đóng băng vẫn bị đọc).
- `--td` (mặt phẳng) được ưu tiên hơn layer điểm thiết kế có trong bản vẽ.
- Điểm đo trong phạm vi 30 m quanh ranh (tham số `margin`) được dùng để dựng TIN, nên điểm sát ngoài ranh giúp nội suy mép.

**Bước 4. Bộ báo cáo A3**

```powershell
python baocao_a3.py --kq C:\Temp\sn2\KetQua --khung <khung tên A3.pdf> --cong-trinh "<HẠNG MỤC VN>`n<HẠNG MỤC EN>" `
  --ma SN-BPLA --ten-file "261208-SN-BPLA-A3" --ghi-chu ghichu.txt --out "<tên file>.pdf"
```

- Khung tên: 1 trang PDF A3 in từ khung tên AutoCAD của dự án. Vị trí chữ (hạng mục, tên bản vẽ, số bản vẽ, tên file) mặc định theo khung KJCLA; khung khác thì truyền `--o-khung vitri.json` dạng `{"cong_trinh": [x, y, rộng], "ten_bv": [x, y, rộng], "so_bv": [x, y], "file": [x, y], "trang": [x, y]}` (đơn vị pt, gốc góc trên trái).
- `ghichu.txt`: mỗi dòng một ghi chú, in nguyên văn ở trang 1.
- `--ten-file` ngắn (khoảng 24 ký tự) để không tràn ô khung tên.
- `--phong-dai 8` (mặc định): phóng đại cao độ trên hình 3D. `--no-3d`: bỏ trang 3D.

Nội dung bộ A3:

1. Mặt bằng đào đắp theo ô: màu theo chiều dày, số h trong từng ô, tên hàng/cột ở mép lưới, cao độ cạnh mỗi điểm đo, điểm ngoài ranh N1, N2...; bảng tổng hợp; bảng điểm ngoài ranh; ghi chú.
2. Cân đối đất: đường cong khối lượng theo cao độ san phẳng, bảng cân đối, thông số tính, ghi chú về số liệu, ký hiệu viết tắt.
3. Mô hình 3D: tổng thể và tách khối, thang màu chiều dày, bảng thể tích.
4. Các trang sau: bảng tính khối lượng từng ô (50 ô mỗi trang).

**Bước 5. Đặt tên và lưu**

Tên file: `YYMMDD-<mã dự án>-CTD-<hạng mục>-<tên tài liệu>`, ví dụ `261208-KJCLA-CTD-SAN NEN BPLA-BAO CAO KHOI LUONG A3.pdf`. Lưu vào thư mục con mới cạnh bản vẽ, không ghi đè file cũ.

**Bước 6. Gửi Telegram**

```powershell
python tools\gui_telegram.py --env C:\Users\CTC\AppData\Local\hermes\.env --tin "<tóm tắt khối lượng>" <file1> <file2>
```

**Bước 7. Kiểm tra trước khi báo xong**

- `python test_sannen.py` đạt hết.
- Mở PDF xem từng trang: số tổng trên trang 1 khớp `SanNen_KetQua.json`, khung tên không tràn chữ, không trang nào bị đen.
- Đọc phần `errors`, `warnings` trong JSON và nêu rõ khi báo số.

## 5. Ca tính thực tế: san nền khu BPLA, KJC Greencans (08/12/2026)

**Đầu vào**

| Mục | Nội dung |
|---|---|
| Thư mục | `0B. GREENCANS\02. GC XỬ LÝ\San nền ( thiện QS)\Hoàn công` (OneDrive Coteccons Group) |
| Khảo sát mới | `KJC- 18112026.dwg`: 116 điểm trong block "KJC. CAO DO HIEN TRANG KHU DAT VP", tọa độ VN2000 |
| Bản vẽ đã làm | `261107-KJCLA-CTD- SAN NỀN BPLA.dwg`: ranh giới layer 0 (16.381,63 m²), 84 điểm đo cũ (đơn vị mm), 373 chữ cao độ hoàn công BPLA (layer CAO DO THIET KE) |
| Bỏ ra | 2 điểm mốc KJC .M1 (2,103 và 2,001), cách khu đất khoảng 140 m |
| Thông số | Cao độ thiết kế +3,200 phẳng toàn khu, lưới 5 x 5 m, K = 1,0, không taluy, không bóc phong hóa |

**Kết quả**

| | Đắp (m³) | Đào (m³) |
|---|---:|---:|
| TIN (số chính) | 4.202,00 | 18,92 |
| Lưới ô 5 x 5 m | 4.187,52 | 17,64 |

- Cao độ san phẳng để cân bằng đào đắp (K = 1): 2,945 m.
- Chiều dày đắp lớn nhất 0,84 m theo ô (0,94 m theo điểm); đào lớn nhất 0,09 m theo ô (0,13 m theo điểm), ở một dải sát mép ranh.
- 114 điểm đo dùng tính, 29 điểm nằm ngoài ranh (0,0 đến 15,3 m).
- Phần diện tích ngoài vùng điểm đo còn 0,3% (bản 07/11 là 16,7%).
- Cảnh báo: 131 ô có tâm cách điểm đo gần nhất trên 7,5 m.
- Đối chiếu khối 3D đổi sang solid trong AutoCAD: đào 18,87 / 18,92 m³; đắp 4.111,36 / 4.202,00 m³ (69 khối không đổi được sang solid, vẫn là mesh nên thể tích solid thiếu). Số chính vẫn lấy theo bảng tính TIN.
- Nếu chỉ dùng điểm trong ranh và cách ranh dưới 2 m: đắp khoảng 4.816 m³ (phần mép phải ngoại suy). Bản giao dùng toàn bộ điểm trong phạm vi 30 m.

**File đã giao** (thư mục `Hoàn công\261208 BAO CAO SAN NEN BPLA +3.200`, đã gửi Telegram)

- `261208-KJCLA-CTD-SAN NEN BPLA-BAO CAO KHOI LUONG A3.pdf` (17 trang)
- `261208-KJCLA-CTD-SAN NEN BPLA-TOM TAT A4.pdf`
- `261208-KJCLA-CTD-SAN NEN BPLA-BANG TINH KHOI LUONG.xlsx`
- `261208-KJCLA-CTD-SAN NEN BPLA-MAT BANG LUOI O.dwg`
- `261208-KJCLA-CTD-SAN NEN BPLA-3D.dwg`, `-3D.html`, `-3D.ifc`, `-TIN.xml`, `-KET QUA.json`
- Bản vẽ đã chép điểm: `Hoàn công\261208-KJCLA-CTD- SAN NỀN BPLA.dwg`. Điểm mới ở layer `CAO DO TU NHIEN`, điểm cũ chuyển sang `CAO DO TU NHIEN 06042026` (đóng băng), số hiệu điểm ở `SO HIEU DIEM 18112026`.
- Thư mục làm việc trên máy: `C:\Temp\sn2` (new.dwg, old.dwg, work.dwg, KetQua, bản clone repo). Khung tên dùng `C:\Temp\sn\TB.pdf`.

**Còn chờ anh Hoàng xác nhận**

- Các điểm thấp ở 2 đầu khu đất: N1-N3 (2,33-2,42 m, sát ranh) và N24-N29 (2,15-2,61 m, N29 cách ranh 15,3 m). Nếu là mương, rãnh thì bỏ ra và tính lại.
- Giữ ranh giới bản 261107 (16.381,63 m²) hay lấy ranh mới.

## 6. Lưu ý kỹ thuật

- Đọc DWG: chỉ làm được trên máy Windows có AutoCAD (accoreconsole hoặc ObjectDBX qua AutoCAD đang mở). Máy chủ đám mây của Claude không đọc được DWG và không được phép cài LibreDWG; khi đó cần người dùng lưu DXF hoặc chạy trên máy anh qua Desktop Commander.
- File đang mở trong AutoCAD không ghi đè được; luôn lưu kết quả thành file mới.
- ObjectDBX: `ObjectDBX.AxDbDocument.24` ứng với AutoCAD 2021-2024; bản khác đổi `-DbxVersion`.
- Đẩy repo từ máy anh: clone vào `C:\Temp\sn2\SanNenPro`, cấu hình `user.name`, `user.email` theo tài khoản `huyhoang31897-stack` (noreply), đặt `GIT_TERMINAL_PROMPT=0`. Phiên Claude trên đám mây chỉ có quyền đọc repo.
- Token Telegram nằm trong `C:\Users\CTC\AppData\Local\hermes\.env`, không đưa vào repo.
- Trang 3D cần `pyvista`; máy anh đã cài (0.49.3).

## 7. Việc nên làm tiếp

1. Đóng gói lại bản Windows (exe) 2.4 kèm `baocao_a3.py`, cập nhật link tải trong README.
2. Thêm nút "Báo cáo A3" vào `sannen_gui.py` và lệnh AutoCAD trong `sannen.lsp`.
3. Cho `baocao_a3.py` đọc số hiệu điểm thật (từ layer số hiệu) thay cho N1, N2...
4. Tách thư mục `docs/timtim-sapa` (không liên quan, nặng repo) sang repo khác.
5. Cân nhắc chuyển repo sang Private nếu cần lưu số liệu dự án cùng code.
