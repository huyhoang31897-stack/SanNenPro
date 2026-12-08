"""Ảnh 3D khối đào đắp cho báo cáo (PyVista, dựng ngoài màn hình).

Dựng lại mặt đất hiện trạng bằng TIN từ điểm đo, mặt thiết kế phẳng hoặc TIN
điểm thiết kế, chia lưới mịn trong ranh giới rồi tạo ba khối: nền đất (xám),
khối đắp (xanh), khối đào (đỏ). Cao độ phóng đại để nhìn rõ chiều dày.

    render3d.render(diem, ranh, thiet_ke, out_tong, out_tach, phong_dai=5)

diem: [(x, y, z)], ranh: [[(x, y)...]], thiet_ke: số (mặt phẳng) hoặc [(x, y, z)].
Trả về None nếu máy không có pyvista (báo cáo bỏ trang 3D).
"""
import math

import numpy as np
from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator
from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapely import contains_xy

DAP, DAO, NEN, VIEN = "#3f9b4f", "#d2473f", "#c9c4bb", "#6f6a63"


def _surface(pts):
    a = np.asarray(pts, float)
    lin, near = LinearNDInterpolator(a[:, :2], a[:, 2]), NearestNDInterpolator(a[:, :2], a[:, 2])
    def f(x, y):
        z = lin(x, y)
        m = np.isnan(z)
        z[m] = near(x[m], y[m])
        return z
    return f


def _angle(poly):
    c = np.array(poly.minimum_rotated_rectangle.exterior.coords)
    e = max(((c[i], c[i + 1]) for i in range(4)), key=lambda t: np.hypot(*(t[1] - t[0])))
    return math.atan2(e[1][1] - e[0][1], e[1][0] - e[0][0])


def render(diem, ranh, thiet_ke, out_tong, out_tach, phong_dai=5.0, buoc=0.5, size=(2400, 1100)):
    try:
        import pyvista as pv
    except ImportError:
        return None
    pv.OFF_SCREEN = True
    poly = unary_union([Polygon(r).buffer(0) for r in ranh])
    a = -_angle(poly)
    c0 = np.array(poly.centroid.coords[0])
    R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    to_loc = lambda P: (np.asarray(P, float)[:, :2] - c0) @ R.T
    from shapely import affinity
    lp = affinity.rotate(affinity.translate(poly, -c0[0], -c0[1]), math.degrees(a), origin=(0, 0))
    d = np.asarray(diem, float)
    zg_f = _surface(np.c_[to_loc(d), d[:, 2]])
    if np.isscalar(thiet_ke):
        zd_f = lambda x, y: np.full_like(x, float(thiet_ke))
    else:
        t = np.asarray(thiet_ke, float)
        zd_f = _surface(np.c_[to_loc(t), t[:, 2]])
    x0, y0, x1, y1 = lp.bounds
    xs = np.arange(x0, x1 + buoc, buoc)
    ys = np.arange(y0, y1 + buoc, buoc)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    zg, zd = zg_f(X.ravel(), Y.ravel()).reshape(X.shape), zd_f(X.ravel(), Y.ravel()).reshape(X.shape)
    cx, cy = (X[:-1, :-1] + X[1:, 1:]) / 2, (Y[:-1, :-1] + Y[1:, 1:]) / 2
    inside = contains_xy(lp, cx, cy)
    z0 = min(zg.min(), zd.min())
    base = z0 - 0.6 * (max(zg.max(), zd.max()) - z0 + 0.5)
    ex = lambda z: (z - z0) * phong_dai

    def block(bot, top, keep):
        nx, ny = X.shape
        P = np.zeros((nx, ny, 2, 3))
        P[..., 0, 0] = P[..., 1, 0] = X
        P[..., 0, 1] = P[..., 1, 1] = Y
        P[..., 0, 2], P[..., 1, 2] = ex(bot), ex(top)
        g = pv.StructuredGrid(P[..., 0], P[..., 1], P[..., 2])
        g.cell_data["k"] = keep.ravel(order="F").astype(np.uint8)
        t = np.stack([top - bot, top - bot], axis=-1)
        g.point_data["h"] = t.ravel(order="F")
        s = g.threshold(0.5, scalars="k")
        return s.extract_surface(algorithm="dataset_surface").clean() if s.n_cells else None

    th = 1e-3
    nen_top = np.minimum(zg, zd)                       # nền đất sau khi bỏ phần đào
    nen = block(np.full_like(zg, base), nen_top, inside)
    dap = block(zg, np.maximum(zg, zd), inside & ((zd - zg)[:-1, :-1] > th))
    dao = block(zd, np.maximum(zg, zd), inside & ((zg - zd)[:-1, :-1] > th))

    hmax_dap = float(np.max(np.where(inside, (zd - zg)[:-1, :-1], 0)))
    hmax_dao = float(np.max(np.where(inside, (zg - zd)[:-1, :-1], 0)))

    def scene(gap, out, cam):
        p = pv.Plotter(off_screen=True, window_size=size, lighting="none")
        p.set_background("white")
        p.add_light(pv.Light(position=(-1, -1.4, 2.2), light_type="scene light", intensity=0.9))
        p.add_light(pv.Light(position=(1, 1, 1), light_type="scene light", intensity=0.35))
        p.add_light(pv.Light(light_type="headlight", intensity=0.25))
        kw = dict(smooth_shading=True, specular=0.15, ambient=0.25, diffuse=0.8)
        if nen is not None:
            p.add_mesh(nen, color=NEN, **kw)
            p.add_mesh(nen.extract_feature_edges(60), color=VIEN, line_width=1.2)
        from matplotlib.colors import LinearSegmentedColormap as LS
        cmaps = {"dap": LS.from_list("dap", ["#d8efd5", "#7cc47f", "#2e8540", "#155d27"]),
                 "dao": LS.from_list("dao", ["#f9d5d0", "#ea7c6f", "#c63a30", "#8e1c16"])}
        for m, key in ((dap, "dap"), (dao, "dao")):
            if m is not None:
                mm = m.translate((0, 0, gap), inplace=False)
                p.add_mesh(mm, scalars="h", cmap=cmaps[key], clim=[0, max(hmax_dap if key == "dap" else hmax_dao, 0.05)],
                           show_scalar_bar=False, **kw)
                p.add_mesh(mm.extract_feature_edges(60), color="#2b2b2b", line_width=0.8, opacity=0.4)
        p.enable_anti_aliasing("ssaa")
        p.camera_position = cam(p)
        p.screenshot(out)
        p.close()

    L = x1 - x0
    def cam_iso(p, k=1.0):
        c = np.array([(x0 + x1) / 2, (y0 + y1) / 2, 0])
        pos = c + np.array([-0.35 * L, -0.95 * L, 0.55 * L]) * k
        return [tuple(pos), tuple(c), (0, 0, 1)]
    hmax = ex(max(zg.max(), zd.max())) - ex(base)
    scene(0, out_tong, cam_iso)
    scene(max(hmax * 1.6, 6), out_tach, lambda p: cam_iso(p, 1.05))
    for f in (out_tong, out_tach):
        _crop(f)
    return out_tong, out_tach, hmax_dap, hmax_dao


def _crop(path, pad=24):
    from PIL import Image
    im = Image.open(path).convert("RGB")
    a = np.asarray(im).astype(int)
    m = np.abs(a - 255).sum(2) > 30
    ys, xs = np.where(m)
    if len(xs):
        im.crop((max(0, xs.min() - pad), max(0, ys.min() - pad), min(im.width, xs.max() + pad), min(im.height, ys.max() + pad))).save(path)
