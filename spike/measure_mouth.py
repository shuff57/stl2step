"""Honest mouth-region surface check (the gate passing 11/11 does NOT mean 1:1). Sample source surface
points and measure nearest distance to the reb surface, split by z band. The mouth (z<14) is where the
reb is currently a closed filled collar vs the real open trough + notches + lip — expect a real gap there.
Body band (z>=16) should stay ~sub-mm.

Run: PYTHONUTF8=1 python -u spike/measure_mouth.py [reb.stl]
"""
import os, sys, numpy as np, trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
src = trimesh.load(os.path.join(HERE, "source_intake.stl"), force="mesh")
reb = trimesh.load(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "outputs_reb", "reb.stl"), force="mesh")
for mm in (src, reb):
    mm.apply_translation([-(mm.bounds[:, 0].mean()), -(mm.bounds[:, 1].mean()), -mm.bounds[0, 2]])

pts, _ = trimesh.sample.sample_surface(src, 60000, seed=0)
d = trimesh.proximity.closest_point(reb, pts)[1]
z = pts[:, 2]
print(f"{'z band':>12} {'n':>7} {'median':>8} {'p95':>7} {'max':>7} {'cover@2mm':>10}")
for lo, hi in [(0, 14), (14, 30), (30, 80), (80, 130), (130, 157), (0, 157)]:
    sel = (z >= lo) & (z < hi)
    if sel.sum() == 0: continue
    dd = d[sel]
    print(f"{f'{lo}-{hi}':>12} {sel.sum():>7} {np.median(dd):8.2f} {np.percentile(dd,95):7.2f} "
          f"{dd.max():7.2f} {100*np.mean(dd<2.0):9.1f}%")
