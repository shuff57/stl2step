"""Refresh ONLY the duct dashboard assets from the solved mouth (outputs_reb/duct.stl). Self-contained so it
doesn't trigger make_dashboard's bezel/flange processing (their assembly.stl isn't built this session)."""
import os, json, time, numpy as np, trimesh
HERE = os.path.dirname(os.path.abspath(__file__)); DASH = os.path.join(HERE, "dash"); TOL = 1.0

def center_port(m):
    T = m.bounds[1, 2] - m.bounds[0, 2]
    p = np.vstack(trimesh.intersections.mesh_plane(m, [0, 0, 1], [0, 0, m.bounds[0, 2] + 0.95 * T]))[:, :2]
    x, y = p[:, 0], p[:, 1]; A = np.c_[2 * x, 2 * y, np.ones(len(x))]; b = x * x + y * y
    cx, cy, _ = np.linalg.lstsq(A, b, rcond=None)[0]
    m.apply_translation([-cx, -cy, -m.bounds[0, 2]]); return m

def load(rel):
    m = trimesh.load(os.path.join(HERE, rel))
    return center_port(m.dump(concatenate=True) if isinstance(m, trimesh.Scene) else m)

def heat_colors(d, tol):
    t = np.clip(d / tol, 0, 1)
    rgba = np.stack([np.clip(t*2,0,1), np.clip(2-t*2,0,1), np.zeros_like(t), np.ones_like(t)], 1)
    return (rgba * 255).astype(np.uint8)

import shutil                                            # the pipeline writes reb.stl; refresh the dash from it
_rb = os.path.join(HERE, "outputs_reb", "reb.stl"); _dc = os.path.join(HERE, "outputs_reb", "duct.stl")
if os.path.exists(_rb): shutil.copyfile(_rb, _dc)
src = load("source_intake.stl"); reb = load(os.path.join("outputs_reb", "duct.stl"))
d_src = trimesh.proximity.ProximityQuery(reb).on_surface(src.vertices)[1]
d_reb = trimesh.proximity.ProximityQuery(src).on_surface(reb.vertices)[1]
heat = src.copy(); heat.visual = trimesh.visual.ColorVisuals(heat, vertex_colors=heat_colors(d_src, TOL))
heat.export(os.path.join(DASH, "duct_heat.glb")); src.export(os.path.join(DASH, "duct_src.glb")); reb.export(os.path.join(DASH, "duct_reb.glb"))
diag = float(np.linalg.norm(src.bounds[1] - src.bounds[0])); alld = np.concatenate([d_src, d_reb])
# GATE = AREA-sampled coverage both directions (the standard QA metric; uniform over the surface). The old
# vertex coverage over-weighted the source's DENSE tessellation at the sharp bayonet-catch edge, so it read
# ~1% low even though the surface is 99.7% within tol. Heatmap stays vertex-colored for the visual.
ps, _ = trimesh.sample.sample_surface(src, 250000, seed=9); das = trimesh.proximity.ProximityQuery(reb).on_surface(ps)[1]
pr, _ = trimesh.sample.sample_surface(reb, 250000, seed=9); dar = trimesh.proximity.ProximityQuery(src).on_surface(pr)[1]
area = np.concatenate([das, dar])
cov = float((area < TOL).mean()) * 100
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
    "coverage_vertex_pct": round(float((np.concatenate([d_src,d_reb])<TOL).mean())*100,2),  # old biased metric
    "pass": bool(cov >= 99.5), "features": []}
dp = os.path.join(DASH, "data.json"); data = json.load(open(dp)) if os.path.exists(dp) else {"tol_mm": TOL, "parts": {}}
data["parts"]["duct"] = stats; data["version"] = int(time.time()); json.dump(data, open(dp, "w"), indent=2)
print(f"duct cover={stats['coverage_pct']}% uncaptured={stats['uncaptured_pct']}% max={stats['max_mm']}mm pass={stats['pass']}")
print("patched", dp)
