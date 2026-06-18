"""Ground-truth analysis of the SOURCE bezel tab — no shape assumptions. Produces:
  (1) angular radius scan at the rim to locate the 4 tabs + their individual heights,
  (2) a 2D HEIGHTFIELD r(Δangle, z) over one tab (the full surface, so we SEE the real shape),
  (3) cross-sections: r vs z at the tab center (meridian) and r vs Δangle at several z levels.
Run: PYTHONUTF8=1 python -u spike/analyze_tab.py"""
import os, numpy as np, trimesh, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))


def load_bore_centered(path):
    m = trimesh.load(path, force="mesh")
    p, _ = trimesh.sample.sample_surface(m, 300000, seed=0); c0 = m.centroid
    z = p[:, 2]; r = np.hypot(p[:, 0] - c0[0], p[:, 1] - c0[1])
    s = (z >= 20) & (z < 50) & (r >= 60) & (r < 68)               # clean wall band -> bore axis
    x, y = p[s, 0], p[s, 1]; A = np.c_[2 * x, 2 * y, np.ones(len(x))]; b = x * x + y * y
    cx, cy, _ = np.linalg.lstsq(A, b, rcond=None)[0]
    m.apply_translation([-cx, -cy, -m.bounds[0, 2]]); return m


m = load_bore_centered(os.path.join(HERE, "source_bezel.stl"))
p, _ = trimesh.sample.sample_surface(m, 3000000, seed=1)
z = p[:, 2]; r = np.hypot(p[:, 0], p[:, 1]); a = np.degrees(np.arctan2(p[:, 1], p[:, 0])) % 360

# --- (1) locate tabs: peak outer radius per 1deg bin in the tab z-band ---
def ring(z0, z1, nb=360, pct=95):
    s = (z >= z0) & (z < z1) & (r > 69)
    pr = np.full(nb, np.nan)
    for i in range(nb):
        b2 = s & (a >= i * 360 / nb) & (a < (i + 1) * 360 / nb)
        if b2.sum() > 1: pr[i] = np.percentile(r[b2], pct)
    return pr
rg = ring(4, 9)
base = np.nanpercentile(rg, 40)
above = np.nan_to_num(rg, nan=base) > base + 0.6
centers = []
if above.any():
    rolled_idx = int(np.argmin(above)); run = []
    for k in range(360):
        i = (rolled_idx + k) % 360
        if above[i]: run.append(i)
        elif run:
            ci = run[len(run) // 2]; centers.append((ci, round(float(np.nanmax(rg[run])), 2), len(run)))
            run = []
    if run: ci = run[len(run) // 2]; centers.append((ci, round(float(np.nanmax(rg[run])), 2), len(run)))
print(f"rim base r={base:.2f}; tabs (center_deg, peak_r, width_deg):")
for c in centers: print(f"   {c}")

# pick the tallest tab as the reference
ref = max(centers, key=lambda c: c[1])[0] if centers else 0
print(f"reference tab center = {ref} deg")

# --- (2) heightfield r(da, z) over the reference tab ---
da_all = ((a - ref + 180) % 360) - 180
win = (np.abs(da_all) < 14) & (z >= 0.5) & (z < 13)
daw, zw, rw = da_all[win], z[win], r[win]
nA, nZ = 56, 50; daE = np.linspace(-14, 14, nA + 1); zE = np.linspace(0.5, 13, nZ + 1)
H = np.full((nZ, nA), np.nan)
ai = np.clip(np.digitize(daw, daE) - 1, 0, nA - 1); zi = np.clip(np.digitize(zw, zE) - 1, 0, nZ - 1)
for j in range(nZ):
    for i in range(nA):
        sel = (ai == i) & (zi == j)
        if sel.sum() > 1: H[j, i] = np.percentile(rw[sel], 88)

fig = plt.figure(figsize=(15, 5))
ax0 = fig.add_subplot(1, 3, 1)
im = ax0.imshow(H, origin="lower", aspect="auto", extent=[-14, 14, 0.5, 13], cmap="viridis")
ax0.set_title(f"SOURCE tab heightfield r(Δang,z) @ {ref}°"); ax0.set_xlabel("Δangle (deg)"); ax0.set_ylabel("z (mm)")
plt.colorbar(im, ax=ax0, label="outer radius (mm)")

# --- (3a) meridian: r vs z at tab center (|da|<1.2) and OFF-tab (8<|da|<12) for reference ---
ax1 = fig.add_subplot(1, 3, 2)
zg = np.linspace(1, 13, 80)
for sel, lab, col in [((np.abs(daw) < 1.2), "tab center", "#d9822b"),
                      ((np.abs(daw) > 8) & (np.abs(daw) < 12), "off-tab rim", "#888")]:
    rr = np.full(len(zg), np.nan)
    for i, zz in enumerate(zg):
        s = sel & (np.abs(zw - zz) < 0.18)
        if s.sum() > 2: rr[i] = np.percentile(rw[s], 92)
    ax1.plot(rr, zg, color=col, lw=2, label=lab)
ax1.set_title("meridian r vs z"); ax1.set_xlabel("radius"); ax1.set_ylabel("z"); ax1.legend(); ax1.grid(alpha=.3)

# --- (3b) tangential: r vs da at z = 4,5,6,7,8 ---
ax2 = fig.add_subplot(1, 3, 3)
dag = np.linspace(-12, 12, 80)
for zc, col in zip([4, 5, 6, 7, 8], plt.cm.plasma(np.linspace(0, .85, 5))):
    rr = np.full(len(dag), np.nan)
    for i, dd in enumerate(dag):
        s = (np.abs(zw - zc) < 0.6) & (np.abs(daw - dd) < 0.4)
        if s.sum() > 2: rr[i] = np.percentile(rw[s], 90)
    ax2.plot(dag, rr, color=col, lw=1.6, label=f"z={zc}")
ax2.set_title("tangential r vs Δangle"); ax2.set_xlabel("Δangle (deg)"); ax2.set_ylabel("radius"); ax2.legend(); ax2.grid(alpha=.3)

plt.tight_layout(); plt.savefig(os.path.join(HERE, "analyze_tab.png"), dpi=120)
print("wrote spike/analyze_tab.png")

# numeric summary at tab center
zg = np.linspace(1, 13, 120); rc = np.full(len(zg), np.nan)
for i, zz in enumerate(zg):
    s = (np.abs(daw) < 1.5) & (np.abs(zw - zz) < 0.2)
    if s.sum() > 2: rc[i] = np.percentile(rw[s], 92)
ipk = int(np.nanargmax(rc)); print(f"tab apex: z={zg[ipk]:.2f} r={rc[ipk]:.2f}")
half = np.nanpercentile(rc, 30) + 0.5 * (rc[ipk] - np.nanpercentile(rc, 30))
zabove = zg[np.nan_to_num(rc) >= half]
print(f"z-extent at half-height: {zabove.min():.2f}..{zabove.max():.2f} (span {zabove.max()-zabove.min():.2f})")
