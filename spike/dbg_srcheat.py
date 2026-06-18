"""Color the SOURCE by source->rebuild distance (= what the rebuild FAILS to capture),
rendered TOP-down and front, so the angular/vertical distribution of the residual is visible.
Tells lugs (4 spots) apart from embossed text (one localized blob) vs a ring (rim/thread).
"""
import numpy as np, trimesh, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt, matplotlib.cm as cm
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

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

fc = src.triangles_center; _, d, _ = trimesh.proximity.closest_point(reb, fc)
norm = plt.Normalize(0, 3.0); cols = cm.turbo(norm(d))

fig = plt.figure(figsize=(13, 6.5))
for i, (elev, azim, ttl) in enumerate([(89, -90, "TOP (down +Z)  0deg=+X, 90deg=+Y"),
                                       (12, -90, "FRONT (-Y)")]):
    ax = fig.add_subplot(1, 2, i + 1, projection="3d")
    pc = Poly3DCollection(src.vertices[src.faces], facecolors=cols, linewidths=0)
    ax.add_collection3d(pc)
    b = src.bounds; ctr = (b[0] + b[1]) / 2; rng = (b[1] - b[0]).max() / 2
    ax.set_xlim(ctr[0] - rng, ctr[0] + rng); ax.set_ylim(ctr[1] - rng, ctr[1] + rng); ax.set_zlim(ctr[2] - rng, ctr[2] + rng)
    ax.view_init(elev=elev, azim=azim); ax.set_axis_off(); ax.set_title(ttl, fontsize=10)
    try: ax.set_box_aspect((1, 1, 1))
    except Exception: pass
m = cm.ScalarMappable(norm=norm, cmap="turbo"); m.set_array([])
fig.colorbar(m, ax=fig.axes, shrink=0.5, label="source->rebuild dist (mm)  [blue=0  red>=3]")
fig.suptitle(f"SOURCE colored by uncaptured deviation  (phase {best[0]}deg, median {np.median(d):.2f}mm p95 {np.percentile(d,95):.2f}mm)", fontsize=11)
plt.savefig("spike/heatmap_source.png", dpi=115, bbox_inches="tight")
print("wrote spike/heatmap_source.png  phase", best[0], "median %.2f p95 %.2f max %.2f" % (np.median(d), np.percentile(d, 95), d.max()))
