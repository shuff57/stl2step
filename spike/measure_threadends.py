"""Crest radius (max outer r over all angles, per z) vs z for SOURCE vs REBUILD across the whole
thread, z12..58 — reveals exactly how the thread STARTS (bottom) and RUNS OUT (top), which is where
the only >1mm residual lives. Run: PYTHONUTF8=1 python -u spike/measure_threadends.py"""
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


def crest_vs_z(m, z0=12, z1=58, nz=140):
    p, _ = trimesh.sample.sample_surface(m, 2500000, seed=1)
    z = p[:, 2]; r = np.hypot(p[:, 0], p[:, 1])
    zg = np.linspace(z0, z1, nz); cr = np.full(nz, np.nan)
    dz = (z1 - z0) / nz
    for i in range(nz):
        s = (z >= zg[i] - dz) & (z < zg[i] + dz) & (r > 64)
        if s.sum() > 20: cr[i] = np.percentile(r[s], 99)   # crest = near-max outer radius
    return zg, cr


src = load(os.path.join(HERE, "source_bezel.stl")); reb = load(os.path.join(HERE, "outputs_bezel", "assembly.stl"))
zs, cs = crest_vs_z(src); zr, cr = crest_vs_z(reb)
plt.figure(figsize=(9, 6))
plt.plot(cs, zs, color="#d9822b", lw=2, label="SOURCE crest")
plt.plot(cr, zr, "--", color="#2b7fd9", lw=2, label="REBUILD crest")
plt.axvline(71.3, color="#999", lw=.6, ls=":"); plt.axvline(65.5, color="#999", lw=.6, ls=":")
for zz in (18, 51): plt.axhline(zz, color="#ccc", lw=.5)
plt.xlabel("crest outer radius (mm)"); plt.ylabel("z (mm)"); plt.xlim(64, 72.5)
plt.title("THREAD crest radius vs z — SOURCE vs REBUILD (where it starts/runs out)")
plt.legend(); plt.grid(alpha=.3); plt.tight_layout()
plt.savefig(os.path.join(HERE, "measure_threadends.png"), dpi=120)
print("wrote spike/measure_threadends.png")
# numeric: where does full crest (>70.5) begin/end for each
def span(zg, cr, thr=70.5):
    full = zg[np.nan_to_num(cr) > thr]
    return (round(full.min(), 1), round(full.max(), 1)) if len(full) else (None, None)
print(f"SOURCE  full-crest z-span (>70.5): {span(zs, cs)}")
print(f"REBUILD full-crest z-span (>70.5): {span(zr, cr)}")
# crest radius at the end bands
for lab, zg, cr in [("SRC", zs, cs), ("REB", zr, cr)]:
    def at(z):
        i = int(np.argmin(np.abs(zg - z))); return round(float(np.nan_to_num(cr)[i]), 2)
    print(f"{lab} crest@z: 16={at(16)} 18={at(18)} 20={at(20)} 50={at(50)} 52={at(52)} 54={at(54)}")
