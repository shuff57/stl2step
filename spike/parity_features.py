"""Per-FEATURE parity: measure source and rebuild the SAME way on each design feature, so '1:1'
means every feature matches — not just a global RMS that passes while the part looks wrong.
Reusable for any turned+threaded part (the generalized acceptance gate). Writes dash/parity.json.

Run: PYTHONUTF8=1 python spike/parity_features.py
"""
import os, json, numpy as np, trimesh

HERE = os.path.dirname(os.path.abspath(__file__))


def load_centered(path):
    m = trimesh.load(path, force="mesh")
    # bore-axis center (reject the centroid bias from tabs/text)
    p, _ = trimesh.sample.sample_surface(m, 200000, seed=0); c0 = m.centroid
    z = p[:, 2]; r = np.hypot(p[:, 0] - c0[0], p[:, 1] - c0[1])
    s = (z >= 20) & (z < 50) & (r >= 60) & (r < 68)
    x, y = p[s, 0], p[s, 1]; A = np.c_[2 * x, 2 * y, np.ones(len(x))]; b = x * x + y * y
    cx, cy, _ = np.linalg.lstsq(A, b, rcond=None)[0]
    m.apply_translation([-cx, -cy, -m.bounds[0, 2]])
    return m


def feats(m):
    p, _ = trimesh.sample.sample_surface(m, 900000, seed=0)
    z = p[:, 2]; r = np.hypot(p[:, 0], p[:, 1]); a = np.degrees(np.arctan2(p[:, 1], p[:, 0])) % 360
    bb = m.bounds

    def offlug_outer(zc, dz=0.6, nb=36):           # median over angle-bin maxes -> rejects 4 lug bins
        s = (z >= zc - dz) & (z < zc + dz) & (r > 66)
        if s.sum() < 20: return np.nan
        aa, rr = a[s], r[s]; mx = [np.percentile(rr[(aa >= i*360/nb) & (aa < (i+1)*360/nb)], 95)
                                   for i in range(nb) if ((aa >= i*360/nb) & (aa < (i+1)*360/nb)).sum() > 2]
        return float(np.median(mx))

    def band(lo, hi, pct):
        s = (z >= lo) & (z < hi) & (r > 64)
        return float(np.percentile(r[s], pct)) if s.sum() > 20 else np.nan

    # rim flare slope z2-11, rim flat radius z14, wall root, thread crest
    zr = np.arange(2, 11, 1.0); rr = np.array([offlug_outer(zz) for zz in zr]); ok = ~np.isnan(rr)
    slope = float(np.polyfit(zr[ok], rr[ok], 1)[0]) if ok.sum() > 3 else np.nan

    # helix pitch: unwrap thread-band crest points, linear z vs theta (phase-fit per rate)
    s = (z >= 24) & (z < 48) & (r > 70.3); zz, aa = z[s], a[s]
    best = (1e9, np.nan)
    for rate in np.arange(28.0, 33.0, 0.05):
        pred = (-rate * zz) % 360; d = ((aa - pred + 180) % 360) - 180
        d -= np.median(d); res = float(np.sqrt((d ** 2).mean()))
        if res < best[0]: best = (res, rate)
    pitch = 360.0 / best[1] if best[1] == best[1] else np.nan

    # lug count + peak at z5-7
    nb = 180; pr = np.full(nb, np.nan)
    s = (z >= 5) & (z < 7) & (r > 69)
    for i in range(nb):
        b2 = s & (a >= i*360/nb) & (a < (i+1)*360/nb)
        if b2.sum() > 2: pr[i] = np.percentile(r[b2], 92)
    # count lugs as contiguous angular RUNS above threshold spanning >=2 bins (rejects 1-bin scan
    # noise spikes that made the count flip 4<->5 between runs); circular, split at a sub-threshold bin
    base = np.nanmedian(pr); above = np.nan_to_num(pr, nan=base) > base + 0.8
    clusters = 0
    if above.all():
        clusters = 1
    elif above.any():
        rolled = np.roll(above, -int(np.argmin(above))); runlen = 0
        for v in rolled:
            if v: runlen += 1
            else:
                if runlen >= 2: clusters += 1
                runlen = 0
        if runlen >= 2: clusters += 1
    lug_peak = float(np.nanmax(pr)) if np.isfinite(pr).any() else np.nan

    return {
        "rim_slope": slope, "rim_flat_r": offlug_outer(14), "wall_root_r": band(28, 46, 8),
        "crest_r": band(28, 46, 97), "pitch": pitch, "lug_count": clusters,
        "lug_peak_r": lug_peak, "height": float(bb[1, 2] - bb[0, 2]),
        "od": float(max(bb[1, 0] - bb[0, 0], bb[1, 1] - bb[0, 1])),
    }


# (label, key, tolerance, units)
ROWS = [("Rim flare slope", "rim_slope", 0.02, "/mm"), ("Rim flat radius", "rim_flat_r", 0.2, "mm"),
        ("Wall root radius", "wall_root_r", 0.3, "mm"), ("Thread crest radius", "crest_r", 0.3, "mm"),
        ("Thread pitch", "pitch", 0.3, "mm"), ("Lug count", "lug_count", 0.5, ""),
        ("Lug peak radius", "lug_peak_r", 0.3, "mm"), ("Overall height", "height", 0.3, "mm"),
        ("Outer diameter", "od", 0.4, "mm")]


def gate(src_path=None, reb_path=None, write_json=True):
    """Per-feature parity src vs reb. Wrapped in a function (NOT module-level) so `import parity_features`
    for load_centered/feats never triggers a read of a maybe-absent rebuild STL."""
    src = feats(load_centered(src_path or os.path.join(HERE, "source_bezel.stl")))
    reb = feats(load_centered(reb_path or os.path.join(HERE, "outputs_bezel", "assembly.stl")))
    table = []; npass = 0
    print(f"{'FEATURE':22} {'SOURCE':>9} {'REBUILD':>9} {'delta':>8}  TOL   PASS")
    for label, k, tol, u in ROWS:
        sv, rv = src[k], reb[k]; d = rv - sv; ok = abs(d) <= tol; npass += int(ok)
        print(f"{label:22} {sv:9.3f} {rv:9.3f} {d:+8.3f}  {tol:<4} {'OK' if ok else 'XX'}")
        table.append({"feature": label, "src": round(float(sv), 3), "reb": round(float(rv), 3),
                      "delta": round(float(d), 3), "tol": tol, "unit": u, "pass": bool(ok)})
    print(f"\n{npass}/{len(ROWS)} features within tolerance")
    if write_json:
        json.dump({"rows": table, "n_pass": int(npass), "n_total": len(ROWS)},
                  open(os.path.join(HERE, "dash", "parity.json"), "w"), indent=2)
        print("wrote dash/parity.json")
    return table, npass


if __name__ == "__main__":
    gate()
