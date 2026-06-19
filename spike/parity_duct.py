"""Per-FEATURE parity for the LOFTED DUCT: measure source vs rebuild identically on each duct feature.
All features are translation-invariant (spans, radii, gaps) so no alignment is needed. Mirrors
parity_flange.py. The bottom-mouth features (overall height, bbox at the ears) are expected to lag
until the mouth+clip-ears+lip are modeled — they make the residual explicit, like the bezel text row.

Run: PYTHONUTF8=1 python spike/parity_duct.py
"""
import os, json, numpy as np, trimesh

HERE = os.path.dirname(os.path.abspath(__file__))


def load_centered(path):
    m = trimesh.load(path, force="mesh")
    m.apply_translation([-(m.bounds[:, 0].mean()), -(m.bounds[:, 1].mean()), -m.bounds[0, 2]])
    return m


def fit_circle(pts):
    x, y = pts[:, 0], pts[:, 1]; A = np.c_[2 * x, 2 * y, np.ones(len(x))]; b = x * x + y * y
    cx, cy, c = np.linalg.lstsq(A, b, rcond=None)[0]
    return float(np.sqrt(c + cx * cx + cy * cy))


def span(m, z):
    segs = trimesh.intersections.mesh_plane(m, plane_normal=[0, 0, 1], plane_origin=[0, 0, z])
    if len(segs) == 0:
        return np.nan, np.nan
    p = np.vstack(segs)
    return float(p[:, 0].max() - p[:, 0].min()), float(p[:, 1].max() - p[:, 1].min())


def feats(m):
    bb = m.bounds; H = float(bb[1, 2] - bb[0, 2])
    # top circular port radius (outer loop at 0.95H)
    sec = m.section(plane_origin=[0, 0, 0.95 * H], plane_normal=[0, 0, 1]); P, _ = sec.to_2D()
    od = max(P.discrete, key=lambda d: trimesh.path.polygons.Polygon(d).area if len(d) > 3 else 0)
    port_R = fit_circle(od)
    # wall thickness: outer-inner radial gap (median over angle) at mid-height
    segs = trimesh.intersections.mesh_plane(m, plane_normal=[0, 0, 1], plane_origin=[0, 0, 0.5 * H])
    wall = np.nan
    if len(segs):
        p = np.vstack(segs)[:, :2]; c = p.mean(axis=0)
        r = np.hypot(p[:, 0] - c[0], p[:, 1] - c[1]); ang = np.degrees(np.arctan2(p[:, 1] - c[1], p[:, 0] - c[0])) % 360
        gaps = [np.ptp(np.sort(r[(ang >= i) & (ang < i + 12)])[[0, -1]]) if ((ang >= i) & (ang < i + 12)).sum() > 3 else np.nan
                for i in range(0, 360, 12)]
        wall = float(np.nanmedian(gaps))
    f = {"height": H, "port_R": port_R, "wall": wall,
         "bbox_x": float(bb[1, 0] - bb[0, 0]), "bbox_y": float(bb[1, 1] - bb[0, 1])}
    for frac in (0.4, 0.6, 0.8):                                # body cross-section span up the loft
        sx, sy = span(m, frac * H)
        f[f"width_{int(frac*100)}"] = sx; f[f"height_{int(frac*100)}"] = sy
    return f


# (label, key, tolerance, units) — module-level so reverse_engineer.py can import the gate
ROWS = [("Top port radius", "port_R", 0.5, "mm"), ("Wall thickness", "wall", 0.6, "mm"),
        ("Body width @40%", "width_40", 1.0, "mm"), ("Body height @40%", "height_40", 1.0, "mm"),
        ("Body width @60%", "width_60", 1.0, "mm"), ("Body height @60%", "height_60", 1.0, "mm"),
        ("Body width @80%", "width_80", 1.0, "mm"), ("Body height @80%", "height_80", 1.0, "mm"),
        ("Overall height", "height", 3.0, "mm"), ("Bbox X (incl. mouth)", "bbox_x", 2.0, "mm"),
        ("Bbox Y (incl. mouth)", "bbox_y", 2.0, "mm")]


def gate(src_path, reb_path):
    src = feats(load_centered(src_path)); reb = feats(load_centered(reb_path))
    table = []; npass = 0
    print(f"{'FEATURE':24} {'SOURCE':>9} {'REBUILD':>9} {'delta':>8}  TOL   PASS")
    for label, k, tol, u in ROWS:
        sv, rv = src[k], reb[k]; d = rv - sv; ok = bool(abs(d) <= tol); npass += int(ok)
        print(f"{label:24} {sv:9.3f} {rv:9.3f} {d:+8.3f}  {tol:<4} {'OK' if ok else 'XX'}")
        table.append({"feature": label, "src": round(float(sv), 3), "reb": round(float(rv), 3),
                      "delta": round(float(d), 3), "tol": tol, "unit": u, "pass": ok})
    print(f"\n{npass}/{len(ROWS)} features within tolerance")
    return table, npass


if __name__ == "__main__":
    table, npass = gate(os.path.join(HERE, "source_intake.stl"),
                        os.path.join(HERE, "outputs_reb", "reb.stl"))
    json.dump({"rows": table, "n_pass": int(npass), "n_total": len(ROWS)},
              open(os.path.join(HERE, "dash", "parity_duct.json"), "w"), indent=2)
    print("wrote dash/parity_duct.json")
