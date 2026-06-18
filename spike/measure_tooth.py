"""Unwrap the thread band into ONE pitch and report the measured tooth profile (radius vs axial
position within a pitch). Reveals the asymmetric flank widths so the swept tooth is built from data,
not a guess. Plots source vs current rebuild. Run: PYTHONUTF8=1 python -u spike/measure_tooth.py"""
import os, numpy as np, trimesh, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))


def load(path):
    m = trimesh.load(path, force="mesh")
    p, _ = trimesh.sample.sample_surface(m, 300000); c = m.centroid
    z = p[:, 2]; r = np.hypot(p[:, 0] - c[0], p[:, 1] - c[1])
    s = (z >= 20) & (z < 50) & (r >= 60) & (r < 68)
    x, y = p[s, 0], p[s, 1]; A = np.c_[2 * x, 2 * y, np.ones(len(x))]; b = x * x + y * y
    cx, cy, _ = np.linalg.lstsq(A, b, rcond=None)[0]
    m.apply_translation([-cx, -cy, -m.bounds[0, 2]]); return m


def tooth(m):
    p, _ = trimesh.sample.sample_surface(m, 1500000)
    z = p[:, 2]; r = np.hypot(p[:, 0], p[:, 1]); a = np.degrees(np.arctan2(p[:, 1], p[:, 0])) % 360
    band = (z >= 22) & (z < 48) & (r > 64.2)
    zz, aa, rr = z[band], a[band], r[band]
    cr = rr > 70.0                                   # crest points -> fit helix rate by clustering u
    best = (1e9, None)
    for rate in np.arange(28.0, 33.0, 0.02):
        u = np.radians((aa[cr] + rate * zz[cr]) % 360)
        R = np.hypot(np.cos(u).mean(), np.sin(u).mean())
        if 1 - R < best[0]: best = (1 - R, rate)
    rate = best[1]; pitch = 360.0 / rate
    # align so the crest sits mid-pitch
    uc = ((aa[cr] + rate * zz[cr]) % 360)
    shift = np.degrees(np.arctan2(np.sin(np.radians(uc)).mean(), np.cos(np.radians(uc)).mean())) % 360
    u = ((aa + rate * zz - shift + 180) % 360) / rate     # axial mm within pitch, crest near pitch/2
    nb = 70; ug = np.linspace(0, pitch, nb); prof = np.full(nb, np.nan)
    for i in range(nb):
        s = (u >= ug[i] - pitch / nb) & (u < ug[i] + pitch / nb)
        if s.sum() > 5: prof[i] = np.percentile(rr[s], 88)
    return ug, prof, pitch, rate


def flanks(ug, prof):
    r = np.nan_to_num(prof, nan=np.nanmin(prof)); ipk = int(np.nanargmax(prof)); pk = prof[ipk]
    root = np.nanpercentile(prof, 12); mid = (root + pk) / 2
    # crest width at 90% height; rising/falling flank widths between root+0.5 and crest-0.3
    hi = pk - 0.4 * (pk - root)
    above = ug[r >= hi]; crestw = (above.max() - above.min()) if len(above) > 1 else 0
    lo = root + 0.15 * (pk - root)
    left = ug[(r >= lo) & (ug < ug[ipk])]; right = ug[(r >= lo) & (ug > ug[ipk])]
    risew = (ug[ipk] - left.min()) if len(left) else 0
    fallw = (right.max() - ug[ipk]) if len(right) else 0
    return dict(peak=round(pk, 2), root=round(root, 2), crest_w=round(crestw, 2),
                rise_w=round(risew, 2), fall_w=round(fallw, 2), apex_u=round(ug[ipk], 2))


src = load(os.path.join(HERE, "source_bezel.stl")); ugs, ps, pit_s, rate_s = tooth(src)
print(f"SOURCE pitch={pit_s:.3f} rate={rate_s:.2f}  flanks={flanks(ugs, ps)}")
try:
    reb = load(os.path.join(HERE, "outputs_bezel", "assembly.stl")); ugr, pr, pit_r, rate_r = tooth(reb)
    print(f"REBUILD pitch={pit_r:.3f} rate={rate_r:.2f}  flanks={flanks(ugr, pr)}")
except Exception as e:
    ugr = pr = None; print("rebuild skip:", e)

plt.figure(figsize=(7, 5))
plt.plot(ugs, ps, "-o", color="#d9822b", ms=3, label=f"source (pitch {pit_s:.2f})")
if pr is not None: plt.plot(ugr, pr, "--s", color="#2b7fd9", ms=3, label=f"rebuild (pitch {pit_r:.2f})")
plt.axhline(71.3, color="#999", lw=.6, ls=":"); plt.axhline(65.5, color="#999", lw=.6, ls=":")
plt.xlabel("axial position within one pitch (mm)"); plt.ylabel("outer radius (mm)")
plt.title("Thread TOOTH unwrapped — source vs rebuild  [crest 71.3 / root 65.5 dotted]")
plt.legend(); plt.grid(alpha=.3); plt.tight_layout()
plt.savefig(os.path.join(HERE, "measure_tooth.png"), dpi=120)
print("wrote spike/measure_tooth.png")
