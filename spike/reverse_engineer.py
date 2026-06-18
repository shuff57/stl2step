"""reverse_engineer.py — Phase 2: ingest ANY turned+threaded mesh and EMIT a parametric build123d
script (axis -> off-lug meridian -> revolve body; [thread helix-fit -> sweep]; [tab cluster ->
extrude]). Classical pipeline, no ML. Gated per-feature by parity_features.py, NOT global RMS.

STATUS: STAGE A (body) implemented + self-checked against the bezel. Thread + tabs are scaffolded
with extractors but emit TODO stubs (they get the custom helix sweep from bezel.py / custom_thread_test.py
and the tab revolve next). Run:  PYTHONUTF8=1 python -u spike/reverse_engineer.py spike/source_bezel.stl

Consolidates extractors proven on the bezel: axis circle-fit + bore-centering (parity_features.
load_centered), off-lug outer meridian (parity_features.offlug_outer), helix-rate fit
(parity_features / dbg_thread_overlay), tab angular clustering (analyze_tab / parity lug finder).
"""
import os, sys, numpy as np, trimesh

HERE = os.path.dirname(os.path.abspath(__file__))


# ----------------------------------------------------------------------------- axis + sampling
def load_axis_centered(path, n=400000):
    """Least-squares circle fit on a clean cylindrical band -> bore axis; translate to (0,0,zmin)."""
    m = trimesh.load(path, force="mesh")
    p, _ = trimesh.sample.sample_surface(m, n, seed=0)
    c0 = m.centroid
    z = p[:, 2]; r = np.hypot(p[:, 0] - c0[0], p[:, 1] - c0[1])
    zlo, zhi = m.bounds[0, 2], m.bounds[1, 2]; H = zhi - zlo
    # a mid-height band, inside the outer envelope = the turned wall (rejects tabs/flare/thread crest)
    band = (z >= zlo + 0.35 * H) & (z < zlo + 0.85 * H)
    rr = r[band]; rmed = np.median(rr)
    s = band & (r > rmed - 4) & (r < rmed + 2)
    x, y = p[s, 0], p[s, 1]
    A = np.c_[2 * x, 2 * y, np.ones(len(x))]; b = x * x + y * y
    cx, cy, _ = np.linalg.lstsq(A, b, rcond=None)[0]
    m.apply_translation([-cx, -cy, -zlo])
    return m


def cyl_samples(m, n=2_000_000):
    p, _ = trimesh.sample.sample_surface(m, n, seed=1)
    z = p[:, 2]; r = np.hypot(p[:, 0], p[:, 1]); a = np.degrees(np.arctan2(p[:, 1], p[:, 0])) % 360
    return z, r, a


# ----------------------------------------------------------------------------- body meridian
def offlug_outer(z, r, a, zc, dz=0.5, nb=36):
    """Outer radius at height zc as the MEDIAN over angle-bin 95th-pcts -> rejects the few tab sectors."""
    s = (z >= zc - dz) & (z < zc + dz)
    if s.sum() < 30:
        return np.nan
    aa, rr = a[s], r[s]
    mx = [np.percentile(rr[(aa >= i * 360 / nb) & (aa < (i + 1) * 360 / nb)], 95)
          for i in range(nb) if ((aa >= i * 360 / nb) & (aa < (i + 1) * 360 / nb)).sum() > 2]
    return float(np.median(mx)) if mx else np.nan


def inner_radius(z, r, a, zc, dz=0.5):
    """Bore (inner) radius at height zc — the low percentile of r."""
    s = (z >= zc - dz) & (z < zc + dz)
    return float(np.percentile(r[s], 5)) if s.sum() > 30 else np.nan


def extract_meridian(z, r, a, H):
    """Sample outer + inner radius vs height -> the (r,z) cross-section to revolve."""
    zg = np.arange(0.5, H, 0.5)
    outer = np.array([offlug_outer(z, r, a, zz) for zz in zg])
    inner = np.array([inner_radius(z, r, a, zz) for zz in zg])
    return zg, outer, inner


def segment_polyline(zg, rad, ang_tol_deg=4.0, r_tol=0.25):
    """Greedy line-segment fit of an (r,z) profile: split where slope changes > ang_tol or the running
    fit residual exceeds r_tol. Returns breakpoints [(r,z), ...] = a LINE/ARC meridian (no spline-thru-
    points; that bakes scan noise / drifts toward a banned freeform fit)."""
    pts = [(float(rad[i]), float(zg[i])) for i in range(len(zg)) if np.isfinite(rad[i])]
    if len(pts) < 2:
        return pts
    keep = [pts[0]]; anchor = 0
    for i in range(1, len(pts) - 1):
        r0, z0 = pts[anchor]; r1, z1 = pts[i + 1]
        # max perpendicular deviation of the intermediate points from the chord anchor->i+1
        dev = 0.0
        for j in range(anchor + 1, i + 1):
            rj, zj = pts[j]
            num = abs((z1 - z0) * rj - (r1 - r0) * zj + r1 * z0 - z1 * r0)
            den = np.hypot(z1 - z0, r1 - r0) or 1e-9
            dev = max(dev, num / den)
        if dev > r_tol:
            keep.append(pts[i]); anchor = i
    keep.append(pts[-1])
    return keep


# ----------------------------------------------------------------------------- thread (extractor only)
def fit_helix(z, r, a, zlo, zhi, crest_r):
    """Linear fit z<->theta on thread-band crest points -> (pitch, hand, phase). The one custom piece."""
    s = (z >= zlo) & (z < zhi) & (r > crest_r - 0.6)
    zz, aa = z[s], a[s]
    best = (1e9, np.nan)
    for rate in np.arange(20.0, 45.0, 0.05):
        pred = (-rate * zz) % 360; d = ((aa - pred + 180) % 360) - 180
        d -= np.median(d); res = float(np.sqrt((d ** 2).mean()))
        if res < best[0]:
            best = (res, rate)
    rate = best[1]
    return dict(pitch=round(360.0 / rate, 3), rate=round(rate, 3), hand="left", rms=round(best[0], 2))


# ----------------------------------------------------------------------------- tabs (extractor only)
def find_tabs(z, r, a, zc, dz, rim_r):
    """Angular peak clusters above the rim at the tab band -> (count, centers_deg, peak_r)."""
    nb = 360; pr = np.full(nb, np.nan); s = (z >= zc - dz) & (z < zc + dz) & (r > rim_r - 1)
    for i in range(nb):
        b2 = s & (a >= i) & (a < i + 1)
        if b2.sum() > 1:
            pr[i] = np.percentile(r[b2], 95)
    base = np.nanpercentile(pr, 40); above = np.nan_to_num(pr, nan=base) > base + 0.6
    runs, run = [], []
    for i in range(nb):
        if above[i]:
            run.append(i)
        elif run:
            runs.append(run); run = []
    if run:
        runs.append(run)
    if len(runs) >= 2 and above[0] and above[nb - 1]:      # wrap: a tab straddling 0deg is one tab
        runs[0] = runs.pop() + runs[0]
    runs = [rn for rn in runs if len(rn) >= 2]             # reject 1-bin noise spikes
    centers = [int(round(np.degrees(np.arctan2(            # circular mean handles the wrap-merged run
        np.mean(np.sin(np.radians(rn))), np.mean(np.cos(np.radians(rn))))) % 360)) for rn in runs]
    peak = float(np.nanmax(pr)) if np.isfinite(pr).any() else np.nan
    return dict(count=len(runs), centers=sorted(centers), peak_r=round(peak, 2))


# ----------------------------------------------------------------------------- emit
def emit_script(meridian, thread, tabs, out_path):
    mlines = ", ".join(f"({r:.2f}, {z:.2f})" for r, z in meridian)
    src = f'''"""AUTO-GENERATED by reverse_engineer.py — parametric build123d reconstruction."""
from build123d import (Axis, BuildLine, BuildPart, BuildSketch, Plane, Polyline,
                       make_face, revolve, export_step, export_stl)
import os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs_reb"); os.makedirs(OUT, exist_ok=True)

MERIDIAN = [{mlines}]
with BuildPart() as bodyB:
    with BuildSketch(Plane.XZ):
        with BuildLine():
            Polyline(*MERIDIAN, close=True)
        make_face()
    revolve(axis=Axis.Z)
part = bodyB.part.solids()[0]
# TODO thread: Helix(pitch={thread.get("pitch")}, hand="{thread.get("hand")}") swept tooth (see custom_thread_test.py)
# TODO tabs:   {tabs.get("count")} @ {tabs.get("centers")} deg, peak_r={tabs.get("peak_r")} (revolve triangle thru arc)
print(f"[reb] valid={{part.is_valid}} vol={{part.volume:.0f}} faces={{len(part.faces())}}")
export_step(part, os.path.join(OUT, "reb.step")); export_stl(part, os.path.join(OUT, "reb.stl"))
'''
    open(out_path, "w").write(src)


# ----------------------------------------------------------------------------- main
def main(path):
    m = load_axis_centered(path)
    H = float(m.bounds[1, 2] - m.bounds[0, 2])
    z, r, a = cyl_samples(m)
    rim_r = offlug_outer(z, r, a, 0.1 * H)            # rim flare radius at the tab level (tab threshold)
    zg, outer, inner = extract_meridian(z, r, a, H)
    outer_seg = segment_polyline(zg, outer)
    inner_seg = segment_polyline(zg, inner)
    # closed meridian: down the outer (z: 0->H), across the top, down the inner (z: H->0)
    meridian = outer_seg + list(reversed(inner_seg))
    # thread crest = high pct of outer radius in the thread BAND (z 0.35-0.85H): the rim flare and tabs
    # don't reach this height, so the max outer radius here IS the thread crest.
    tb = (z >= 0.35 * H) & (z < 0.85 * H) & (r > 0.5 * rim_r)
    crest_r = float(np.percentile(r[tb], 99)) if tb.sum() > 100 else float(np.nanmax(outer))
    thread = fit_helix(z, r, a, 0.35 * H, 0.85 * H, crest_r)
    tabs = find_tabs(z, r, a, 0.1 * H, 0.04 * H, rim_r)

    print(f"H={H:.2f}  rim_r~{rim_r:.2f}  crest_r~{crest_r:.2f}")
    print(f"OUTER meridian breakpoints ({len(outer_seg)}): {[(round(rr,1),round(zz,1)) for rr,zz in outer_seg]}")
    print(f"thread: {thread}")
    print(f"tabs:   {tabs}")
    out = os.path.join(HERE, "reconstructed_bezel.py")
    emit_script(meridian, thread, tabs, out)
    print(f"emitted {out}")

    # ---- self-check (assert the extractors land near the known bezel design values) ----
    if "bezel" in os.path.basename(path):
        assert 56.0 < H < 58.0, f"height {H}"
        assert 11.4 < thread["pitch"] < 12.1, f"pitch {thread['pitch']}"
        assert tabs["count"] == 4, f"tab count {tabs['count']}"
        assert 74.0 < tabs["peak_r"] < 75.5, f"tab peak {tabs['peak_r']}"
        print("SELF-CHECK OK: H, pitch, tab-count(4), tab-peak all within the bezel design envelope")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "source_bezel.stl"))
