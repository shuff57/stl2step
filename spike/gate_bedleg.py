"""gate_bedleg.py — fast KD-tree both-direction surface gate (dense point clouds), per-band, vs scan."""
import os, numpy as np, trimesh, json
from scipy.spatial import cKDTree
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = r"C:/Users/shuff/Nextcloud/HuffPalmer-PC-2/3D Designs/bed frame idea/bed leg.stl"
REB = os.path.join(HERE, "bedleg_reb.stl")
P = json.load(open(os.path.join(HERE, "bedleg_params.json")))

src = trimesh.load(SRC, force="mesh")
reb = trimesh.load(REB, force="mesh")
reb.apply_translation([P["cx"], P["cy"], 0.0])

N = 1_500_000
ps, _ = trimesh.sample.sample_surface(src, N, seed=0)
pr, _ = trimesh.sample.sample_surface(reb, N, seed=1)
ts, tr = cKDTree(ps), cKDTree(pr)
d_sr, _ = tr.query(ps)   # src->reb : missing surface (point->cloud NN, ~0.2mm float at this density)
d_rs, _ = ts.query(pr)   # reb->src : phantom surface
for name, d in [("src->reb", d_sr), ("reb->src", d_rs)]:
    print(f"{name}: cov@1mm {100*(d<1).mean():5.2f}%  p95 {np.percentile(d,95):.2f}  p99 {np.percentile(d,99):.2f}  max {d.max():.2f}")
print("reb watertight:", reb.is_watertight, "| src vol", round(src.volume), "reb vol", round(reb.volume))

for lbl, pts, d in [("src->reb", ps, d_sr), ("reb->src", pr, d_rs)]:
    print(f"\nper-band {lbl} p99 / cov@1mm:")
    z = pts[:, 2]
    for z0 in range(0, 280, 20):
        s = (z >= z0) & (z < z0 + 20)
        if s.sum() < 50: continue
        dd = d[s]
        flag = "  <<<" if np.percentile(dd, 99) > 1.0 else ""
        print(f"  z{z0:3d}-{z0+20:3d}  p99 {np.percentile(dd,99):5.2f}  cov@1 {100*(dd<1).mean():5.1f}%{flag}")
