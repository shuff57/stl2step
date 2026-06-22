"""Refresh ONLY the bed-leg dashboard assets. Self-contained (doesn't trigger bezel/flange/duct
processing). Aligns src+reb on the circle-fit AXIS (bbox-center is skewed by the quarter cut), base z=0.
Run: PYTHONUTF8=1 python spike/_refresh_bedleg_dash.py"""
import os, json, time, shutil, numpy as np, trimesh
from scipy.spatial import cKDTree
HERE = os.path.dirname(os.path.abspath(__file__)); DASH = os.path.join(HERE, "dash"); TOL = 1.0
P = json.load(open(os.path.join(HERE, "bedleg_params.json")))
SRC = r"C:/Users/shuff/Nextcloud/HuffPalmer-PC-2/3D Designs/bed frame idea/bed leg.stl"

def heat_colors(d, tol):
    t = np.clip(d / tol, 0, 1)
    rgba = np.stack([np.clip(t*2,0,1), np.clip(2-t*2,0,1), np.zeros_like(t), np.ones_like(t)], 1)
    return (rgba * 255).astype(np.uint8)

# Stage the fresh analytic STEP where the dash's download link expects it (/outputs_reb/bedleg.step),
# so the download always matches this preview instead of a stale build.
os.makedirs(os.path.join(HERE, "outputs_reb"), exist_ok=True)
shutil.copy(os.path.join(HERE, "bedleg_reb.step"), os.path.join(HERE, "outputs_reb", "bedleg.step"))

src = trimesh.load(SRC, force="mesh")
src.apply_translation([-P["cx"], -P["cy"], -src.bounds[0, 2]])      # axis -> origin, base -> 0
reb = trimesh.load(os.path.join(HERE, "bedleg_reb.stl"), force="mesh")
reb.apply_translation([0, 0, -reb.bounds[0, 2]])                    # already axis-centred; base -> 0

# Distances via cKDTree on dense point clouds (the low-poly reb breaks trimesh's per-face proximity).
# NN point->cloud at ~0.3mm sample spacing is accurate to ~0.2mm — fine for a 1mm-tol heatmap + gate.
reb_cloud, _ = trimesh.sample.sample_surface(reb, 1_500_000, seed=9); tr = cKDTree(reb_cloud)
src_cloud, _ = trimesh.sample.sample_surface(src, 1_500_000, seed=9); ts = cKDTree(src_cloud)
d_src, _ = tr.query(src.vertices, workers=-1)                       # src vertices -> reb (heatmap colour)
heat = src.copy(); heat.visual = trimesh.visual.ColorVisuals(heat, vertex_colors=heat_colors(d_src, TOL))
heat.export(os.path.join(DASH, "bedleg_heat.glb"))
src.export(os.path.join(DASH, "bedleg_src.glb")); reb.export(os.path.join(DASH, "bedleg_reb.glb"))

diag = float(np.linalg.norm(src.bounds[1] - src.bounds[0]))
# GATE = AREA-sampled coverage both directions (uniform over the surface).
das, _ = tr.query(src_cloud, workers=-1); dar, _ = ts.query(reb_cloud, workers=-1)
area = np.concatenate([das, dar]); cov = float((area < TOL).mean()) * 100
picks, sep = [], diag * 0.05
for i in np.argsort(d_src)[::-1]:
    if d_src[i] < TOL: break
    p = src.vertices[i]
    if all(np.linalg.norm(p - src.vertices[j]) > sep for j in picks): picks.append(int(i))
    if len(picks) >= 6: break
stats = {"hotspots": [{"x": round(float(src.vertices[i][0]),2),"y": round(float(src.vertices[i][1]),2),
         "z": round(float(src.vertices[i][2]),2),"mm": round(float(d_src[i]),2)} for i in picks],
    "phase_deg": 0, "rms_pct": round(float(np.sqrt((area**2).mean()))/diag*100,3),
    "p95_pct": round(float(np.percentile(area,95))/diag*100,3), "max_mm": round(float(area.max()),2),
    "coverage_pct": round(cov,2), "uncaptured_pct": round(100-cov,2),
    "pass": bool(cov >= 99.0), "features": []}
dp = os.path.join(DASH, "data.json"); data = json.load(open(dp)) if os.path.exists(dp) else {"tol_mm": TOL, "parts": {}}
data["parts"]["bedleg"] = stats; data["version"] = int(time.time()); json.dump(data, open(dp, "w"), indent=2)
print(f"bedleg cover={stats['coverage_pct']}% uncaptured={stats['uncaptured_pct']}% max={stats['max_mm']}mm pass={stats['pass']}")
print("patched", dp)
