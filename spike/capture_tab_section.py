"""Cut the model in half THROUGH a tab (a plane containing the Z axis at the tab center) and trace
the real surface outline — the 'path' you'd see sawing the part in half. Overlays SOURCE vs REBUILD
in the (radius, z) plane. This is the true section, not a sampled envelope. Run:
PYTHONUTF8=1 python -u spike/capture_tab_section.py"""
import os, numpy as np, trimesh, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))


def load(path):
    m = trimesh.load(path, force="mesh")
    p, _ = trimesh.sample.sample_surface(m, 300000, seed=0); c0 = m.centroid
    z = p[:, 2]; r = np.hypot(p[:, 0] - c0[0], p[:, 1] - c0[1])
    s = (z >= 20) & (z < 50) & (r >= 60) & (r < 68)
    x, y = p[s, 0], p[s, 1]; A = np.c_[2 * x, 2 * y, np.ones(len(x))]; b = x * x + y * y
    cx, cy, _ = np.linalg.lstsq(A, b, rcond=None)[0]
    m.apply_translation([-cx, -cy, -m.bounds[0, 2]]); return m


def tab_angle_near0(m):
    p, _ = trimesh.sample.sample_surface(m, 2000000, seed=1)
    z = p[:, 2]; r = np.hypot(p[:, 0], p[:, 1]); a = np.degrees(np.arctan2(p[:, 1], p[:, 0])) % 360
    nb = 360; rg = np.full(nb, np.nan); s = (z >= 4) & (z < 9) & (r > 69)
    for i in range(nb):
        b2 = s & (a >= i) & (a < i + 1)
        if b2.sum() > 1: rg[i] = np.percentile(r[b2], 95)
    base = np.nanpercentile(rg, 40); above = np.nan_to_num(rg, nan=base) > base + 0.6
    # tab nearest 0deg: among above-threshold runs, pick the run whose center is closest to 0/360
    idx = np.where(above)[0]
    if not len(idx): return 0.0
    # group into runs
    runs = []; run = [idx[0]]
    for k in idx[1:]:
        if k - run[-1] <= 2: run.append(k)
        else: runs.append(run); run = [k]
    runs.append(run)
    cents = [(np.mean(rn)) for rn in runs]
    cents = [c if c < 180 else c - 360 for c in cents]
    return float(min(cents, key=abs))


def section_rz(m, ang_deg):
    """Plane through Z axis at ang_deg; return (r_signed, z) segments on the tab side (r>0)."""
    ph = np.radians(ang_deg)
    normal = np.array([-np.sin(ph), np.cos(ph), 0.0])          # plane normal: perpendicular to radial
    segs = trimesh.intersections.mesh_plane(m, plane_normal=normal, plane_origin=[0, 0, 0])
    if segs is None or len(segs) == 0: return []
    rad = np.array([np.cos(ph), np.sin(ph), 0.0])
    out = []
    for s in segs:                                            # s: (2,3)
        rs = s @ rad; zs = s[:, 2]
        if rs.mean() > 0: out.append((rs, zs))                # keep the tab-side half
    return out


src = load(os.path.join(HERE, "source_bezel.stl")); reb = load(os.path.join(HERE, "outputs_bezel", "assembly.stl"))
asrc = tab_angle_near0(src); areb = tab_angle_near0(reb)
print(f"slicing SOURCE @ {asrc:.1f}deg, REBUILD @ {areb:.1f}deg")

fig, ax = plt.subplots(figsize=(7.5, 8))
for m, ang, col, lab in [(src, asrc, "#d9822b", "SOURCE"), (reb, areb, "#2b7fd9", "REBUILD")]:
    segs = section_rz(m, ang)
    first = True
    for rs, zs in segs:
        ax.plot(rs, zs, color=col, lw=1.1, label=(lab if first else None)); first = False
ax.set_xlim(63, 76); ax.set_ylim(0, 20)
ax.axvline(73.5, color="#bbb", lw=.6, ls=":"); ax.set_xlabel("radius (mm)"); ax.set_ylabel("z (mm)")
ax.set_title("TAB SECTION (model cut in half through the tab)  source vs rebuild")
ax.legend(); ax.grid(alpha=.3); ax.set_aspect("equal")
plt.tight_layout(); plt.savefig(os.path.join(HERE, "capture_tab_section.png"), dpi=130)
print("wrote spike/capture_tab_section.png")
# zoom on the tab
ax.set_xlim(71, 75.5); ax.set_ylim(2, 10)
plt.savefig(os.path.join(HERE, "capture_tab_section_zoom.png"), dpi=140)
print("wrote spike/capture_tab_section_zoom.png")
