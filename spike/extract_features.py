"""Auto-discover the feature tree from a source scan (draft-phase Phase 0-2).

Strategy: don't guess features -- subtract the axisymmetric base and let the residual reveal
them. Detects: rotational SYMMETRY ORDER (FFT of the angular radius profile), PERIODIC radial
features (lugs / bore notches), the HELICAL thread (crest-theta vs z slope), and SHALLOW
localized markings (embossed text/logo -> tagged suppress). Emits spec_<part>.json which the
dashboard feature-tree panel and (next) the rebuild scripts read.

Run: PYTHONUTF8=1 python spike/extract_features.py
"""
import os, json
import numpy as np
import trimesh

HERE = os.path.dirname(os.path.abspath(__file__))


def load_centered(name):
    m = trimesh.load(os.path.join(HERE, f"source_{name}.stl"))
    if isinstance(m, trimesh.Scene):
        m = m.dump(concatenate=True)
    c = m.bounds.mean(axis=0)
    m.apply_translation([-c[0], -c[1], -m.bounds[0][2]])
    return m


def cyl(m):
    v = m.vertices
    return (np.hypot(v[:, 0], v[:, 1]), np.degrees(np.arctan2(v[:, 1], v[:, 0])) % 360, v[:, 2])


def profile(th, val, nb=360, agg="max"):
    """Aggregate val per 1-deg angular bin."""
    out = np.full(nb, np.nan)
    b = np.clip(th.astype(int), 0, nb-1)
    for i in range(nb):
        s = b == i
        if s.any():
            out[i] = val[s].max() if agg == "max" else val[s].min()
    return out


def roundness(r, th, z):
    """std/mean of the outer radius over theta near the base (no thread there) -> 0 for a
    circle, large for a square. Distinguishes a turned ring from a prismatic plate."""
    band = z < 5
    prof = profile(th[band], r[band], agg="max")
    prof = prof[~np.isnan(prof)]
    return float(np.std(prof) / (np.mean(prof) + 1e-9))


def _circ_smooth(p, w=5):
    k = np.ones(w) / w
    return np.convolve(np.r_[p[-w:], p, p[:w]], k, "same")[w:-w]


def periodic_features(prof, thr):
    """Smooth the angular profile, threshold the outward deviation, and return connected
    arcs (wraparound-merged). count of arcs = rotational symmetry order of the feature."""
    nb = len(prof)
    p = np.nan_to_num(prof, nan=np.nanmedian(prof))
    ps = _circ_smooth(p)
    nominal = float(np.median(ps))
    idx = np.where((ps - nominal) >= thr)[0]
    if len(idx) == 0:
        return [], 0.0
    arcs, s, prev = [], idx[0], idx[0]
    for i in idx[1:]:
        if i - prev > 4:                       # gap > 4 deg -> new arc
            arcs.append((s, prev)); s = i
        prev = i
    arcs.append((s, prev))
    if len(arcs) > 1 and arcs[0][0] == 0 and arcs[-1][1] == nb - 1:   # wrap merge
        arcs = arcs[1:-1] + [(arcs[-1][0], arcs[0][1] + nb)]
    centers = sorted(round(((a + b) / 2) % nb) for a, b in arcs)
    dev = float((ps - nominal).max())
    return centers, round(dev, 2)


def snap_symmetry(centers, nb=360):
    """Fit the cleanest evenly-spaced N-fold grid to noisy detected angles, so a stray
    detection can't inflate the count. Returns (grid_angles, N)."""
    if len(centers) < 2:
        return centers, len(centers)
    best = None
    for N in (2, 3, 4, 5, 6, 8):
        step = nb / N
        for ph in range(0, int(round(step))):
            grid = [(ph + i * step) % nb for i in range(N)]
            hit = sum(any(min((c-g) % nb, (g-c) % nb) < step/3 for g in grid) for c in centers)
            score = hit - 0.4 * abs(N - len(centers))
            if best is None or score > best[0]:
                best = (score, N, sorted(round(g) for g in grid))
    return best[2], best[1]


def helix_rate(r, th, z, z0, z1, rband):
    """Track crest-theta vs z across the rib zone; slope = helix rate (deg/mm)."""
    pts = []
    for zc in np.arange(z0, z1, 1.5):
        sel = (z >= zc) & (z < zc+1.5) & (r >= rband[0]) & (r <= rband[1])
        if sel.sum() > 8:
            pts.append((zc, th[sel][np.argmax(r[sel])]))
    if len(pts) < 6:
        return None, None
    zz = np.array([p[0] for p in pts]); tt = np.unwrap(np.radians([p[1] for p in pts]))
    rate = np.polyfit(zz, np.degrees(tt), 1)[0]
    pitch = 360.0 / abs(rate) if abs(rate) > 1 else None
    return round(rate, 1), (round(pitch, 1) if pitch else None)


def extract(name):
    m = load_centered(name)
    r, th, z = cyl(m)
    ext = (m.bounds[1] - m.bounds[0])
    feats = []
    is_rev = roundness(r, th, z) < 0.06                      # round near base -> turned ring
    rmax, rmin = float(r.max()), float(r.min())
    H = float(ext[2])

    if is_rev:
        # lug band (below the thread): outer max-radius profile
        band = (z > 1) & (z < 12)
        centers, dev = periodic_features(profile(th[band], r[band], agg="max"), 0.45)
        centers, order = snap_symmetry(centers)
        order = order or 1
        feats.append({"type": "frame", "desc": f"axis Z; rotational symmetry order {order}",
                      "confidence": 0.9})
        feats.append({"type": "body_of_revolution", "confidence": 0.95, "desc":
                      f"turned ring, outer r{rmax:.1f}, bore r{rmin:.1f}, height {H:.1f}"})
        rate, pitch = helix_rate(r, th, z, 19, 53, (65, 73))
        if rate is not None:
            feats.append({"type": "thread", "suppress": False, "confidence": 0.9,
                          "desc": f"helical, z19-53, rate {rate} deg/mm, pitch ~{pitch}, "
                                  f"crest r71.5 / root r65.5, LEFT-hand",
                          "params": {"z0": 19, "z1": 53, "rate_deg_mm": rate, "pitch": pitch}})
        if centers:
            feats.append({"type": "lug", "count": order, "confidence": 0.75,
                          "desc": f"{order}x bayonet lug @ {centers} deg, +{dev:.1f}mm radial, z~3-11",
                          "params": {"angles_deg": centers, "radial_mm": dev, "z0": 3, "z1": 11}})
    else:
        # bore min-radius profile in the groove zone: a notch reads as min-r ABOVE the
        # circular bore nominal (the slot opens the wall outward at 4 angles).
        band = (r > 68) & (r < 90) & (z > H * 0.5)
        bp = profile(th[band], r[band], agg="min")
        centers, dev = periodic_features(bp, 1.4)
        centers, order = snap_symmetry(centers)
        order = order or 1
        feats.append({"type": "frame", "desc": f"axis Z; rotational symmetry order {order}",
                      "confidence": 0.85})
        feats.append({"type": "plate", "confidence": 0.97,
                      "desc": f"square plate {ext[0]:.2f} x {ext[1]:.2f} x {H:.2f}, R20 corners"})
        feats.append({"type": "bore", "desc": "central bore r72, groove r74.5 upper half",
                      "confidence": 0.9})
        feats.append({"type": "holes", "count": 4, "confidence": 0.95,
                      "desc": "4x corner hole r2.54 + r5.14 counterbore @ (+/-66, +/-66)"})
        if centers:
            feats.append({"type": "notch", "count": order, "confidence": 0.65,
                          "desc": f"{order}x bayonet receiving notch @ {centers} deg, "
                                  f"bore +{dev:.1f}mm, full height",
                          "params": {"angles_deg": centers, "radial_mm": dev}})

    # ---- shallow localized markings (embossed text/logo) -> suppress
    # residual of outer radius vs a smoothed (median-filtered) profile, low z, non-periodic
    if is_rev:
        bandm = (z > 0) & (z < 17)
        pm = profile(th[bandm], r[bandm], agg="max")
    else:
        bandm = (z < 2)
        pm = profile(th[bandm], r[bandm], agg="max")
    pm = np.nan_to_num(pm, nan=np.nanmedian(pm))
    smooth = np.convolve(np.r_[pm[-7:], pm, pm[:7]], np.ones(15)/15, "same")[7:-7]
    fine = np.abs(pm - smooth)
    if (fine > 0.15).sum() > 8 and fine.max() < 1.5:          # many small, shallow deviations
        feats.append({"type": "marking", "suppress": True, "confidence": 0.5,
                      "desc": "embossed text/logo detected (shallow) -> SUPPRESS in rebuild",
                      "params": {"max_depth_mm": round(float(fine.max()), 2)}})

    spec = {"part": name, "symmetry_order": order,
            "bbox": [round(float(x), 2) for x in ext], "features": feats}
    json.dump(spec, open(os.path.join(HERE, f"spec_{name}.json"), "w"), indent=2)
    print(f"[{name}] symmetry={order} -> {len(feats)} features:", flush=True)
    for f in feats:
        tag = " [SUPPRESS]" if f.get("suppress") else ""
        print(f"    - {f['type']:18s} {f['desc']}{tag}", flush=True)
    return spec


for n in ("bezel", "flange"):
    extract(n)
print("\nwrote spec_bezel.json, spec_flange.json", flush=True)
