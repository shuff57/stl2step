"""Fast thread-zone metric: phase-search, then source->rebuild rms over z17..54, plus the crest
match at the top (z47-52) and bottom (z18-22) bands where the fade was eating the crest."""
import numpy as np, trimesh
src = trimesh.load("spike/source_bezel.stl", force="mesh")
reb = trimesh.load("spike/outputs_bezel/assembly.stl", force="mesh")
for m in (src, reb): m.apply_translation([-m.centroid[0], -m.centroid[1], -m.bounds[0, 2]])
ps, _ = trimesh.sample.sample_surface(src, 120000); zs = ps[:, 2]
band = ps[(zs >= 17) & (zs < 54)]
best = None
for deg in range(0, 360, 9):
    R = trimesh.transformations.rotation_matrix(np.radians(deg), [0, 0, 1])
    rr = reb.copy(); rr.apply_transform(R)
    _, d, _ = trimesh.proximity.closest_point(rr, band[::4])
    r = np.sqrt((d ** 2).mean())
    if best is None or r < best[1]: best = (deg, r)
R = trimesh.transformations.rotation_matrix(np.radians(best[0]), [0, 0, 1])
reb.apply_transform(R)
_, d, _ = trimesh.proximity.closest_point(reb, band)
zb = band[:, 2]
def bandrms(lo, hi):
    m = (zb >= lo) & (zb < hi); return np.sqrt((d[m] ** 2).mean()) if m.sum() else float("nan")
print(f"phase {best[0]:3d}  z17-54 rms {np.sqrt((d**2).mean()):.3f}  p95 {np.percentile(d,95):.2f}  "
      f"| bot z18-22 {bandrms(18,22):.2f}  mid z24-45 {bandrms(24,45):.2f}  top z47-52 {bandrms(47,52):.2f}")
print(f"  zmax(reb)={reb.bounds[1,2]:.2f}")
