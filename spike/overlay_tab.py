"""Overlay SOURCE vs current REBUILD tab — meridian (r vs z at tab center) and tangential (r vs
Δangle at z6), both bore-centered identically. Shows exactly where the rebuild profile diverges
from the source. Run: PYTHONUTF8=1 python -u spike/overlay_tab.py"""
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


def tabframe(m):
    p, _ = trimesh.sample.sample_surface(m, 3000000, seed=1)
    z = p[:, 2]; r = np.hypot(p[:, 0], p[:, 1]); a = np.degrees(np.arctan2(p[:, 1], p[:, 0])) % 360
    # locate tallest tab
    nb = 360; rg = np.full(nb, np.nan); s = (z >= 4) & (z < 9) & (r > 69)
    for i in range(nb):
        b2 = s & (a >= i) & (a < i + 1)
        if b2.sum() > 1: rg[i] = np.percentile(r[b2], 95)
    ref = int(np.nanargmax(rg))
    da = ((a - ref + 180) % 360) - 180
    return z, r, da, ref


def meridian(z, r, da, dwid=1.5):
    zg = np.linspace(1, 12, 90); rr = np.full(len(zg), np.nan)
    sel = np.abs(da) < dwid
    for i, zz in enumerate(zg):
        s = sel & (np.abs(z - zz) < 0.16)
        if s.sum() > 2: rr[i] = np.percentile(r[s], 92)
    return zg, rr


def tang(z, r, da, zc, zwid=0.5):
    dg = np.linspace(-11, 11, 100); rr = np.full(len(dg), np.nan)
    sel = np.abs(z - zc) < zwid
    for i, dd in enumerate(dg):
        s = sel & (np.abs(da - dd) < 0.35)
        if s.sum() > 2: rr[i] = np.percentile(r[s], 90)
    return dg, rr


src = load(os.path.join(HERE, "source_bezel.stl")); reb = load(os.path.join(HERE, "outputs_bezel", "assembly.stl"))
zs, rs, das, refs = tabframe(src); zr, rr_, dar, refr = tabframe(reb)
print(f"source tab @ {refs}deg ; rebuild tab @ {refr}deg")

fig, ax = plt.subplots(1, 2, figsize=(13, 5.5))
zgs, ms = meridian(zs, rs, das); zgr, mr = meridian(zr, rr_, dar)
ax[0].plot(ms, zgs, color="#d9822b", lw=2.2, label="SOURCE")
ax[0].plot(mr, zgr, "--", color="#2b7fd9", lw=2.0, label="REBUILD")
ax[0].set_title("MERIDIAN  r vs z @ tab center"); ax[0].set_xlabel("radius (mm)"); ax[0].set_ylabel("z (mm)")
ax[0].legend(); ax[0].grid(alpha=.3)
dgs, ts = tang(zs, rs, das, 6); dgr, tr = tang(zr, rr_, dar, 6)
ax[1].plot(dgs, ts, color="#d9822b", lw=2.2, label="SOURCE")
ax[1].plot(dgr, tr, "--", color="#2b7fd9", lw=2.0, label="REBUILD")
ax[1].set_title("TANGENTIAL  r vs Δangle @ z6"); ax[1].set_xlabel("Δangle (deg)"); ax[1].set_ylabel("radius (mm)")
ax[1].legend(); ax[1].grid(alpha=.3)
plt.tight_layout(); plt.savefig(os.path.join(HERE, "overlay_tab.png"), dpi=120)
print("wrote spike/overlay_tab.png")
# numeric apex + widths
for lab, zg, mg, dg, tg in [("SRC", zgs, ms, dgs, ts), ("REB", zgr, mr, dgr, tr)]:
    ip = int(np.nanargmax(mg)); base = np.nanpercentile(mg, 25)
    th = base + 0.5 * (mg[ip] - base); zab = zg[np.nan_to_num(mg) >= th]
    tb = np.nanpercentile(tg, 20); tth = tb + 0.5 * (np.nanmax(tg) - tb); dab = dg[np.nan_to_num(tg) >= tth]
    print(f"{lab}: apex z={zg[ip]:.2f} r={mg[ip]:.2f} | z-halfspan {zab.max()-zab.min():.2f} | tang-halfwidth {dab.max()-dab.min():.2f}deg")
