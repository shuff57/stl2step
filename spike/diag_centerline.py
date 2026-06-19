"""Is the y centerline drift real? The reb is built in the SOURCE's bbox-mean frame (extract_lofted
centers the source by bbox mean x/y, base z, then bakes section coords). So compare in THAT exact frame:
center source the same way, use reb as-is. Then at each z report source vs reb section centroid-y and
shape gap. Also flag the loft LEVELS (reb must equal source there if the build is faithful).

Run: PYTHONUTF8=1 python -u spike/diag_centerline.py
"""
import os, sys, numpy as np, trimesh
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reverse_engineer as RE

HERE = os.path.dirname(os.path.abspath(__file__))
src = trimesh.load(os.path.join(HERE, "source_intake.stl"), force="mesh")
reb = trimesh.load(os.path.join(HERE, "outputs_reb", "reb.stl"), force="mesh")
# replicate extract_lofted's framing on the SOURCE; reb is already in that frame
src.apply_translation([-(src.bounds[:, 0].mean()), -(src.bounds[:, 1].mean()), -src.bounds[0, 2]])
H = float(src.bounds[1, 2] - src.bounds[0, 2])
levels = [round(f * H, 1) for f in RE.DUCT_LEVELS_FRAC]


def loop3d(m, z):
    ss = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if ss is None: return None
    best, ba = None, 0.0
    for e in ss.entities:
        pts = ss.vertices[e.points][:, :2]
        if len(pts) < 5: continue
        poly = trimesh.path.polygons.Polygon(pts)
        if poly.is_valid and poly.area > ba:
            ba, best = poly.area, pts
    return best


def resample(d, N=720):
    d = np.asarray(d, float)
    if not np.allclose(d[0], d[-1]): d = np.vstack([d, d[0]])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(d, axis=0).T))]
    u = np.linspace(0, s[-1], N, endpoint=False)
    return np.c_[np.interp(u, s, d[:, 0]), np.interp(u, s, d[:, 1])]


print(f"H={H:.2f}  loft levels={levels}")
print(f"{'z':>7} {'lvl?':>5} {'src_cy':>7} {'reb_cy':>7} {'dy':>6} {'shape':>6}")
for z in np.arange(16, H - 1, 8.0):
    a, b = loop3d(src, z), loop3d(reb, z)
    if a is None or b is None: continue
    a, b = resample(a), resample(b)
    scy, rcy = a[:, 1].mean(), b[:, 1].mean()
    off = b.mean(axis=0) - a.mean(axis=0)
    d1 = cKDTree(b - off).query(a)[0]; d2 = cKDTree(a).query(b - off)[0]
    smed = max(np.median(d1), np.median(d2))
    near = "L" if any(abs(z - L) < 4 for L in levels) else ""
    print(f"{z:7.1f} {near:>5} {scy:7.2f} {rcy:7.2f} {off[1]:6.2f} {smed:6.2f}")
