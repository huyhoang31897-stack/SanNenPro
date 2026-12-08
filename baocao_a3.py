"""Bộ bản vẽ báo cáo san nền khổ A3 từ kết quả SanNenPro.

Mặt bằng và mô hình 3D tô xanh (đắp) và đỏ (đào), đậm dần theo chiều dày;
bảng kẻ ô đen. Mọi trang có nền trắng để xem đúng trên điện thoại. Khung tên lấy nguyên từ một trang PDF khổ A3
của dự án (in từ AutoCAD), chương trình chỉ ghi thêm tên bản vẽ và số trang.

    python baocao_a3.py --kq <thư mục kết quả> --khung khung_ten.pdf \
        --cong-trinh "SAN NỀN KHU A" --ma SN-A --ghi-chu ghichu.txt --out BaoCao_A3.pdf

Thư mục kết quả cần SanNen_KhoiLuong.xlsx, SanNen_MatBang.dxf (chạy sannen.py
không có --no-dwg vẫn xuất DXF) và SanNen_KetQua.json.
File ghi chú: mỗi dòng một ý, in nguyên văn ở trang 1.
Vị trí chữ trong khung tên chỉnh bằng --o-khung (JSON), mặc định theo khung KJCLA.
"""
import argparse
import io
import logging
import json
import math
from pathlib import Path

import ezdxf
import numpy as np
import openpyxl
import pymupdf as F
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.patches import Patch
from shapely.geometry import Point, Polygon as SPoly
from shapely.ops import unary_union

W, H = 1190.55, 841.89          # A3 ngang, pt
X0, X1 = 34, 1048               # vùng vẽ bên trái khung tên
O_KHUNG = {"cong_trinh": [1066, 640, 114], "ten_bv": [1066, 680, 114], "so_bv": [1114, 829.5], "file": [1110, 811], "trang": [1048, 826]}


def vn(x, d=2):
    t = f"{x:,.{d}f}"
    return t.replace(",", "X").replace(".", ",").replace("X", ".")


def fonts():
    for r, b in ((r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
                 ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")):
        if Path(r).exists():
            return r, b
    raise SystemExit("Không tìm thấy font Arial hoặc DejaVu Sans")


FR, FB = fonts()
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
plt.rcParams["font.family"] = ["Arial", "DejaVu Sans"]
plt.rcParams["hatch.linewidth"] = 0.35


def load(kq):
    kq = Path(kq)
    R = json.loads(Path(kq, "SanNen_KetQua.json").read_text(encoding="utf-8"))
    wb = openpyxl.load_workbook(kq / "SanNen_KhoiLuong.xlsx", data_only=True)
    zones = {}
    for z in R["zones"]:
        ws = wb[z["name"][:31]]
        zones[z["name"]] = [r for r in ws.iter_rows(min_row=6, values_only=True)
                            if r[0] and r[0] != "TỔNG CỘNG" and isinstance(r[1], (int, float))]
    bal = [r for r in wb["Cân bằng"].iter_rows(min_row=5, values_only=True) if isinstance(r[0], (int, float))]
    checks = [r for r in wb["Kiểm tra"].iter_rows(min_row=4, values_only=True) if r[0]]
    msp = ezdxf.readfile(kq / "SanNen_MatBang.dxf").modelspace()
    lw = lambda layer: [np.array(e.get_points("xy")) for e in msp if e.dxf.layer == layer and e.dxftype() == "LWPOLYLINE"]
    def hatches(layer):
        out = []
        for e in msp:
            if e.dxf.layer == layer and e.dxftype() == "HATCH":
                for p in e.paths:
                    v = getattr(p, "vertices", None)
                    if v is not None and len(v):
                        out.append(np.array([(q[0], q[1]) for q in v]))
        return out
    names = {}
    for e in msp:
        if e.dxf.layer == "SN-O" and e.dxftype() == "INSERT":
            a = {t.dxf.tag: t.dxf.text for t in e.attribs}
            names[a["TEN"]] = (e.dxf.insert[0], e.dxf.insert[1])
    geo = dict(ranh=lw("SN-RanhGioi"), luoi=lw("SN-Luoi"), dap=hatches("SN-Dap"), dao=hatches("SN-Dao"),
               zero=[((e.dxf.start[0], e.dxf.start[1]), (e.dxf.end[0], e.dxf.end[1])) for e in msp if e.dxf.layer == "SN-DuongKhong" and e.dxftype() == "LINE"],
               diem=[(e.dxf.location[0], e.dxf.location[1]) for e in msp if e.dxf.layer == "SN-DiemDo" and e.dxftype() == "POINT"],
               diem3=[tuple(e.dxf.location) for e in msp if e.dxf.layer == "SN-DiemDo" and e.dxftype() == "POINT"],
               diemtk=[(e.dxf.insert[0], e.dxf.insert[1], float(e.dxf.text)) for e in msp if e.dxf.layer == "SN-DiemTK" and e.dxftype() == "TEXT"],
               names=names)
    # điểm đo nằm ngoài ranh giới: (chỉ số, khoảng cách tới ranh), xếp theo dọc khu đất
    U = unary_union([SPoly(r).buffer(0) for r in geo["ranh"]])
    ng = [(i, U.exterior.distance(Point(x, y)) if U.geom_type == "Polygon" else U.boundary.distance(Point(x, y)))
          for i, (x, y, _) in enumerate(geo["diem3"]) if not U.buffer(0.01).contains(Point(x, y))]
    geo["ngoai"] = ng
    return R, zones, bal, checks, geo


def main_angle(rings):
    """Góc xoay để cạnh dài nhất của ranh giới nằm ngang trên giấy."""
    g = SPoly(max(rings, key=lambda r: SPoly(r).area)).minimum_rotated_rectangle
    c = np.array(g.exterior.coords)
    e = max(((c[i], c[i + 1]) for i in range(4)), key=lambda t: np.hypot(*(t[1] - t[0])))
    a = math.degrees(math.atan2(e[1][1] - e[0][1], e[1][0] - e[0][0]))
    return (a + 90) % 180 - 90


class Doc:
    def __init__(self, khung, ma, cong_trinh, o_khung):
        self.doc = F.open()
        self.khung = F.open(khung) if khung else None
        self.ma, self.ct, self.o = ma, cong_trinh, o_khung
        self.pages = []

    def page(self, ten):
        p = self.doc.new_page(width=W, height=H)
        p.draw_rect(p.rect, color=None, fill=(1, 1, 1), overlay=False)   # nền trắng: trình xem trên điện thoại hiện vùng trong suốt thành màu đen
        if self.khung:
            p.show_pdf_page(p.rect, self.khung, 0)
        else:
            p.draw_rect(F.Rect(20, 20, W - 20, H - 20), color=(0, 0, 0), width=1)
        for n, f in (("ar", FR), ("ab", FB)):
            p.insert_font(fontname=n, fontfile=f)
        self.pages.append((p.number, ten))
        return p

    def finish(self, out, fname):
        N = len(self.pages)
        o = self.o
        for i, (pn, ten) in enumerate(self.pages):
            p = self.doc[pn]
            if self.khung:
                txt(p, o["cong_trinh"][0], o["cong_trinh"][1], self.ct, 6.5, True, w=o["cong_trinh"][2], align=1)
                txt(p, o["ten_bv"][0], o["ten_bv"][1], ten, 6.2, True, w=o["ten_bv"][2], align=1)
                txt(p, o["so_bv"][0], o["so_bv"][1], f"{self.ma}-{i + 1:02d}", 5.0, True)
                txt(p, o["file"][0], o["file"][1], fname, 5.2)
            txt(p, o["trang"][0], o["trang"][1], f"Trang {i + 1}/{N}", 6.5, align=2)
        self.doc.save(out, garbage=3, deflate=True)


def txt(p, x, y, s, size=8, bold=False, align=0, w=None):
    fn = "ab" if bold else "ar"
    if w is not None:
        p.insert_textbox(F.Rect(x, y, x + w, y + 400), s, fontsize=size, fontname=fn, align=align)
        return
    if align:
        tw = F.Font(fontfile=FB if bold else FR).text_length(s, size)
        x = x - tw / 2 if align == 1 else x - tw
    p.insert_text((x, y), s, fontsize=size, fontname=fn)


def table(p, x, y, cols, data, rh=13, size=7.5, bold_last=False):
    """Bảng kẻ ô đen, dòng tiêu đề nền xám nhạt."""
    Wt = sum(c[1] for c in cols)
    hh = rh * 1.4
    p.draw_rect(F.Rect(x, y, x + Wt, y + hh), color=None, fill=(0.85, 0.85, 0.85))
    cx = x
    for name, w, _ in cols:
        txt(p, cx + w / 2, y + hh / 2 + size * 0.35, name, size, True, 1)
        cx += w
    yy = y + hh
    for i, row in enumerate(data):
        last = bold_last and i == len(data) - 1
        cx = x
        for (name, w, al), v in zip(cols, row):
            v = "" if v is None else str(v)
            yb = yy + rh / 2 + size * 0.35
            if al == 2:
                txt(p, cx + w - 3, yb, v, size, last, 2)
            elif al == 1:
                txt(p, cx + w / 2, yb, v, size, last, 1)
            else:
                txt(p, cx + 3, yb, v, size, last)
            cx += w
        yy += rh
        p.draw_line((x, yy), (x + Wt, yy), color=(0, 0, 0), width=0.3)
    p.draw_rect(F.Rect(x, y, x + Wt, yy), color=(0, 0, 0), width=0.6)
    p.draw_line((x, y + hh), (x + Wt, y + hh), color=(0, 0, 0), width=0.6)
    cx = x
    for c in cols[:-1]:
        cx += c[1]
        p.draw_line((cx, y), (cx, yy), color=(0, 0, 0), width=0.3)
    return yy


def heading(p, s, sub=None):
    txt(p, X0, 40, s, 13, True)
    if sub:
        txt(p, X0, 55, sub, 8)
    p.draw_line((X0, 61), (X1, 61), color=(0, 0, 0), width=0.8)


def figpdf(fig):
    b = io.BytesIO()
    fig.savefig(b, format="pdf", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    return F.open("pdf", b.getvalue())


from matplotlib.colors import LinearSegmentedColormap
CM_DAP = LinearSegmentedColormap.from_list("dap", ["#d8efd5", "#7cc47f", "#2e8540", "#155d27"])
CM_DAO = LinearSegmentedColormap.from_list("dao", ["#f9d5d0", "#ea7c6f", "#c63a30", "#8e1c16"])


def part_depths(geo, rows):
    """Chiều dày đắp/đào trung bình của ô chứa từng mảnh tô (V/S của ô)."""
    from shapely import STRtree, points
    cells = [SPoly(p) for p in geo["luoi"]]
    tree = STRtree(cells)
    names = {}
    for n, xy in geo["names"].items():
        for i in tree.query(points(xy), predicate="intersects"):
            names[int(i)] = n
    info = {r[0]: r for r in rows}
    def depth(parts, iv, ia):
        out = []
        for p in parts:
            c = SPoly(p).representative_point()
            idx = tree.query(c, predicate="intersects")
            r = info.get(names.get(int(idx[0]))) if len(idx) else None
            out.append(r[iv] / r[ia] if r and r[ia] > 1e-6 else 0.0)
        return np.array(out)
    return depth(geo["dap"], 11, 9), depth(geo["dao"], 12, 10)


def plan_figure(geo, rows, ang, w_in, h_in, nhan=True):
    a = math.radians(-ang)
    allp = np.vstack(geo["ranh"])
    c0 = allp.mean(axis=0)
    Rm = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    rot = lambda P: (np.asarray(P, float) - c0) @ Rm.T
    fig, ax = plt.subplots(figsize=(w_in, h_in))
    hf, hc = part_depths(geo, rows)
    mf, mc = max(hf.max(initial=0), 0.05), max(hc.max(initial=0), 0.05)
    ax.add_collection(PolyCollection([rot(p) for p in geo["dap"]], facecolors=CM_DAP(0.1 + 0.6 * hf / mf), edgecolors="none"))
    ax.add_collection(PolyCollection([rot(p) for p in geo["dao"]], facecolors=CM_DAO(0.1 + 0.6 * hc / mc), edgecolors="none"))
    ax.add_collection(LineCollection([np.vstack([rot(p), rot(p)[:1]]) for p in geo["luoi"]], colors="0.45", linewidths=0.2))
    if geo["zero"]:
        ax.add_collection(LineCollection([rot(np.array(s)) for s in geo["zero"]], colors="k", linewidths=0.6, linestyles="--"))
    for r in geo["ranh"]:
        q = rot(np.vstack([r, r[:1]]))
        ax.plot(q[:, 0], q[:, 1], color="k", lw=1.1)
    xin, xout = None, None
    if geo["diem3"]:
        P3 = np.asarray(geo["diem3"], float)
        D = rot(P3[:, :2])
        ngoai = geo["ngoai"]
        trong = ~np.isin(np.arange(len(P3)), [k for k, *_ in ngoai])
        ax.plot(D[trong, 0], D[trong, 1], "+", color="#1f3f73", ms=2.6, mew=0.45)
        for (x, y), z in zip(D[trong], P3[trong, 2]):
            ax.text(x + 0.5, y + 0.4, f"{z:.3f}".replace(".", ","), fontsize=2.8, color="#1f3f73", ha="left", va="bottom")
        for k, (i, *_ ) in enumerate(ngoai, 1):
            x, y = D[i]
            ax.plot(x, y, "o", mfc="white", mec="#1f3f73", ms=3.2, mew=0.6)
            ax.text(x + 0.9, y + 0.5, f"N{k}: {P3[i, 2]:.3f}".replace(".", ","), fontsize=3.4, color="#1f3f73", weight="bold", ha="left", va="bottom")
    if nhan:
        h = {r[0]: float(np.mean(r[5:9]) - np.mean(r[1:5])) for r in rows}
        for n, xy in geo["names"].items():
            if n in h:
                q = rot([xy])[0]
                ax.text(q[0], q[1], f"{h[n]:+.2f}".replace(".", ","), fontsize=2.6, ha="center", va="center")
        for n, xy in geo["names"].items():   # tên hàng, tên cột ở mép lưới
            row, col = n.split("-")
            if col == "1" or row == "A":
                q = rot([xy])[0]
                ax.text(q[0], q[1] + 1.4, n, fontsize=2.2, ha="center", va="bottom", color="0.3")
    Rb = rot(np.vstack(geo["ranh"]))
    if geo["ngoai"]:                       # mở khung để thấy cả điểm đo ngoài ranh
        Rb = np.vstack([Rb, rot(np.asarray(geo["diem3"], float)[[k for k, *_ in geo["ngoai"]], :2])])
    pad = 0.02 * np.ptp(Rb[:, 0])
    ax.set_xlim(Rb[:, 0].min() - pad, Rb[:, 0].max() + 4 * pad)
    ax.set_ylim(Rb[:, 1].min() - pad, Rb[:, 1].max() + pad)
    ax.set_aspect("equal")
    ax.axis("off")
    hs = [Patch(facecolor=CM_DAP(0.55), edgecolor="k", lw=.4, label=f"Đắp (đậm dần đến {mf:.2f} m)".replace(".", ",")),
          Patch(facecolor=CM_DAO(0.55), edgecolor="k", lw=.4, label=f"Đào (đậm dần đến {mc:.2f} m)".replace(".", ",")),
          plt.Line2D([], [], color="k", lw=.6, ls="--", label="Đường không đào không đắp"),
          plt.Line2D([], [], color="k", lw=1.1, label="Ranh giới tính khối lượng"),
          plt.Line2D([], [], color="#1f3f73", marker="+", ls="", ms=4, mew=.6, label="Điểm đo, cao độ (m)"),
          plt.Line2D([], [], color="#1f3f73", marker="o", mfc="white", ls="", ms=4, mew=.6, label="Điểm đo ngoài ranh (N1, N2...)")]
    ax.legend(handles=hs, loc="upper left", bbox_to_anchor=(0, -0.01), ncol=6, fontsize=6.2, frameon=False)
    return fig


def build(a):
    R, zones, bal, checks, geo = load(a.kq)
    T = R["totals"]
    o = dict(O_KHUNG)
    if a.o_khung:
        o.update(json.loads(Path(a.o_khung).read_text(encoding="utf-8")))
    D = Doc(a.khung, a.ma, a.cong_trinh, o)
    ang = main_angle(geo["ranh"])
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    geo["ngoai"].sort(key=lambda t: geo["diem3"][t[0]][0] * ca + geo["diem3"][t[0]][1] * sa)
    rows_all = [r for v in zones.values() for r in v]
    z0 = R["zones"][0]
    td = z0["design"]
    step = R["params"]["step"]

    sumcols = [("Khu vực", 90, 1), ("Cao độ TK (m)", 90, 1), ("Diện tích (m²)", 90, 2), ("V đắp TIN (m³)", 95, 2),
               ("V đào TIN (m³)", 95, 2), ("V đắp lưới ô (m³)", 100, 2), ("V đào lưới ô (m³)", 100, 2)]
    sumrows = [[z["name"], z["design"].replace(".", ","), vn(z["area_m2"]), vn(z["fill_tin_m3"]), vn(z["cut_tin_m3"]),
                vn(z["fill_grid_m3"]), vn(z["cut_grid_m3"])] for z in R["zones"]]
    if len(R["zones"]) > 1:
        sumrows.append(["Tổng cộng", "", vn(T["area_m2"]), vn(T["fill_tin_m3"]), vn(T["cut_tin_m3"]), vn(T["fill_grid_m3"]), vn(T["cut_grid_m3"])])

    # Trang 1: mặt bằng
    p = D.page("MẶT BẰNG SAN NỀN\nKHỐI LƯỢNG ĐÀO ĐẮP THEO Ô")
    heading(p, f"MẶT BẰNG SAN NỀN - KHỐI LƯỢNG ĐÀO ĐẮP THEO Ô LƯỚI {vn(step, 0)} x {vn(step, 0)} m",
            f"Cao độ thiết kế {td.replace('.', ',')}  |  Số ghi trong ô: chiều cao đắp (+) / đào (-) trung bình 4 góc ô, m")
    pl = figpdf(plan_figure(geo, rows_all, ang, 14, 6.2))
    p.show_pdf_page(F.Rect(X0, 66, X1, 470), pl, 0)
    txt(p, X0, 492, "TỔNG HỢP KHỐI LƯỢNG", 9, True)
    y = table(p, X0, 498, sumcols, sumrows, rh=15, size=8, bold_last=len(R["zones"]) > 1)
    bl = R["balance"]["level_inside"]
    txt(p, X0, y + 16, f"Hệ số K = {vn(R['params']['k'] or 1, 2)}.  Đất thừa (+) / thiếu (-) theo TIN: {vn(T['surplus_tin_m3'])} m³.  "
        f"Cao độ san phẳng để cân bằng đào đắp: {vn(bl, 3)} m.", 8)
    if geo["ngoai"]:
        xc = 752
        txt(p, xc, 492, "ĐIỂM ĐO NGOÀI RANH GIỚI", 9, True)
        oc = [("Điểm", 30, 1), ("X (m)", 72, 2), ("Y (m)", 78, 2), ("Z (m)", 48, 2), ("Cách ranh (m)", 62, 2)]
        od = [[f"N{k}", vn(geo["diem3"][i][0], 2), vn(geo["diem3"][i][1], 2), vn(geo["diem3"][i][2], 3), vn(d, 1)]
              for k, (i, d) in enumerate(geo["ngoai"], 1)]
        rh_ = min(11.5, 290 / max(len(od), 1))
        yo = table(p, xc, 498, oc, od, rh=rh_, size=min(6.8, rh_ * 0.68))
        txt(p, xc, yo + 11, "Các điểm này dùng để nội suy cao độ tự nhiên sát mép ranh.", 6.8)
    notes = [l.strip() for l in Path(a.ghi_chu).read_text(encoding="utf-8").splitlines() if l.strip()] if a.ghi_chu else []
    if notes:
        txt(p, X0, y + 40, "GHI CHÚ:", 8.5, True)
        yy = y + 54
        for i, s in enumerate(notes, 1):
            txt(p, X0, yy, f"{i}. {s}", 8)
            yy += 13

    # Trang 2: cân bằng, thông số, kiểm tra
    p = D.page("CÂN ĐỐI ĐẤT\nTHÔNG SỐ TÍNH")
    heading(p, "CÂN ĐỐI ĐẤT VÀ THÔNG SỐ TÍNH")
    fig, ax = plt.subplots(figsize=(6.6, 3.6))
    xs = [r[0] for r in bal]
    ax.plot(xs, [r[1] for r in bal], color="#2e8540", lw=1.5, label="V đắp")
    ax.plot(xs, [r[2] for r in bal], color="#c63a30", lw=1.5, label="V đào")
    ax.axvline(bl, color="k", lw=.7, ls=":")
    ax.set_xlabel("Cao độ san phẳng (m)", fontsize=8)
    ax.set_ylabel("Khối lượng (m³)", fontsize=8)
    ax.tick_params(labelsize=7)
    ax.grid(color="0.85", lw=.4)
    ax.legend(fontsize=8, frameon=True, edgecolor="k", fancybox=False)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: vn(v, 0)))
    p.show_pdf_page(F.Rect(X0, 72, 560, 360), figpdf(fig), 0)
    txt(p, X0, 376, f"Đường cong khối lượng khi san phẳng cả khu ở một cao độ. Tại {vn(bl, 3)} m khối lượng đào bằng K x khối lượng đắp.", 7.5)
    bc = [("Hạng mục", 270, 0), ("TIN (m³)", 90, 2), ("Lưới ô (m³)", 90, 2)]
    k = R["params"]["k"] or 1
    bd = [["V đắp trong ranh", vn(T["fill_tin_m3"]), vn(T["fill_grid_m3"])],
          ["V đào trong ranh", vn(T["cut_tin_m3"]), vn(T["cut_grid_m3"])],
          ["V taluy đắp / đào", f"{vn(T['slope_fill_m3'])} / {vn(T['slope_cut_m3'])}", ""],
          ["V hố móng / cọc", f"{vn(T['pit_m3'])} / {vn(T['pile_m3'])}", ""],
          [f"Đất cần cho đắp (K = {vn(k)} x V đắp)", vn(k * T["fill_tin_m3"]), vn(k * T["fill_grid_m3"])],
          ["Đất thừa (+) / thiếu (-)", vn(T["surplus_tin_m3"]), ""]]
    txt(p, 600, 84, "CÂN ĐỐI ĐẤT", 9, True)
    y = table(p, 600, 90, bc, bd, rh=15, size=8)
    pc = [("Thông số", 200, 0), ("Giá trị", 250, 0)]
    pr = [["Cao độ thiết kế", td.replace(".", ",")], ["Bước lưới ô", f"{vn(step, 1)} m"], ["Hệ số K", vn(k)],
          ["Số điểm đo dùng tính", str(len(geo["diem"]))], ["Diện tích tính", f"{vn(T['area_m2'])} m²"],
          ["Cách tính", "TIN (số chính), lưới ô (đối chiếu)"], ["Phần mềm", f"SanNenPro {R['version']}"]]
    txt(p, 600, y + 26, "THÔNG SỐ TÍNH", 9, True)
    y = table(p, 600, y + 32, pc, pr, rh=15, size=8)
    yy = 410
    ck = [c for c in checks if c[0] != "OK"]
    if ck:
        txt(p, X0, yy, "GHI CHÚ VỀ SỐ LIỆU", 9, True)
        yy += 16
        for i, c in enumerate(ck, 1):
            txt(p, X0, yy, f"{i}. {c[1]}: {c[2]}", 7.5, w=X1 - X0)
            yy += 24
    txt(p, X0, yy + 10, "KÝ HIỆU VIẾT TẮT", 9, True)
    kh = [("TN", "Cao độ tự nhiên (mặt đất hiện trạng), m"), ("TK", "Cao độ thiết kế (mặt sau san nền), m"),
          ("TN1-4, TK1-4", "Cao độ tại 4 góc ô lưới, m"), ("h", "Chiều cao đắp (+) / đào (-) = TK - TN, m"),
          ("S đắp, S đào", "Diện tích phần đắp, phần đào trong ô, m²"), ("V đắp, V đào", "Khối lượng đắp, đào, m³"),
          ("TIN", "Mạng tam giác nối các điểm đo, dựng bề mặt địa hình để tính khối lượng"),
          ("Lưới ô", "Chia khu đất thành ô vuông, khối lượng ô = diện tích x chiều cao trung bình 4 góc"),
          ("K", "Hệ số chuyển đổi đất đào sang đất đắp đã đầm"), ("KV", "Khu vực tính khối lượng"),
          ("A-1, B-2...", "Tên ô lưới: chữ là hàng, số là cột")]
    yk = yy + 18
    for i, (k_, v_) in enumerate(kh):
        col = i % 2
        xk = X0 + col * 505
        yr = yk + (i // 2) * 15
        p.draw_rect(F.Rect(xk, yr, xk + 505, yr + 15), color=(0, 0, 0), width=0.3)
        p.draw_line((xk + 90, yr), (xk + 90, yr + 15), color=(0, 0, 0), width=0.3)
        txt(p, xk + 4, yr + 10.5, k_, 7.5, True)
        txt(p, xk + 94, yr + 10.5, v_, 7.5)

    # Trang 3D
    if not a.no_3d:
        try:
            import tempfile, render3d
            tmp = Path(tempfile.mkdtemp())
            dz = [(x, y, z) for x, y, z in geo["diem3"]]
            try:
                tk_ = float(td.replace(",", "."))
            except ValueError:
                tk_ = geo["diemtk"] or None
            r3 = render3d.render(dz, geo["ranh"], tk_, str(tmp / "tong.png"), str(tmp / "tach.png"), phong_dai=a.phong_dai) if tk_ else None
        except Exception as e:      # máy không dựng được 3D thì bỏ trang này
            print("Bỏ trang 3D:", e)
            r3 = None
        if r3:
            i1, i2, hmf, hmc = r3
            p = D.page("MÔ HÌNH 3D\nKHỐI ĐÀO ĐẮP")
            heading(p, "MÔ HÌNH 3D KHỐI ĐÀO ĐẮP SAN NỀN",
                    f"Cao độ phóng đại {vn(a.phong_dai, 0)} lần  |  Xanh: khối đắp, đỏ: khối đào, màu đậm dần theo chiều dày  |  Xám: nền đất")
            p.insert_image(F.Rect(X0, 70, X1, 395), filename=i1, keep_proportion=True)
            txt(p, (X0 + X1) / 2, 408, "HÌNH 1 - TỔNG THỂ KHỐI ĐẮP, ĐÀO TRÊN NỀN ĐẤT HIỆN TRẠNG", 8.5, True, 1)
            p.insert_image(F.Rect(X0, 418, 720, 790), filename=i2, keep_proportion=True)
            txt(p, (X0 + 720) / 2, 802, "HÌNH 2 - TÁCH KHỐI: KHỐI ĐẮP, ĐÀO (TRÊN) VÀ NỀN ĐẤT (DƯỚI)", 8.5, True, 1)
            def bar(x, y, cm, mx, label):
                n = 60
                for i in range(n):
                    c = cm(0.1 + 0.6 * i / (n - 1))[:3]
                    p.draw_rect(F.Rect(x + i * 3, y, x + (i + 1) * 3, y + 10), color=None, fill=c)
                p.draw_rect(F.Rect(x, y, x + 180, y + 10), color=(0, 0, 0), width=0.4)
                txt(p, x, y - 4, label, 8, True)
                txt(p, x, y + 20, "0", 7)
                txt(p, x + 180, y + 20, vn(mx, 2) + " m", 7, align=2)
            txt(p, 745, 440, "CHÚ THÍCH", 9, True)
            bar(745, 460, CM_DAP, hmf, "Chiều dày đắp")
            bar(745, 505, CM_DAO, hmc, "Chiều sâu đào")
            p.draw_rect(F.Rect(745, 540, 765, 550), color=(0, 0, 0), width=0.4, fill=(0.79, 0.77, 0.73))
            txt(p, 771, 548.5, "Nền đất hiện trạng", 8)
            vt = [("Khối", 90, 0), ("Thể tích TIN (m³)", 110, 2)]
            txt(p, 745, 580, "THỂ TÍCH", 9, True)
            table(p, 745, 586, vt, [["Đắp", vn(T["fill_tin_m3"])], ["Đào", vn(T["cut_tin_m3"])]], rh=15, size=8)

    # Trang chi tiết
    dc = [("Tên ô", 50, 1)] + [(f"TN{i}", 55, 2) for i in range(1, 5)] + [(f"TK{i}", 55, 2) for i in range(1, 5)] + \
         [("S đắp (m²)", 64, 2), ("S đào (m²)", 64, 2), ("V đắp ô (m³)", 70, 2), ("V đào ô (m³)", 70, 2), ("V đắp TIN (m³)", 76, 2), ("V đào TIN (m³)", 76, 2)]
    for zn, rows in zones.items():
        dr = [[r[0]] + [vn(v, 3) for v in r[1:9]] + [vn(v) for v in r[9:15]] for r in rows]
        dr.append(["Tổng"] + [""] * 8 + [vn(sum(r[i] for r in rows)) for i in range(9, 15)])
        per = 50
        ch = [dr[i:i + per] for i in range(0, len(dr), per)]
        for k_, c in enumerate(ch):
            p = D.page(f"BẢNG TÍNH KHỐI LƯỢNG\nTHEO Ô ({k_ + 1}/{len(ch)})")
            heading(p, f"BẢNG TÍNH KHỐI LƯỢNG SAN NỀN THEO Ô - {zn} ({k_ + 1}/{len(ch)})",
                    "TN1-4: cao độ tự nhiên 4 góc ô (m)  |  TK1-4: cao độ thiết kế 4 góc ô (m)")
            table(p, X0, 72, dc, c, rh=14, size=7.5, bold_last=(k_ == len(ch) - 1))
    D.finish(a.out, a.ten_file or Path(a.out).stem[:24])
    print("Đã xuất", a.out, len(D.pages), "trang")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Bộ bản vẽ báo cáo san nền A3 từ kết quả SanNenPro")
    ap.add_argument("--kq", required=True, help="thư mục kết quả sannen.py")
    ap.add_argument("--khung", help="PDF A3 chứa khung tên dự án (trang 1)")
    ap.add_argument("--o-khung", help="JSON vị trí chữ trong khung tên")
    ap.add_argument("--cong-trinh", default="SAN NỀN", help="tên hạng mục ghi vào khung tên")
    ap.add_argument("--ma", default="SN", help="tiền tố số bản vẽ")
    ap.add_argument("--ghi-chu", help="file text, mỗi dòng một ghi chú")
    ap.add_argument("--no-3d", action="store_true", help="không dựng trang 3D")
    ap.add_argument("--phong-dai", type=float, default=8.0, help="hệ số phóng đại cao độ trên hình 3D")
    ap.add_argument("--ten-file", help="tên file ghi trong khung tên (ngắn, mặc định 24 ký tự đầu tên PDF)")
    ap.add_argument("--out", default="BaoCao_SanNen_A3.pdf")
    build(ap.parse_args(argv))


if __name__ == "__main__":
    main()
