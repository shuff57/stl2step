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


def _center_port(m):
    """Center on the TOP circular port (xy) + base z. Used for the lofted DUCT: its bbox centroid is
    skewed by the (currently unmodeled) bottom mouth/clip-ears, so a bbox center would misalign the
    body; the port is the clean shared datum that aligns src and reb on the finished body."""
    T = m.bounds[1, 2] - m.bounds[0, 2]
    p = np.vstack(trimesh.intersections.mesh_plane(m, plane_normal=[0, 0, 1], plane_origin=[0, 0, m.bounds[0, 2] + 0.95 * T]))[:, :2]
    x, y = p[:, 0], p[:, 1]; A = np.c_[2 * x, 2 * y, np.ones(len(x))]; b = x * x + y * y
    cx, cy, _ = np.linalg.lstsq(A, b, rcond=None)[0]
    m.apply_translation([-cx, -cy, -m.bounds[0, 2]])
    return m


def centered_mesh(rel, mode="bbox"):
    m = trimesh.load(os.path.join(HERE, rel))
    if isinstance(m, trimesh.Scene):
        m = m.dump(concatenate=True)
    return _center_port(m) if mode == "port" else _center(m)   # canonical frame: XY centre, base z=0


# part -> (source mesh, rebuild mesh). "recon"/"duct" = AUTO-GENERATED reverse_engineer.py output.
PARTS = {
    "bezel":  ("source_bezel.stl",  os.path.join("outputs_bezel", "assembly.stl")),
    "flange": ("source_flange.stl", os.path.join("outputs_flange", "assembly.stl")),
    "recon":  ("source_bezel.stl",  os.path.join("outputs_reb", "reb.stl")),
    "duct":   ("source_intake.stl", os.path.join("outputs_reb", "duct.stl")),
}
CENTER_MODE = {"duct": "port"}                                  # parts that align on the port, not bbox


def best_phase_deg(src, reb):
    """Z-rotation of the rebuild that best aligns it to the source. A plain whole-part mean is
    near-degenerate for the bezel (thread-dominated, flat in phase) so it drifts and leaves the
    4-fold TABS visibly rotated. Instead register on the TAB band (sharp 4-fold datum) and let
    the THREAD band disambiguate the 90deg ambiguity -> stable, tab-aligned orientation."""
    rng = np.random.default_rng(0)
    sv = src.vertices
    z = sv[:, 2]; r = np.hypot(sv[:, 0], sv[:, 1])
    tabv = sv[(z > 3) & (z < 10) & (r > 72)]          # tabs + upper rim: strong 4-fold signal
    thrv = sv[(z > 20) & (z < 50) & (r > 67)]         # thread: breaks the 90deg ambiguity
    if len(tabv) == 0: tabv = sv                      # fallback (e.g. flange has no tabs)
    if len(tabv) > 2000: tabv = tabv[rng.choice(len(tabv), 2000, replace=False)]
    if len(thrv) > 2000: thrv = thrv[rng.choice(len(thrv), 2000, replace=False)]
    rv0 = reb.vertices
    best = (1e9, 0)
    for deg in range(0, 360, 2):
        a = np.radians(deg); c, s = np.cos(a), np.sin(a)
        rv = rv0.copy()
        rv[:, 0] = rv0[:, 0]*c - rv0[:, 1]*s
        rv[:, 1] = rv0[:, 0]*s + rv0[:, 1]*c
        if HAVE_SCIPY:
            tree = cKDTree(rv)
            td = float(tree.query(tabv)[0].mean())
            hd = float(tree.query(thrv)[0].mean())
        else:
            pq = trimesh.proximity.ProximityQuery(trimesh.Trimesh(rv, reb.faces, process=False))
            td = float(pq.on_surface(tabv)[1].mean()); hd = float(pq.on_surface(thrv)[1].mean())
        score = 3.0 * td + hd                          # tab-weighted: lock tabs, thread disambiguates
        if score < best[0]:
            best = (score, deg)
    return best[1]


def heat_colors(d, tol):
    t = np.clip(d / tol, 0, 1)                 # 0 green -> 0.5 yellow -> 1 red
    r = np.clip(t * 2, 0, 1)
    g = np.clip(2 - t * 2, 0, 1)
    rgba = np.stack([r, g, np.zeros_like(t), np.ones_like(t)], axis=1)
    return (rgba * 255).astype(np.uint8)


def process(name):
    mode = CENTER_MODE.get(name, "bbox")
    src = centered_mesh(PARTS[name][0], mode); reb = centered_mesh(PARTS[name][1], mode)
    phase = 0 if mode == "port" else best_phase_deg(src, reb)   # duct: saddle fixes clocking, no search
    reb.apply_transform(trimesh.transformations.rotation_matrix(np.radians(phase), [0, 0, 1]))

    # distances both directions
    d_src = trimesh.proximity.ProximityQuery(reb).on_surface(src.vertices)[1]   # source -> rebuild
    d_reb = trimesh.proximity.ProximityQuery(src).on_surface(reb.vertices)[1]   # rebuild -> source

    # heatmap = source colored by distance to rebuild (red = uncaptured by rebuild)
    heat = src.copy()
    heat.visual = trimesh.visual.ColorVisuals(heat, vertex_colors=heat_colors(d_src, TOL))
    heat.export(os.path.join(DASH, f"{name}_heat.glb"))
    src.export(os.path.join(DASH, f"{name}_src.glb"))
    reb.export(os.path.join(DASH, f"{name}_reb.glb"))           # STL-derived (khana export)

    diag = float(np.linalg.norm(src.bounds[1] - src.bounds[0]))
    alld = np.concatenate([d_src, d_reb])

    # top deviation hotspots -> dashboard pins. Greedy spatial spread so the 6 pins land on 6
    # different misses, not 6 vertices of the single worst patch. Coords are the centered-source
    # frame (same as *_heat.glb), so they line up under the viewer's root group.
    picks = []
    sep = diag * 0.05
    for i in np.argsort(d_src)[::-1]:
        if d_src[i] < TOL:
            break                                  # only pin real misses (>= tol)
        p = src.vertices[i]
        if all(np.linalg.norm(p - src.vertices[j]) > sep for j in picks):
            picks.append(int(i))
        if len(picks) >= 6:
            break
    hotspots = [{"x": round(float(src.vertices[i][0]), 2), "y": round(float(src.vertices[i][1]), 2),
                 "z": round(float(src.vertices[i][2]), 2), "mm": round(float(d_src[i]), 2)} for i in picks]

    stats = {
        "hotspots": hotspots,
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
        "parts": {n: process(n) for n in ("bezel", "flange", "duct")}}
json.dump(data, open(os.path.join(DASH, "data.json"), "w"), indent=2)
print("wrote", os.path.join(DASH, "data.json"), flush=True)
