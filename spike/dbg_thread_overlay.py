"""Overlay source vs rebuild thread profile (outer radius vs z) at several angles, after the
gate's rigid phase alignment. Reveals what's 'off': crest z-positions (phase), crest spacing
(pitch), and crest/valley shape (profile)."""
import numpy as np, trimesh, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt

src = trimesh.load("spike/source_bezel.stl", force="mesh")
reb = trimesh.load("spike/outputs_bezel/assembly.stl", force="mesh")
for m in (src, reb):
    m.apply_translation([-m.centroid[0], -m.centroid[1], -m.bounds[0, 2]])
# rigid phase align (thread band)
ps, _ = trimesh.sample.sample_surface(src, 80000); zs = ps[:, 2]
band = ps[(zs >= 19) & (zs < 53)]
best = None
for deg in range(0, 360, 6):
    R = trimesh.transformations.rotation_matrix(np.radians(deg), [0, 0, 1])
    rr = reb.copy(); rr.apply_transform(R)
    _, d, _ = trimesh.proximity.closest_point(rr, band[::6])
    r = np.sqrt((d ** 2).mean())
    if best is None or r < best[1]: best = (deg, r)
reb.apply_transform(trimesh.transformations.rotation_matrix(np.radians(best[0]), [0, 0, 1]))
print("phase", best[0])

def prof(mesh, ang, dang=3.0, z0=17, z1=54, nz=80):
    p, _ = trimesh.sample.sample_surface(mesh, 700000)
    a = np.degrees(np.arctan2(p[:, 1], p[:, 0])) % 360
    dd = np.abs(((a - ang + 180) % 360) - 180)
    z = p[:, 2]; r = np.hypot(p[:, 0], p[:, 1])
    m = (dd < dang) & (z >= z0) & (z < z1) & (r > 64)
    zz, rr = z[m], r[m]
    zg = np.linspace(z0, z1, nz); rg = np.full(nz, np.nan)
    for i in range(nz):
        s = (zz >= zg[i] - (z1 - z0) / nz) & (zz < zg[i] + (z1 - z0) / nz)
        if s.sum() > 2: rg[i] = np.percentile(rr[s], 90)   # outer (crest) radius
    return zg, rg

angles = [0, 60, 120, 240]
fig, axes = plt.subplots(1, len(angles), figsize=(4.2 * len(angles), 6), sharey=True)
for ax, ang in zip(axes, angles):
    zg, rs = prof(src, ang); _, rb = prof(reb, ang)
    ax.plot(rs, zg, color="#d9822b", lw=1.8, label="source")
    ax.plot(rb, zg, color="#2b7fd9", lw=1.4, ls="--", label="rebuild")
    ax.axvline(71.5, color="#999", lw=.6, ls=":"); ax.axvline(65.5, color="#999", lw=.6, ls=":")
    ax.set_title(f"angle {ang}°"); ax.set_xlabel("outer radius (mm)"); ax.grid(alpha=.25)
    ax.set_xlim(64, 73)
axes[0].set_ylabel("z (mm)"); axes[0].legend(loc="upper left", fontsize=8)
fig.suptitle(f"BEZEL thread profile — SOURCE vs REBUILD (radius vs z, phase {best[0]}°)  [crest 71.5 / root 65.5 dotted]")
plt.tight_layout(); plt.savefig("spike/dbg_thread_overlay.png", dpi=120)
# quantify crest z-positions per angle
print("crest z-positions (local maxima of radius), src vs reb:")
for ang in angles:
    zg, rs = prof(src, ang); _, rb = prof(reb, ang)
    def crests(z, r):
        r = np.nan_to_num(r, nan=64); idx = [i for i in range(2, len(r) - 2)
              if r[i] > 69 and r[i] >= r[i-1] and r[i] >= r[i+1] and r[i] > r[i-2] and r[i] > r[i+2]]
        return [round(float(z[i]), 1) for i in idx]
    print(f"  ang {ang:3d}: src {crests(zg,rs)}  reb {crests(zg,rb)}")
print("wrote spike/dbg_thread_overlay.png")
