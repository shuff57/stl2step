"""Correct body surface measurement: section BOTH meshes at matched absolute z (from the base) and
compare RAW 3D loops (no to_2D reframing). Reports per-level symmetric median + max gap. Replaces the
to_2D-polluted measure_v3 / diag_variants. The mouth band (z<~14) is excluded — it's the known residual.

Run: PYTHONUTF8=1 python -u spike/measure_raw3d.py [reb.stl]
"""
import os, sys, numpy as np, trimesh
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
src = trimesh.load(os.path.join(HERE, "source_intake.stl"), force="mesh")
reb_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "outputs_reb", "reb.stl")
reb = trimesh.load(reb_path, force="mesh")
# Canonical shared frame: the reb is BUILT in the source's bbox-mean / base-z frame (extract_lofted),
# so center the source the same way and use reb as-is. (Re-aligning by port-center or bbox-mean of the
# mouth-less reb injects a spurious z-varying y offset — see diag_centerline.)
src.apply_translation([-(src.bounds[:, 0].mean()), -(src.bounds[:, 1].mean()), -src.bounds[0, 2]])
Hs = float(src.bounds[1, 2] - src.bounds[0, 2]); Hr = float(reb.bounds[1, 2] - reb.bounds[0, 2])


def loop3d(m, z):
    """Largest CLOSED loop by polygon area, in raw 3D xy (no to_2D, no point-count selection — both
    of which silently pick the wrong loop on split saddle sections)."""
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


def gap(a, b):
    d1 = cKDTree(b).query(a)[0]; d2 = cKDTree(a).query(b)[0]
    return max(np.median(d1), np.median(d2)), max(d1.max(), d2.max())


print(f"source H={Hs:.2f}  reb H={Hr:.2f}")
print(f"{'z(abs)':>8} {'frac':>5}  {'med':>6} {'shape':>6} {'dx':>6} {'dy':>6}  "
      f"(raw=position+shape; shape=after per-level recenter; d=centroid drift reb-src)")
meds, shapes = [], []
for z in np.arange(16, Hs - 1, 8.0):                   # body band only (skip the mouth z<14)
    a, b = loop3d(src, z), loop3d(reb, z)
    if a is None or b is None: continue
    a, b = resample(a), resample(b)
    med, _ = gap(a, b)
    off = b.mean(axis=0) - a.mean(axis=0)              # centroid drift (reb - src)
    smed, _ = gap(a, b - off)                          # shape-only: remove per-level translation
    meds.append(med); shapes.append(smed)
    print(f"{z:8.1f} {z/Hs:5.2f}  {med:6.2f} {smed:6.2f} {off[0]:6.2f} {off[1]:6.2f}")
print(f"\nBODY (z>=16): raw median={np.median(meds):.2f}  SHAPE median={np.median(shapes):.2f}  "
      f"shape max-of-med={np.max(shapes):.2f}mm")
