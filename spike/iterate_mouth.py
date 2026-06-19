"""Add the sealing LIP (the main missing mouth feature): a thin curved wall at the trough floor,
z~5-13.5, extracted as the lowest thin band loop and extruded. Load the built reb.step, fuse the lip,
measure phantom (reb->src) + missing (src->reb) in the mouth band. Keep only if it improves the metric.

Run: PYTHONUTF8=1 python -u spike/iterate_mouth.py
"""
import os, sys, numpy as np, trimesh
from build123d import (import_step, BuildSketch, BuildLine, Plane, Polyline, make_face, extrude, export_stl)

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "outputs_reb")
src_m = trimesh.load(os.path.join(HERE, "source_intake.stl"), force="mesh")
src_m.apply_translation([-(src_m.bounds[:, 0].mean()), -(src_m.bounds[:, 1].mean()), -src_m.bounds[0, 2]])

LIP_Z0, LIP_Z1 = 5.0, 13.5


def lip_band(z):
    """The lowest-centroid thin closed loop at z = the sealing-lip wall cross-section."""
    ss = src_m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    loops = [ss.vertices[e.points][:, :2] for e in ss.entities if len(e.points) > 8]
    band = min(loops, key=lambda p: p[:, 1].mean())
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(band, axis=0).T))]
    u = np.linspace(0, d[-1], 120, endpoint=False)
    return np.c_[np.interp(u, d, band[:, 0]), np.interp(u, d, band[:, 1])]


def as_solid(d):
    if hasattr(d, "solids"):
        s = d.solids()
        if len(s): return max(s, key=lambda x: x.volume)
    return d


duct = as_solid(import_step(os.path.join(OUT, "reb.step")))
print(f"base vol={duct.volume:.0f}")

pts = lip_band(0.5 * (LIP_Z0 + LIP_Z1))
with BuildSketch(Plane.XY.offset(LIP_Z0)) as sk:
    with BuildLine():
        Polyline(*[(float(x), float(y)) for x, y in pts], close=True)
    make_face()
lip = extrude(sk.sketch, amount=LIP_Z1 - LIP_Z0)
duct = as_solid(duct + lip)
print(f"with lip vol={duct.volume:.0f} valid={duct.is_valid}")

p = os.path.join(OUT, "reb.stl"); export_stl(duct, p)
reb = trimesh.load(p, force="mesh")
reb.apply_translation([-(reb.bounds[:, 0].mean()), -(reb.bounds[:, 1].mean()), -reb.bounds[0, 2]])
for A, B, tag in [(reb, src_m, "reb->src (phantom)"), (src_m, reb, "src->reb (missing)")]:
    pp, _ = trimesh.sample.sample_surface(A, 60000, seed=2); d = trimesh.proximity.closest_point(B, pp)[1]; z = pp[:, 2]
    for lo, hi in [(0, 14), (0, 157)]:
        s = (z >= lo) & (z < hi); dd = d[s]
        print(f"  {tag} z{lo}-{hi}: med {np.median(dd):.2f} p95 {np.percentile(dd,95):.2f} cov@2mm {100*np.mean(dd<2):.1f}%")
