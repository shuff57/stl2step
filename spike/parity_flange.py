"""Per-FEATURE parity for the FLANGE: measure source and rebuild the SAME way on each design feature,
so '1:1' means every feature matches — not just a global coverage that can pass while a feature is
wrong (the notch was a 15deg arc passing global coverage at 98% while over-cutting the bore). Mirrors
parity_features.py (the bezel gate). Section-based, since angular sampling of the flange interior is
contaminated by the square plate edge + groove. Writes dash/parity_flange.json.

Run: PYTHONUTF8=1 python spike/parity_flange.py
"""
import os, json, numpy as np, trimesh

HERE = os.path.dirname(os.path.abspath(__file__))


def load_centered(path):
    """Center on the plate (x/y bbox midpoint), drop base to z=0 — same frame the dashboard uses."""
    m = trimesh.load(path, force="mesh")
    m.apply_translation([-(m.bounds[:, 0].mean()), -(m.bounds[:, 1].mean()), -m.bounds[0, 2]])
    return m


def plan_outline(m, zc, rlo=0, rhi=200):
    """XY points of the section at height zc, keeping segment endpoints in [rlo,rhi] radius."""
    segs = trimesh.intersections.mesh_plane(m, plane_normal=[0, 0, 1], plane_origin=[0, 0, zc])
    pts = []
    for s in segs:
        for p in s:
            r = np.hypot(p[0], p[1])
            if rlo <= r <= rhi:
                pts.append((p[0], p[1]))
    return np.array(pts) if pts else np.empty((0, 2))


def fit_circle(pts):
    x, y = pts[:, 0], pts[:, 1]
    A = np.c_[2 * x, 2 * y, np.ones(len(x))]; b = x * x + y * y
    cx, cy, c = np.linalg.lstsq(A, b, rcond=None)[0]
    return cx, cy, float(np.sqrt(c + cx * cx + cy * cy))


def notch_at(m, ang, zc):
    """Flat-wall depth (x in the notch frame) and y-width of the notch centered on `ang` at height zc."""
    a = np.radians(ang); c, s = np.cos(a), np.sin(a)
    p = plan_outline(m, zc, 68, 80)
    if len(p) == 0: return np.nan, np.nan
    xl = p[:, 0] * c + p[:, 1] * s          # rotate notch onto +x; xl = radial-ish, yl = tangential
    yl = -p[:, 0] * s + p[:, 1] * c
    m2 = (np.abs(yl) < 12) & (xl > 70) & (np.abs(np.degrees(np.arctan2(yl, xl))) < 12)
    if m2.sum() < 5: return np.nan, np.nan
    xl, yl = xl[m2], yl[m2]
    xmax = xl.max(); flat = yl[xl > xmax - 0.4]
    return float(xmax), float(flat.max() - flat.min()) if len(flat) > 1 else np.nan


def feats(m):
    bb = m.bounds
    # plate dims
    L, W, T = float(bb[1, 0] - bb[0, 0]), float(bb[1, 1] - bb[0, 1]), float(bb[1, 2] - bb[0, 2])
    # corner fillet R from the outline's MAX radius (robust — a least-squares fit on the short, faceted
    # corner arc is ill-conditioned). For a centered square plate the corner-diagonal max radius is
    # maxr = sqrt(2)*(half - R) + R, which inverts to R = (sqrt(2)*half - maxr)/(sqrt(2)-1).
    pc = plan_outline(m, T / 2, 70, 130)
    half = (L + W) / 4
    maxr = float(np.hypot(pc[:, 0], pc[:, 1]).max()) if len(pc) else np.nan
    cornR = (np.sqrt(2) * half - maxr) / (np.sqrt(2) - 1)
    # bore radius: min wall radius below the groove (z=2 plan ring), off the notches
    pb = plan_outline(m, 2.0, 68, 80)
    rb = np.hypot(pb[:, 0], pb[:, 1]) if len(pb) else np.array([np.nan])
    ang = np.degrees(np.arctan2(pb[:, 1], pb[:, 0])) % 90 if len(pb) else np.array([])
    off = (ang > 20) & (ang < 70) if len(ang) else np.array([], bool)   # away from notches @0/90/..
    bore_r = float(np.percentile(rb[off], 5)) if off.sum() > 10 else float(np.nanmin(rb))
    # groove peak: vertical section @22.5deg (off notches+holes), max wall radius + its z
    ph = np.radians(22.5); normal = [-np.sin(ph), np.cos(ph), 0.0]; rad = [np.cos(ph), np.sin(ph), 0.0]
    segs = trimesh.intersections.mesh_plane(m, plane_normal=normal, plane_origin=[0, 0, 0])
    gr, gz = [], []
    for sg in segs:
        rs = sg @ rad; zs = sg[:, 2]
        for rr, zz in zip(rs, zs):
            if 70 < rr < 78 and 0 < zz < T:
                gr.append(rr); gz.append(zz)
    gr, gz = np.array(gr), np.array(gz)
    if len(gr):
        gi = int(np.argmax(gr)); groove_peak_r, groove_peak_z = float(gr[gi]), float(gz[gi])
    else:
        groove_peak_r = groove_peak_z = np.nan
    # notches: depth (flat-wall x) + width at z=7.5; count = quadrants with a flat bump past the bore
    depths, widths, count = [], [], 0
    for a in (0, 90, 180, 270):
        d, w = notch_at(m, a, 7.5)
        if np.isfinite(d) and d > bore_r + 1.0:
            count += 1; depths.append(d); widths.append(w)
    notch_depth = float(np.median(depths)) if depths else np.nan
    notch_width = float(np.median([w for w in widths if np.isfinite(w)])) if widths else np.nan
    # corner holes: through-hole r + center (z=2, below counterbore) and counterbore r (z near top)
    hole_r, hole_pos, cb_r, cb_depth = [], [], [], []
    for sx in (-1, 1):
        for sy in (-1, 1):
            cxg, cyg = sx * 66.0, sy * 66.0
            ph2 = plan_outline(m, 2.0, 0, 200)
            near = ph2[np.hypot(ph2[:, 0] - cxg, ph2[:, 1] - cyg) < 8] if len(ph2) else np.empty((0, 2))
            if len(near) > 8:
                hx, hy, hr = fit_circle(near); hole_r.append(hr); hole_pos.append(np.hypot(hx, hy))
            pt = plan_outline(m, T - 0.5, 0, 200)              # near the top -> counterbore
            nt = pt[np.hypot(pt[:, 0] - cxg, pt[:, 1] - cyg) < 9] if len(pt) else np.empty((0, 2))
            if len(nt) > 8: cb_r.append(fit_circle(nt)[2])
    # counterbore depth: z where the hole radius steps from cb_r down to hole_r at the +x+y hole
    cxg, cyg = 66.0, 66.0; zdepth = np.nan
    if cb_r and hole_r:
        thr = (np.median(cb_r) + np.median(hole_r)) / 2
        for zc in np.arange(T - 0.2, 0, -0.2):
            pz = plan_outline(m, zc, 0, 200)
            nz = pz[np.hypot(pz[:, 0] - cxg, pz[:, 1] - cyg) < 9] if len(pz) else np.empty((0, 2))
            if len(nz) > 8 and fit_circle(nz)[2] < thr:
                zdepth = float(T - zc); break
    return {
        "plate_L": L, "plate_W": W, "plate_T": T, "corner_R": cornR, "bore_r": bore_r,
        "groove_peak_r": groove_peak_r, "groove_peak_z": groove_peak_z,
        "notch_count": count, "notch_depth": notch_depth, "notch_width": notch_width,
        "hole_r": float(np.median(hole_r)) if hole_r else np.nan,
        "hole_pos": float(np.median(hole_pos)) if hole_pos else np.nan,
        "cb_r": float(np.median(cb_r)) if cb_r else np.nan, "cb_depth": zdepth,
    }


# (label, key, tolerance, units) — module-level so reverse_engineer.py can import the gate
ROWS = [("Plate length", "plate_L", 0.3, "mm"), ("Plate width", "plate_W", 0.3, "mm"),
        ("Plate thickness", "plate_T", 0.2, "mm"), ("Corner fillet R", "corner_R", 0.5, "mm"),
        ("Bore radius", "bore_r", 0.3, "mm"), ("Groove peak radius", "groove_peak_r", 0.3, "mm"),
        ("Groove peak z", "groove_peak_z", 0.4, "mm"), ("Notch count", "notch_count", 0.5, ""),
        ("Notch depth (flat x)", "notch_depth", 0.4, "mm"), ("Notch width", "notch_width", 0.6, "mm"),
        ("Corner hole radius", "hole_r", 0.3, "mm"), ("Hole position r", "hole_pos", 0.5, "mm"),
        ("Counterbore radius", "cb_r", 0.4, "mm"), ("Counterbore depth", "cb_depth", 0.5, "mm")]


def gate(src_path, reb_path):
    """Measure src vs reb on every flange feature, print the table, return (rows, n_pass)."""
    src = feats(load_centered(src_path)); reb = feats(load_centered(reb_path))
    table = []; npass = 0
    print(f"{'FEATURE':22} {'SOURCE':>9} {'REBUILD':>9} {'delta':>8}  TOL   PASS")
    for label, k, tol, u in ROWS:
        sv, rv = src[k], reb[k]; d = rv - sv; ok = bool(abs(d) <= tol); npass += int(ok)
        print(f"{label:22} {sv:9.3f} {rv:9.3f} {d:+8.3f}  {tol:<4} {'OK' if ok else 'XX'}")
        table.append({"feature": label, "src": round(float(sv), 3), "reb": round(float(rv), 3),
                      "delta": round(float(d), 3), "tol": tol, "unit": u, "pass": ok})
    print(f"\n{npass}/{len(ROWS)} features within tolerance")
    return table, npass


if __name__ == "__main__":
    table, npass = gate(os.path.join(HERE, "source_flange.stl"),
                        os.path.join(HERE, "outputs_flange", "assembly.stl"))
    json.dump({"rows": table, "n_pass": int(npass), "n_total": len(ROWS)},
              open(os.path.join(HERE, "dash", "parity_flange.json"), "w"), indent=2)
    print("wrote dash/parity_flange.json")
