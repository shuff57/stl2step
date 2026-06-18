"""Diagnostic: does centering on the fitted BORE AXIS (vs centroid) lower bezel parity rms?
The source's lug band shows a smooth high@45/low@225 radial trend = an eccentric centroid
(asymmetric lugs/text pull it off the true axis). Centering on the bore axis is a fair-comparison
fix to the gate, not a model change. Run unbuffered: python -u spike/dbg_centering.py
"""
import sys, numpy as np, trimesh

def fit_axis(mesh, zlo, zhi, rlo, rhi):
    """Fit the cylindrical axis (cx,cy in mesh coords) to points in a clean band.
    Radius is measured RELATIVE TO the centroid (the part isn't at the origin)."""
    p, _ = trimesh.sample.sample_surface(mesh, 200000)
    c0 = mesh.centroid
    z = p[:, 2]; r = np.hypot(p[:, 0] - c0[0], p[:, 1] - c0[1])
    m = (z >= zlo) & (z < zhi) & (r >= rlo) & (r < rhi)
    x, y = p[m, 0], p[m, 1]
    A = np.c_[2 * x, 2 * y, np.ones(len(x))]; b = x * x + y * y
    cx, cy, _ = np.linalg.lstsq(A, b, rcond=None)[0]
    return cx, cy

src = trimesh.load("spike/source_bezel.stl", force="mesh")
reb = trimesh.load("spike/outputs_bezel/assembly.stl", force="mesh")
diag = float(np.linalg.norm(src.bounds[1] - src.bounds[0]))

def dev(a, b, k):
    p, _ = trimesh.sample.sample_surface(a, k); _, d, _ = trimesh.proximity.closest_point(b, p); return d

def gate(s, r, label):
    best = None
    for deg in range(0, 360, 15):                          # coarse 15 deg
        R = trimesh.transformations.rotation_matrix(np.radians(deg), [0, 0, 1])
        rr = r.copy(); rr.apply_transform(R)
        rms = np.sqrt((dev(rr, s, 3000) ** 2).mean())
        if best is None or rms < best[1]: best = (deg, rms)
    for deg in [best[0] + d for d in (-10, -5, 5, 10)]:    # refine
        R = trimesh.transformations.rotation_matrix(np.radians(deg), [0, 0, 1])
        rr = r.copy(); rr.apply_transform(R)
        rms = np.sqrt((dev(rr, s, 3000) ** 2).mean())
        if rms < best[1]: best = (deg, rms)
    R = trimesh.transformations.rotation_matrix(np.radians(best[0]), [0, 0, 1])
    rr = r.copy(); rr.apply_transform(R)
    d = np.concatenate([dev(rr, s, 25000), dev(s, rr, 25000)])
    rms = np.sqrt((d ** 2).mean())
    print(f"{label}: phase {best[0]:3d}  rms {rms:.3f}mm ({100*rms/diag:.3f}%)  "
          f"p95 {np.percentile(d,95):.2f}  max {d.max():.2f}", flush=True)

s1, r1 = src.copy(), reb.copy()
for m in (s1, r1):
    c = m.centroid.copy(); m.apply_translation([-c[0], -c[1], -m.bounds[0, 2]])
gate(s1, r1, "CENTROID")

cx, cy = fit_axis(src, 20, 50, 60, 68)
off = np.hypot(cx - src.centroid[0], cy - src.centroid[1])
print(f"  src bore-axis vs centroid offset = {off:.3f} mm", flush=True)
s2, r2 = src.copy(), reb.copy()
for m in (s2, r2):
    ax, ay = fit_axis(m, 20, 50, 60, 68)
    m.apply_translation([-ax, -ay, -m.bounds[0, 2]])
gate(s2, r2, "BORE-AXIS")
