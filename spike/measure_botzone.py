"""Fast bottom-zone metric: phase-search then source->rebuild rms over z0..18 (rim/bore lead-in)."""
import numpy as np, trimesh
src = trimesh.load("spike/source_bezel.stl", force="mesh")
reb = trimesh.load("spike/outputs_bezel/assembly.stl", force="mesh")
for m in (src, reb): m.apply_translation([-m.centroid[0], -m.centroid[1], -m.bounds[0, 2]])
ps, _ = trimesh.sample.sample_surface(src, 120000); zs = ps[:, 2]
band = ps[(zs >= 0) & (zs < 18)]
best = None
for deg in range(0, 360, 12):
    R = trimesh.transformations.rotation_matrix(np.radians(deg), [0, 0, 1])
    rr = reb.copy(); rr.apply_transform(R)
    _, d, _ = trimesh.proximity.closest_point(rr, band[::5])
    r = np.sqrt((d ** 2).mean())
    if best is None or r < best[1]: best = (deg, r)
reb.apply_transform(trimesh.transformations.rotation_matrix(np.radians(best[0]), [0, 0, 1]))
_, d, _ = trimesh.proximity.closest_point(reb, band)
zb = band[:, 2]
def br(lo, hi):
    m = (zb >= lo) & (zb < hi); return np.sqrt((d[m] ** 2).mean()) if m.sum() else float("nan")
print(f"z0-18 rms {np.sqrt((d**2).mean()):.3f}  | z0-6 {br(0,6):.2f}  z6-12 {br(6,12):.2f}  z12-18 {br(12,18):.2f}")
