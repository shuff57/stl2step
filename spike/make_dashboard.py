"""Generate the reverse-engineering dashboard data: per-part coverage heatmap + overlay GLBs
+ parity stats. The heatmap colors the SOURCE surface by distance to the REBUILD
(green=matched, red>=tol = a feature the rebuild has NOT captured) — this IS the completeness
gate, made visual. Writes into spike/dash/ ; the static dash/index.html renders it.

Run: PYTHONUTF8=1 python spike/make_dashboard.py
"""
import os, json, time
import numpy as np
import trimesh

try:
    from scipy.spatial import cKDTree
    HAVE_SCIPY = True
except Exception:
    HAVE_SCIPY = False

HERE = os.path.dirname(os.path.abspath(__file__))
DASH = os.path.join(HERE, "dash")
os.makedirs(DASH, exist_ok=True)
TOL = 1.0          # mm coverage tolerance: deviation >= TOL reads as "uncaptured" (red)


def _center(m):
    """Canonical frame shared by source + rebuild: XY centre at origin, base at z=0."""
    c = m.bounds.mean(axis=0)
    m.apply_translation([-c[0], -c[1], -m.bounds[0][2]])
    return m


def centered_source(name):
    m = trimesh.load(os.path.join(HERE, f"source_{name}.stl"))
    if isinstance(m, trimesh.Scene):
        m = m.dump(concatenate=True)
    return _center(m)


def rebuild(name):
    m = trimesh.load(os.path.join(HERE, f"outputs_{name}", "assembly.stl"))
    if isinstance(m, trimesh.Scene):
        m = m.dump(concatenate=True)
    return _center(m)        # rebuild flange is z-centred; align base->0 like the source


def best_phase_deg(src, reb):
    """Coarse Z-rotation of the rebuild that best aligns it to the source (handles the
    bezel's rotational phase). Nearest-vertex mean distance, subsampled."""
    sv = src.vertices
    if len(sv) > 3000:
        sv = sv[np.random.default_rng(0).choice(len(sv), 3000, replace=False)]
    rv0 = reb.vertices
    best = (1e9, 0)
    for deg in range(0, 360, 4):
        a = np.radians(deg); c, s = np.cos(a), np.sin(a)
        rv = rv0.copy()
        rv[:, 0] = rv0[:, 0]*c - rv0[:, 1]*s
        rv[:, 1] = rv0[:, 0]*s + rv0[:, 1]*c
        if HAVE_SCIPY:
            d, _ = cKDTree(rv).query(sv)
        else:
            d = trimesh.proximity.ProximityQuery(
                trimesh.Trimesh(rv, reb.faces, process=False)).on_surface(sv)[1]
        m = float(d.mean())
        if m < best[0]:
            best = (m, deg)
    return best[1]


def heat_colors(d, tol):
    t = np.clip(d / tol, 0, 1)                 # 0 green -> 0.5 yellow -> 1 red
    r = np.clip(t * 2, 0, 1)
    g = np.clip(2 - t * 2, 0, 1)
    rgba = np.stack([r, g, np.zeros_like(t), np.ones_like(t)], axis=1)
    return (rgba * 255).astype(np.uint8)


def process(name):
    src = centered_source(name); reb = rebuild(name)
    phase = best_phase_deg(src, reb)
    reb.apply_transform(trimesh.transformations.rotation_matrix(np.radians(phase), [0, 0, 1]))

    # distances both directions
    d_src = trimesh.proximity.ProximityQuery(reb).on_surface(src.vertices)[1]   # source -> rebuild
    d_reb = trimesh.proximity.ProximityQuery(src).on_surface(reb.vertices)[1]   # rebuild -> source

    # heatmap = source colored by distance to rebuild (red = uncaptured by rebuild)
    heat = src.copy()
    heat.visual = trimesh.visual.ColorVisuals(heat, vertex_colors=heat_colors(d_src, TOL))
    heat.export(os.path.join(DASH, f"{name}_heat.glb"))
    src.export(os.path.join(DASH, f"{name}_src.glb"))
    reb.export(os.path.join(DASH, f"{name}_reb.glb"))

    diag = float(np.linalg.norm(src.bounds[1] - src.bounds[0]))
    alld = np.concatenate([d_src, d_reb])
    stats = {
        "phase_deg": phase,
        "rms_pct": round(float(np.sqrt((alld**2).mean())) / diag * 100, 3),
        "p95_pct": round(float(np.percentile(alld, 95)) / diag * 100, 3),
        "max_mm": round(float(alld.max()), 2),
        "coverage_pct": round(float((d_src < TOL).mean()) * 100, 1),   # % of source within tol
        "uncaptured_pct": round(float((d_src >= TOL).mean()) * 100, 1),
        "pass": bool(np.percentile(alld, 99) < TOL),
    }
    # features from spec.json if the extractor has run, else empty
    spec_p = os.path.join(HERE, f"spec_{name}.json")
    feats = []
    if os.path.exists(spec_p):
        feats = json.load(open(spec_p)).get("features", [])
    print(f"[{name}] phase={phase} cover={stats['coverage_pct']}% "
          f"uncaptured={stats['uncaptured_pct']}% max={stats['max_mm']}mm pass={stats['pass']}",
          flush=True)
    return {**stats, "features": feats}


data = {"tol_mm": TOL, "version": int(time.time()),
        "parts": {n: process(n) for n in ("bezel", "flange")}}
json.dump(data, open(os.path.join(DASH, "data.json"), "w"), indent=2)
print("wrote", os.path.join(DASH, "data.json"), flush=True)
