"""Unwrapped residual map: x=angle(0..360), y=z, color=source->rebuild distance.
The cleanest read of WHERE the bezel residual lives (text=one localized blob, lug=4 columns,
thread=diagonal stripes, rim edge=horizontal band)."""
import numpy as np, trimesh, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt

src = trimesh.load("spike/source_bezel.stl", force="mesh")
reb = trimesh.load("spike/outputs_bezel/assembly.stl", force="mesh")
for m in (src, reb):
    m.apply_translation([-m.centroid[0], -m.centroid[1], -m.bounds[0, 2]])

def dev(a, b, k):
    p, _ = trimesh.sample.sample_surface(a, k); _, d, _ = trimesh.proximity.closest_point(b, p); return d
best = None
for deg in range(0, 360, 6):
    R = trimesh.transformations.rotation_matrix(np.radians(deg), [0, 0, 1])
    rr = reb.copy(); rr.apply_transform(R)
    r = np.sqrt((dev(rr, src, 4000) ** 2).mean())
    if best is None or r < best[1]: best = (deg, r)
reb.apply_transform(trimesh.transformations.rotation_matrix(np.radians(best[0]), [0, 0, 1]))

p, _ = trimesh.sample.sample_surface(src, 250000)
_, d, _ = trimesh.proximity.closest_point(reb, p)
ang = np.degrees(np.arctan2(p[:, 1], p[:, 0])) % 360
z = p[:, 2]

nb_a, nb_z = 120, 80
grid = np.full((nb_z, nb_a), np.nan)
ai = np.clip((ang / 360 * nb_a).astype(int), 0, nb_a - 1)
zi = np.clip(((z - z.min()) / (z.max() - z.min()) * nb_z).astype(int), 0, nb_z - 1)
for a, zz, dd in zip(ai, zi, d):
    g = grid[zz, a]
    grid[zz, a] = dd if np.isnan(g) else max(g, dd)   # max dev per cell

fig, ax = plt.subplots(figsize=(12, 6))
im = ax.imshow(grid, origin="lower", aspect="auto", cmap="turbo", vmin=0, vmax=3.0,
               extent=[0, 360, z.min(), z.max()])
ax.set_xlabel("angle (deg)  [lugs nominally 0/90/180/270 in MODEL frame, rotated by phase]")
ax.set_ylabel("z (mm)"); ax.set_xticks(range(0, 361, 30))
ax.set_title(f"BEZEL unwrapped residual (max dev/cell)  phase {best[0]}deg  median {np.median(d):.2f} p95 {np.percentile(d,95):.2f}")
fig.colorbar(im, label="source->rebuild dist (mm)")
plt.tight_layout(); plt.savefig("spike/heatmap_unwrap.png", dpi=115)
# also print the worst (angle,z) bins
flat = [(grid[zz, a], a * 3, z.min() + zz * (z.max() - z.min()) / nb_z) for zz in range(nb_z) for a in range(nb_a) if not np.isnan(grid[zz, a])]
flat.sort(reverse=True)
print("wrote spike/heatmap_unwrap.png  phase", best[0])
print("worst cells (dev_mm, angle_deg, z_mm):")
for v, a, zz in flat[:12]:
    print(f"   {v:.2f}mm  ang={a:3d}  z={zz:.1f}")
