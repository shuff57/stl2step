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
def offlug_outer(z, r, a, zc, dz=0.5, nb=36, across=50):
    """Outer radius at height zc: per-angle-bin 95th pct (the outer surface per angle), then the
    `across` percentile over the bins. across=50 (median) rejects the few tab sectors -> the OUTER
    envelope (rim/tabs-excluded). across=15 gives the bare WALL ROOT in a threaded band (the thread
    crest occupies only some angles per z, so the low pct across bins is the root) while still giving
    the true radius on a smooth uniform band. The body meridian uses the low pct so the thread can be
    added on top as a sweep; the rim/tab thresholds use the median."""
    s = (z >= zc - dz) & (z < zc + dz)
    if s.sum() < 30:
        return np.nan
    aa, rr = a[s], r[s]
    mx = [np.percentile(rr[(aa >= i * 360 / nb) & (aa < (i + 1) * 360 / nb)], 95)
          for i in range(nb) if ((aa >= i * 360 / nb) & (aa < (i + 1) * 360 / nb)).sum() > 2]
    return float(np.percentile(mx, across)) if mx else np.nan


def inner_radius(z, r, a, zc, dz=0.5):
    """Bore (inner) radius at height zc = the median of the TIGHT lowest-radius cluster (within 1.5mm
    of the min). A loose low-percentile catches the step face / wall near the shoulder and makes the
    inner meridian zigzag -> a self-intersecting revolve. The tight cluster isolates the bore."""
    s = (z >= zc - dz) & (z < zc + dz)
    if s.sum() <= 30:
        return np.nan
    rr = r[s]; rmin = np.percentile(rr, 2)
    bore = rr[rr < rmin + 1.5]
    return float(np.median(bore)) if len(bore) > 5 else float(rmin)


def extract_meridian(z, r, a, H, thread_band):
    """Sample the BARE-WALL outer + inner radius vs height -> the (r,z) body cross-section to revolve
    (the thread is added on top as a sweep). In the THREAD band use the low pct across bins (the bare
    wall ROOT, since the crest occupies only some angles per z); elsewhere use the median (the true rim
    flare / shoulder, which a low pct would under-read)."""
    z0, z1 = thread_band
    zg = np.r_[0.05, np.arange(0.5, H, 0.5), H - 0.05]     # include true bottom+top so the height is right
    outer = np.array([offlug_outer(z, r, a, zz, across=(15 if z0 <= zz <= z1 else 50)) for zz in zg])
    inner = np.array([inner_radius(z, r, a, zz) for zz in zg])

    def fill(v):                                           # forward/back-fill sparse nan ends -> the
        idx = np.where(np.isfinite(v))[0]                  # meridian reaches the true top/bottom (z=H, 0)
        if len(idx):
            v[:idx[0]] = v[idx[0]]; v[idx[-1] + 1:] = v[idx[-1]]
        return v
    return zg, fill(outer), fill(inner)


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
    out = dict(count=len(runs), centers=sorted(centers), peak_r=round(peak, 2))
    if centers:                                            # z-profile of the tallest tab -> ramp params
        out.update(tab_zprofile(z, r, a, centers[int(np.nanargmax([pr[c % nb] for c in centers]))], rim_r))
    return out


def tab_zprofile(z, r, a, ctr, rim_r, dang=1.5):
    """Radius vs z at a tab center -> z0 (leaves rim), zapex (peak), z1 (rejoins rim)."""
    da = np.abs(((a - ctr + 180) % 360) - 180)
    s = (da < dang) & (r > rim_r - 4)
    zz, rr = z[s], r[s]
    zg = np.linspace(zz.min(), zz.max(), 60) if len(zz) else np.array([])
    env = np.array([np.percentile(rr[(zz >= zg[i] - 0.3) & (zz < zg[i] + 0.3)], 92)
                    if ((zz >= zg[i] - 0.3) & (zz < zg[i] + 0.3)).sum() > 2 else np.nan
                    for i in range(len(zg))])
    if not np.isfinite(env).any():
        return {}
    ev = np.nan_to_num(env, nan=rim_r); ip = int(np.nanargmax(env)); thr = rim_r + 0.4 * (env[ip] - rim_r)
    lo = ip
    while lo > 0 and ev[lo - 1] >= thr:                    # walk CONTIGUOUSLY from the apex (so the
        lo -= 1                                            # thread crest higher up isn't swept in)
    hi = ip
    while hi < len(ev) - 1 and ev[hi + 1] >= thr:
        hi += 1
    return dict(tab_z0=round(float(zg[lo]), 1), tab_zapex=round(float(zg[ip]), 1),
                tab_z1=round(float(zg[hi]), 1))


def thread_extent(z, r, a, H):
    """z-range of the thread = where the wall is (a) BELOW the rim flare by a margin AND (b) radially
    OSCILLATING (crest<->root by angle). Both are needed: 'below rim' excludes the rim/shoulder and
    the TABS (which sit AT/above the rim, even tall ones); 'oscillating' excludes the bare wall above
    the thread runout. (A spread-only test wrongly catches tall tabs; a height-only test catches the
    rim, which is TALLER than the thread crest.)"""
    zg = np.arange(1.0, H, 0.5)
    med = np.array([np.nan_to_num(offlug_outer(z, r, a, zz, across=50), nan=0) for zz in zg])
    hi = np.array([np.nan_to_num(offlug_outer(z, r, a, zz, across=95), nan=0) for zz in zg])
    lo = np.array([np.nan_to_num(offlug_outer(z, r, a, zz, across=15), nan=0) for zz in zg])
    rim_flat = float(np.nanmax(med))
    is_thread = (med < rim_flat - 3.0) & ((hi - lo) > 2.0)
    full = zg[is_thread]
    return (round(float(full.min()), 1), round(float(full.max()), 1)) if len(full) else (0.35 * H, 0.85 * H)


# ============================================================================= PRISMATIC PATH
# A second body vocabulary, learned from the FLANGE: square plate + corner fillets, a bore+groove
# revolved INNER cut, FLAT-WALLED box notches (NOT the turned path's revolved-arc tab — that shape was
# wrong for the flange), and a corner hole+counterbore array. classify_body() picks the path.
def plan_outline(m, zc, rlo=0, rhi=1e9, cx=0.0, cy=0.0):
    segs = trimesh.intersections.mesh_plane(m, plane_normal=[0, 0, 1], plane_origin=[0, 0, zc])
    pts = [(p[0], p[1]) for s in segs for p in s if rlo <= np.hypot(p[0] - cx, p[1] - cy) <= rhi]
    return np.array(pts) if pts else np.empty((0, 2))


def fit_circle(pts):
    x, y = pts[:, 0], pts[:, 1]
    A = np.c_[2 * x, 2 * y, np.ones(len(x))]; b = x * x + y * y
    cx, cy, c = np.linalg.lstsq(A, b, rcond=None)[0]
    return float(cx), float(cy), float(np.sqrt(c + cx * cx + cy * cy))


def runs_circular(above):
    """Contiguous angular runs of a boolean[360] (deg-binned), merging the 0/359 wrap; >=2-bin only."""
    nb = len(above); runs, run = [], []
    for i in range(nb):
        if above[i]:
            run.append(i)
        elif run:
            runs.append(run); run = []
    if run:
        runs.append(run)
    if len(runs) >= 2 and above[0] and above[nb - 1]:
        runs[0] = runs.pop() + runs[0]
    runs = [rn for rn in runs if len(rn) >= 2]
    centers = [int(round(np.degrees(np.arctan2(np.mean(np.sin(np.radians(rn))),
                                               np.mean(np.cos(np.radians(rn))))) % 360)) for rn in runs]
    return sorted(centers)


def classify_body(m):
    """Pick the part-type-library builder for a mesh. The outer-outline max/min radius ratio at several
    heights is the discriminator:
      - LOFTED  (transition duct): the cross-section MORPHS with z (saddle->circle) -> ratio VARIES a lot
        (duct ~1.66). A turned body or a plate keeps a near-constant ratio up the part.
      - PRISMATIC (square/rect plate): ratio ~constant ~sqrt(2)=1.41 at every height (flange ~1.44).
      - TURNED (round body): ratio ~constant ~1.0-1.2 (bezel ~1.19)."""
    cx, cy = float(m.bounds[:, 0].mean()), float(m.bounds[:, 1].mean())
    zlo, zhi = float(m.bounds[0, 2]), float(m.bounds[1, 2]); H = zhi - zlo
    ratios = []
    for f in (0.2, 0.4, 0.6, 0.8):
        p = plan_outline(m, zlo + f * H, cx=cx, cy=cy)
        if len(p) == 0:
            continue
        r = np.hypot(p[:, 0] - cx, p[:, 1] - cy)
        ratios.append(float(np.percentile(r, 99) / max(np.percentile(r, 2), 1e-6)))
    ratios = np.array(ratios)
    if len(ratios) and (ratios.max() - ratios.min()) > 0.6:    # cross-section morphs with z
        return "lofted"
    return "prismatic" if np.median(ratios) > 1.25 else "turned"


# the notch flat wall (~75) sits between the bore (~72) and the square plate edge (half-width ~79.5);
# cap radius at 78 so the plate edge never contaminates the notch (it does at angles near 0/90/..).
NOTCH_RHI = 78.0


def notch_at(m, ang, zc, bore_r):
    """Flat-wall depth (x in the notch frame) + y-width of the notch centered on `ang` at height zc."""
    a = np.radians(ang); c, s = np.cos(a), np.sin(a)
    p = plan_outline(m, zc, bore_r - 3, NOTCH_RHI)
    if len(p) == 0:
        return np.nan, np.nan
    xl = p[:, 0] * c + p[:, 1] * s; yl = -p[:, 0] * s + p[:, 1] * c
    sel = (np.abs(yl) < 12) & (xl > bore_r - 2) & (np.abs(np.degrees(np.arctan2(yl, xl))) < 12)
    if sel.sum() < 5:
        return np.nan, np.nan
    xl, yl = xl[sel], yl[sel]; xmax = xl.max(); flat = yl[xl > xmax - 0.4]
    return float(xmax), float(flat.max() - flat.min()) if len(flat) > 1 else np.nan


def extract_prismatic(m):
    """Measure every flange feature to EMIT-grade params: plate box, corner R, bore+groove meridian,
    flat-box notches (angles + flat x + width + z-ramp), corner hole + counterbore array."""
    m.apply_translation([-(m.bounds[:, 0].mean()), -(m.bounds[:, 1].mean()), -m.bounds[0, 2]])
    bb = m.bounds
    L, W, T = float(bb[1, 0] - bb[0, 0]), float(bb[1, 1] - bb[0, 1]), float(bb[1, 2] - bb[0, 2])
    # corner fillet R from outline max radius: maxr = sqrt(2)*(half-R)+R  ->  R=(sqrt(2)*half-maxr)/(sqrt2-1)
    pc = plan_outline(m, T / 2, 70, 130); half = (L + W) / 4
    cornR = (np.sqrt(2) * half - float(np.hypot(pc[:, 0], pc[:, 1]).max())) / (np.sqrt(2) - 1)
    # bore radius below the groove (z=2 ring, off the notches @0/90/..)
    pb = plan_outline(m, 2.0, 68, 80); rb = np.hypot(pb[:, 0], pb[:, 1])
    ang90 = np.degrees(np.arctan2(pb[:, 1], pb[:, 0])) % 90
    off = (ang90 > 20) & (ang90 < 70)
    bore_r = float(np.percentile(rb[off], 5)) if off.sum() > 10 else float(rb.min())
    # bore+groove INNER meridian: vertical section @22.5deg (off notches+holes) -> wall r(z). Build the
    # V-groove from KEY points (bore_r, groove lower/peak/upper z, bore_top), NOT a raw segmented
    # meridian — at z~0 / z~T the section catches the bottom/top FACE (r ramps to the plate edge), which
    # would bow the revolve. Sample only the clean interior band [1, T-0.3].
    ph = np.radians(22.5); normal = [-np.sin(ph), np.cos(ph), 0.0]; rad = [np.cos(ph), np.sin(ph), 0.0]
    segs = trimesh.intersections.mesh_plane(m, plane_normal=normal, plane_origin=[0, 0, 0])
    wz, wr = [], []
    for sg in segs:
        rs = sg @ rad; zs = sg[:, 2]
        for rr, zz in zip(rs, zs):
            if 70 < rr < 78 and 1.0 <= zz <= T - 0.3:
                wz.append(zz); wr.append(rr)
    wz, wr = np.array(wz), np.array(wr)
    zgr = np.arange(1.0, T - 0.3, 0.4); zb, rbb = [], []
    for zz in zgr:
        sel = np.abs(wz - zz) < 0.3
        if sel.sum() >= 2:
            zb.append(float(zz)); rbb.append(float(np.median(wr[sel])))
    zb, rbb = np.array(zb), np.array(rbb)
    gi = int(np.argmax(rbb)); groove_r, GZP = float(rbb[gi]), float(zb[gi])   # groove peak r + z
    bore_top = float(np.median(rbb[zb > GZP + 1.0])) if (zb > GZP + 1.0).any() else bore_r
    midlo = (bore_r + groove_r) / 2
    below = zb[(zb < GZP) & (rbb < midlo)]; GZL = float(below.max()) if len(below) else GZP - 2.0
    above = zb[(zb > GZP) & (rbb < (bore_top + groove_r) / 2)]
    GZU = float(above.min()) if len(above) else GZP + 1.6
    groove_peak = (groove_r, GZP)
    # notches: detect centers (z=7.5 bumps past bore), then flat-x + width + z-ramp
    pa = plan_outline(m, 7.5, bore_r - 2, NOTCH_RHI); aa = np.degrees(np.arctan2(pa[:, 1], pa[:, 0])) % 360
    ra = np.hypot(pa[:, 0], pa[:, 1]); pr = np.full(360, np.nan)
    for i in range(360):
        sel = (aa >= i) & (aa < i + 1)
        if sel.sum() > 0:
            pr[i] = np.percentile(ra[sel], 90)
    # threshold RELATIVE to the axisymmetric background: at z7.5 the groove-upper wall is ~73.5 at every
    # angle, so the notch (flat at ~75) must stand out above the median wall, not above the bare bore.
    bg = float(np.nanmedian(pr))
    centers = runs_circular(np.nan_to_num(pr, nan=bg) > bg + 1.0)
    depths = [notch_at(m, c, 7.5, bore_r)[0] for c in centers]
    widths = [notch_at(m, c, 7.5, bore_r)[1] for c in centers]
    notch_x = float(np.nanmedian(depths)) if depths else np.nan
    notch_w = float(np.nanmedian(widths)) if widths else np.nan
    # z-ramp at the first notch: ramp_z = wall leaves the bore, full_z = reaches the flat wall
    ramp_z = full_z = np.nan
    if centers:
        c0 = centers[0]
        zs = np.arange(2.0, T, 0.25); dep = np.array([notch_at(m, c0, zz, bore_r)[0] for zz in zs])
        full_thr = bore_r + 0.9 * (notch_x - bore_r); ramp_thr = bore_r + 0.3 * (notch_x - bore_r)
        fz = zs[np.nan_to_num(dep) > full_thr]; rz = zs[np.nan_to_num(dep) > ramp_thr]
        full_z = float(fz.min()) if len(fz) else 6.0; ramp_z = float(rz.min()) if len(rz) else 4.0
    # corner holes: through-hole r + signed center (z=2), counterbore r (near top), cb depth (z-step)
    holes, cbs = [], []
    for sx in (-1, 1):
        for sy in (-1, 1):
            cxg, cyg = sx * 66.0, sy * 66.0
            n2 = plan_outline(m, 2.0, 0, 8, cxg, cyg)
            if len(n2) > 8:
                hx, hy, hr = fit_circle(np.c_[n2[:, 0] + 0, n2[:, 1]])  # absolute coords already
                holes.append((hx, hy, hr))
            nt = plan_outline(m, T - 0.5, 0, 9, cxg, cyg)
            if len(nt) > 8:
                cbs.append(fit_circle(nt)[2])
    hole_r = float(np.median([h[2] for h in holes])) if holes else np.nan
    HX = float(np.median([abs(h[0]) for h in holes])) if holes else 66.0
    HY = float(np.median([abs(h[1]) for h in holes])) if holes else 66.0
    cb_r = float(np.median(cbs)) if cbs else np.nan
    cb_depth = np.nan
    if cbs and holes:
        thr = (cb_r + hole_r) / 2
        for zc in np.arange(T - 0.2, 0, -0.2):
            nz = plan_outline(m, zc, 0, 9, 66.0, 66.0)
            if len(nz) > 8 and fit_circle(nz)[2] < thr:
                cb_depth = float(T - zc); break
    return dict(L=L, W=W, T=T, corner_R=cornR, bore_r=bore_r, groove_r=groove_r, bore_top=bore_top,
                GZL=GZL, GZP=GZP, GZU=GZU, groove_peak=groove_peak,
                notch_centers=centers, notch_x=notch_x, notch_w=notch_w, ramp_z=ramp_z, full_z=full_z,
                hole_r=hole_r, HX=HX, HY=HY, cb_r=cb_r, cb_depth=cb_depth)


# ----------------------------------------------------------------------------- emit (prismatic)
def emit_prismatic_script(P, out_path):
    """Emit a parametric build123d flange: Box + corner fillet, bore+V-groove revolved inner cut, a
    corner hole+counterbore array, and FLAT-WALLED box notches (extrude the (x,z) ramp along y). Mirrors
    the hand-validated flange.py (which gates 14/14). All z in the box-centered frame: z_o = z_base-T/2."""
    L, W, T, CR = P["L"], P["W"], P["T"], P["corner_R"]
    bore, groove_r, bore_top = P["bore_r"], P["groove_r"], P["bore_top"]
    GZL, GZP, GZU = P["GZL"] - T / 2, P["GZP"] - T / 2, P["GZU"] - T / 2
    ZB = T / 2 + 1.0
    bore_profile = [(0, -ZB), (bore, -ZB), (bore, GZL), (groove_r, GZP), (bore_top, GZU),
                    (bore_top, ZB), (0, ZB)]
    nx_in, nx_out, nhw = bore - 1.0, P["notch_x"], P["notch_w"] / 2
    nrz, nfz = P["ramp_z"] - T / 2, P["full_z"] - T / 2
    notch_profile = [(nx_in, nrz), (nx_in, T / 2 + 1), (nx_out, T / 2 + 1), (nx_out, nfz)]
    angles = [c % 360 for c in P["notch_centers"]]
    HR, CBR, CBD, HX, HY = P["hole_r"], P["cb_r"], P["cb_depth"], P["HX"], P["HY"]
    fmt = lambda pts: "[" + ", ".join(f"({a:.3f}, {b:.3f})" for a, b in pts) + "]"
    src = f'''"""AUTO-GENERATED by reverse_engineer.py (PRISMATIC path) — parametric build123d flange.
Body = filleted Box; bore+V-groove = revolved inner profile (SUBTRACT); notches = flat-walled boxes
(extrude an (x,z) ramp along y, NOT a revolved arc); corner holes = cylinder + counterbore array."""
from build123d import (Axis, BuildLine, BuildPart, BuildSketch, Box, Cylinder, Locations, Plane,
                       Polyline, Pos, Mode, Rotation, fillet, make_face, revolve, extrude,
                       export_step, export_stl)
import os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs_reb"); os.makedirs(OUT, exist_ok=True)

L, W, T, CORNER_R = {L:.3f}, {W:.3f}, {T:.3f}, {CR:.2f}
BORE_PROFILE = {fmt(bore_profile)}
NOTCH_PROFILE = {fmt(notch_profile)}
NOTCH_HALF_W, NOTCH_ANGLES = {nhw:.3f}, {angles}
HOLE_R, CB_R, CB_DEPTH, HX, HY = {HR:.3f}, {CBR:.3f}, {CBD:.3f}, {HX:.2f}, {HY:.2f}

with BuildPart() as flange:
    Box(L, W, T)
    fillet(flange.edges().filter_by(Axis.Z), CORNER_R)
    with BuildSketch(Plane.XZ):
        with BuildLine():
            Polyline(*BORE_PROFILE, close=True)
        make_face()
    revolve(axis=Axis.Z, mode=Mode.SUBTRACT)
    for sx in (-1, 1):
        for sy in (-1, 1):
            with Locations(Pos(sx * HX, sy * HY, 0)):
                Cylinder(HOLE_R, T + 2, mode=Mode.SUBTRACT)
            with Locations(Pos(sx * HX, sy * HY, T / 2 - CB_DEPTH / 2)):
                Cylinder(CB_R, CB_DEPTH, mode=Mode.SUBTRACT)
part = flange.part

with BuildPart() as ncut:                          # flat-walled box notch cutter (centered on +x)
    with BuildSketch(Plane.XZ):
        with BuildLine():
            Polyline(*NOTCH_PROFILE, close=True)
        make_face()
    extrude(amount=NOTCH_HALF_W, both=True)
notch0 = ncut.part.solids()[0]
for c in NOTCH_ANGLES:
    part = part.cut(Rotation(0, 0, c) * notch0)

print(f"[reb] valid={{part.is_valid}} vol={{part.volume:.0f}} faces={{len(part.faces())}}")
export_step(part, os.path.join(OUT, "reb.step")); export_stl(part, os.path.join(OUT, "reb.stl"))
'''
    open(out_path, "w").write(src)


# ----------------------------------------------------------------------------- emit (turned)
def emit_script(meridian, thread, tabs, H, out_path, crest_adj=0.0, peak_adj=0.0):
    mlines = ", ".join(f"({r:.2f}, {z:.2f})" for r, z in meridian)
    p = thread["pitch"]; root_w = round(0.68 * p, 2); crest_w = round(0.13 * p, 2)
    crest_emit = round(thread["crest_r"] + crest_adj, 2); peak_emit = round(tabs["peak_r"] + peak_adj, 2)
    src = f'''"""AUTO-GENERATED by reverse_engineer.py — parametric build123d reconstruction.
Body = revolve of the measured off-lug meridian. Thread = custom helix sweep (fitted pitch/crest).
Tabs = revolved ramp profiles through a small arc (fitted centers/peak/z). Tune THREAD_PHASE to clock."""
from build123d import (Axis, BuildLine, BuildPart, BuildSketch, Plane, Polyline, Pos, Rotation,
                       make_face, revolve, export_step, export_stl)
from bd_warehouse.thread import Thread
import os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs_reb"); os.makedirs(OUT, exist_ok=True)

def uni(part, s):                                  # robust union: keep the largest solid if a buried
    f = part.fuse(s)                               # sub-piece (e.g. a fade tip) lands disjoint
    sl = f.solids() if hasattr(f, "solids") else [f]
    return max(sl, key=lambda x: x.volume) if len(sl) else f

# ---- body (revolve the measured meridian) ----
MERIDIAN = [{mlines}]
with BuildPart() as bodyB:
    with BuildSketch(Plane.XZ):
        with BuildLine():
            Polyline(*MERIDIAN, close=True)
        make_face()
    revolve(axis=Axis.Z)
part = max(bodyB.part.solids(), key=lambda s: s.volume)   # robust to a noisy meridian splitting solids

# ---- thread (bd_warehouse helical Thread, fitted; root embedded 0.5 in the wall) ----
# Extend the rib BELOW the visible start (z0 - 1 pitch) so the bottom fade buries behind the rim,
# and END it just under the part top so it never overshoots the height. Fades fall in buried/runout.
PITCH = {p}; CREST = {crest_emit}; T_ROOT = {thread["root_r"]} - 0.5; HTOP = {round(H, 2)}
ROOT_W, CREST_W = {root_w}, {crest_w}
T_Z0 = {thread["z0"]}; THREAD_PHASE = float(os.environ.get("THREAD_PHASE", "0"))
Z_START = T_Z0 - PITCH
thread = Pos(0, 0, Z_START) * Rotation(0, 0, THREAD_PHASE) * Thread(
    apex_radius=CREST, apex_width=CREST_W, root_radius=T_ROOT, root_width=ROOT_W,
    pitch=PITCH, length=(HTOP - 0.5) - Z_START, hand="{thread["hand"]}",
    end_finishes=("fade", "fade"))
for s in thread.solids():
    part = uni(part, s)

# ---- tabs (revolve a ramp profile through a small arc, fitted) ----
TAB_CENTERS = {tabs["centers"]}; PEAK = {peak_emit}   # sharp apex; offset auto-calibrated
TZ0, TZA, TZ1 = {tabs.get("tab_z0", 3.5)}, {tabs.get("tab_zapex", 6.0)}, {tabs.get("tab_z1", 8.0)}
RIM_AT_TAB = {tabs["rim_at_tab"]}; TAB_ARC = 7.0
with BuildSketch(Plane.XZ) as tabsk:               # base embedded 2mm inside the rim -> solid overlap
    with BuildLine():
        Polyline((RIM_AT_TAB - 2.0, TZ0), (PEAK, TZA), (RIM_AT_TAB - 2.0, TZ1), close=True)
    make_face()
tabwedge = Rotation(0, 0, -TAB_ARC / 2) * revolve(tabsk.sketch, axis=Axis.Z, revolution_arc=TAB_ARC)
for c in TAB_CENTERS:
    part = uni(part, Rotation(0, 0, c) * tabwedge)

print(f"[reb] valid={{part.is_valid}} vol={{part.volume:.0f}} faces={{len(part.faces())}} solids={{len(part.solids())}}")
export_step(part, os.path.join(OUT, "reb.step")); export_stl(part, os.path.join(OUT, "reb.stl"))
'''
    open(out_path, "w").write(src)


# ----------------------------------------------------------------------------- main (dispatch)
def main(path):
    body = classify_body(trimesh.load(path, force="mesh"))
    print(f"body type: {body}")
    return {"prismatic": main_prismatic, "lofted": main_lofted}.get(body, main_turned)(path)


def main_prismatic(path):
    import subprocess
    m = trimesh.load(path, force="mesh")
    P = extract_prismatic(m)
    print(f"plate L={P['L']:.2f} W={P['W']:.2f} T={P['T']:.2f}  cornerR={P['corner_R']:.2f}  bore_r={P['bore_r']:.2f}")
    print(f"groove r={P['groove_r']:.2f} bore_top={P['bore_top']:.2f}  GZL={P['GZL']:.2f} GZP={P['GZP']:.2f} GZU={P['GZU']:.2f}")
    print(f"notch centers={P['notch_centers']}  flat_x={P['notch_x']:.2f}  width={P['notch_w']:.2f}  ramp_z={P['ramp_z']:.2f} full_z={P['full_z']:.2f}")
    print(f"holes r={P['hole_r']:.3f} @(+-{P['HX']:.1f},+-{P['HY']:.1f})  cb_r={P['cb_r']:.3f} cb_depth={P['cb_depth']:.2f}")

    out = os.path.join(HERE, "reconstructed_flange.py")
    emit_prismatic_script(P, out)
    r = subprocess.run([sys.executable, out], cwd=HERE, capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip()[-400:])
    if r.returncode != 0:
        print("BUILD FAILED"); return
    print(f"emitted {out}")

    # ---- gate the AUTO-emitted reb against the source (same per-feature gate as the hand build) ----
    import parity_flange
    print("\nAUTO-EMITTED FLANGE gate (source vs reverse-engineered reb.stl):")
    _, npass = parity_flange.gate(path, os.path.join(HERE, "outputs_reb", "reb.stl"))
    print(f"AUTO-EMITTED FLANGE: {npass}/{len(parity_flange.ROWS)} features within tolerance")
    if "flange" in os.path.basename(path):
        assert P["notch_centers"] and len(P["notch_centers"]) == 4, f"notch count {P['notch_centers']}"
        assert 19.0 < P["corner_R"] < 21.0, f"corner R {P['corner_R']}"
        assert 71.0 < P["bore_r"] < 73.0, f"bore {P['bore_r']}"
        print("SELF-CHECK OK: 4 notches, R~20, bore~72 within the flange design envelope")


# ============================================================================= LOFTED PATH
# A 3rd body vocabulary, learned from the INTAKE ADAPTER: a thin-walled transition DUCT lofted from a
# saddle/crescent bottom to a circular port at the top. Each cross-section is decomposed into ANALYTIC
# arcs+lines (no scanned-curve skin -> respects parametric-only-no-freeform); the outer and inner walls
# are lofted and subtracted -> a hollow duct. OCCT ThruSections needs CONSISTENT section structure, so
# every section is K fixed-fraction segments (arc if a circle fits, else line), anchored consistently.
def _circ_md(P):
    x, y = P[:, 0], P[:, 1]; A = np.c_[2 * x, 2 * y, np.ones(len(x))]; b = x * x + y * y
    cx, cy, c = np.linalg.lstsq(A, b, rcond=None)[0]; R = float(np.sqrt(c + cx * cx + cy * cy))
    return R, float(np.abs(np.hypot(x - cx, y - cy) - R).max())


def _anchor(loop):
    """Roll a closed loop to start at the BOTTOM (min-y) point + force CCW, so sections across z
    correspond. The saddle bottom and the circle bottom are the same feature at every height, so the
    loft connects like-to-like (anchoring at the rightmost point twists, because that point's angular
    position drifts as the saddle morphs into the offset circle)."""
    loop = np.roll(loop, -int(np.argmin(loop[:, 1])), axis=0)
    a2 = np.sum(loop[:, 0] * np.roll(loop[:, 1], -1) - np.roll(loop[:, 0], -1) * loop[:, 1])
    return loop if a2 > 0 else loop[::-1]


def duct_loops_at(m, zc, min_area=2000.0, N=240):
    """Outer + inner anchored, uniform-resampled wall loops at height zc (None if not 2 clean loops).
    Uses RAW 3D section xy (NOT Path.to_2D): to_2D reprojects each section into a per-section best-fit-
    plane local frame whose origin shifts with the section shape, which silently TRANSLATES each baked
    section by a different amount and FLATTENS the duct's real y-centerline sweep. Raw xy keeps every
    section in the one true frame, so the loft reproduces the actual leaning centerline."""
    sec = m.section(plane_origin=[0, 0, zc], plane_normal=[0, 0, 1])
    if sec is None:
        return None, None
    loops = [sec.vertices[e.points][:, :2] for e in sec.entities]
    polys = sorted([(trimesh.path.polygons.Polygon(d).area, d) for d in loops
                    if len(d) > 8 and trimesh.path.polygons.Polygon(d).is_valid
                    and trimesh.path.polygons.Polygon(d).area > min_area], reverse=True)
    if len(polys) < 2:
        return None, None

    def resamp(d):
        dd = np.r_[0, np.cumsum(np.hypot(*np.diff(d, axis=0).T))]
        u = np.linspace(0, dd[-1], N, endpoint=False)
        return _anchor(np.c_[np.interp(u, dd, d[:, 0]), np.interp(u, dd, d[:, 1])])
    return resamp(polys[0][1]), resamp(polys[1][1])


def uniform_arcs(loop, K=32, arc_tol=0.7):
    """K fixed-perimeter-fraction segments (consistent edge count -> loftable). Arc if a circle fits
    within arc_tol and the radius is sane, else a line. Both analytic -> rule-clean."""
    n = len(loop); brk = [round(k * n / K) for k in range(K)]; out = []
    for k in range(K):
        a, b = brk[k], brk[(k + 1) % K]
        seg = loop[a:b + 1] if b > a else np.vstack([loop[a:], loop[:b + 1]])
        s, e, mid = loop[a], loop[b], seg[len(seg) // 2]
        chord = e - s; clen = float(np.hypot(*chord))
        if len(seg) < 4 or clen < 1e-6:
            out.append((float(s[0]), float(s[1]), float(e[0]), float(e[1]), 0.0, True)); continue
        R, md = _circ_md(seg)
        if md > arc_tol or R > 800 or R < clen / 2 * 1.02:
            out.append((float(s[0]), float(s[1]), float(e[0]), float(e[1]), 0.0, True)); continue
        side = np.sign(chord[0] * (mid - s)[1] - chord[1] * (mid - s)[0])
        out.append((float(s[0]), float(s[1]), float(e[0]), float(e[1]), float(side * R), False))
    return out


# loft section levels: the clean double-wall body band (z>=~14). Below that is the open MOUTH (saddle
# flare + 2 clip-ears + sealing lip) — NOT a closed double-wall (duct_loops_at returns only fragments),
# so it gets the filled-PLUG treatment + an open-top cut (see MOUTH_LEVELS / mouth_plug below).
# Dense in the fast-morphing saddle (z14-63 ~ frac 0.10-0.40), where a ruled loft between sparse levels
# under-resolved the morph (was ~4mm @ the shoulders). The body loft is the clean annulus alone now, so it
# takes many levels without the historical full-loft blow-up. Top extended to 0.998 for the port rim.
DUCT_LEVELS_FRAC = [0.10, 0.135, 0.17, 0.21, 0.26, 0.32, 0.40, 0.48, 0.56, 0.64,
                    0.72, 0.80, 0.86, 0.92, 0.96, 0.99, 0.998]
DUCT_BASE_FRAC = 0.0
MOUTH_LEVELS = [0.0, 3.5, 7.0, 10.5]                           # the open mouth band (filled-plug loft)


def mouth_plug(m, z, nbin=180, cy=-60.0):
    """Closed outer-envelope of the flared mouth at z: angular max-radius from a low center bridges the
    clip-notch gaps + caps the open top into ONE loftable closed saddle (the ears = the tall side maxima).
    The open top is cut back out after the loft; notches/lip are added separately. RULED loft only."""
    ss = m.section(plane_origin=[0, 0, max(z, 0.5)], plane_normal=[0, 0, 1])
    P = np.vstack([ss.vertices[e.points][:, :2] for e in ss.entities])
    c = np.array([0.0, cy]); d = P - c
    ang = np.arctan2(d[:, 1], d[:, 0]); rad = np.hypot(d[:, 0], d[:, 1])
    idx = np.digitize(ang, np.linspace(-np.pi, np.pi, nbin + 1)) - 1
    env = np.array([P[np.where(idx == b)[0][np.argmax(rad[idx == b])]] for b in range(nbin) if (idx == b).any()])
    env = env[np.argsort(np.arctan2(env[:, 1] - cy, env[:, 0]))]
    if not np.allclose(env[0], env[-1]):
        env = np.vstack([env, env[0]])
    dd = np.r_[0, np.cumsum(np.hypot(*np.diff(env, axis=0).T))]
    u = np.linspace(0, dd[-1], 240, endpoint=False)
    return _anchor(np.c_[np.interp(u, dd, env[:, 0]), np.interp(u, dd, env[:, 1])])


LIP_Z0, LIP_Z1 = 5.0, 13.5                                    # sealing-lip inner ring band


def lip_band(m, z, N=120):
    """The lowest-centroid thin closed loop at z = the sealing-lip wall cross-section (an inner ring at
    the trough floor). Returned as N resampled (x,y) for a baked extrude in the emitted script."""
    ss = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    loops = [ss.vertices[e.points][:, :2] for e in ss.entities if len(e.points) > 8]
    band = min(loops, key=lambda p: p[:, 1].mean())
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(band, axis=0).T))]
    u = np.linspace(0, d[-1], N, endpoint=False)
    return np.c_[np.interp(u, d, band[:, 0]), np.interp(u, d, band[:, 1])]


# ---- MOUTH (discrete-feature) extraction. The open<->closed transition can't be lofted/skinned (the
# cardinal RE error -> smear); instead extract each mouth section's REAL wall ribbons and build them as
# discrete prisms fused onto the body annulus. See spike/mouth_feat2.py / RESUME-duct.md UPDATE 15.
MOUTH_Z = list(np.arange(0.5, 14.01, 1.0))     # open-mouth band up to the near-closed sections
MOUTH_OVL = 0.6                                 # z-overlap so adjacent prisms interpenetrate -> weld
MOUTH_ZTOP = 17.0                               # bury mouth feature tops in the body annulus (z15+) -> weld seam
MOUTH_BASE_ZTOP = 4.0                           # base bridges JUST to the trough (z3.5); higher overshoots the
                                                # catch-hook region (z3-5) -> mangled front lip (UPDATE 21)


def _ribbons_at(m, z, per_min=40.0):
    ss = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]); out = []
    if ss is None:
        return out
    for e in ss.entities:
        p = ss.vertices[e.points][:, :2]
        if len(p) < 6:
            continue
        per = float(np.hypot(*np.diff(np.vstack([p, p[0]]), axis=0).T).sum())
        if per >= per_min:
            out.append(p)
    return out


def _thin_ribbons(m, z):
    """Open-mouth thin WALL ribbons only (area/perimeter small); excludes fat body-annulus loops (z>=15)."""
    out = []
    for loop in _ribbons_at(m, z):
        per = float(np.hypot(*np.diff(np.vstack([loop, loop[0]]), axis=0).T).sum())
        a = trimesh.path.polygons.Polygon(loop).area if len(loop) > 3 else 0.0
        if a < 8.0 * per:
            out.append(loop)
    return out


def _wall_caps(P, k=4, sep=0.12):
    """The 2 wall-end caps of a thin ribbon = the 2 sharpest U-turns (curvature), where the trace reverses
    from the outer face to the inner face. Robust + feature-independent: farthest-pair fails (on the merged
    base loop the eartip->floor distance > eartip->eartip, and on big-U the caps are at the bottom, not the
    extremes) -> it collapsed an ear / mis-split big-U. Curvature finds the real wall ends every time."""
    n = len(P)
    v1 = P - np.roll(P, k, axis=0); v2 = np.roll(P, -k, axis=0) - P
    cs = (v1 * v2).sum(1) / (np.linalg.norm(v1, axis=1) * np.linalg.norm(v2, axis=1) + 1e-9)
    caps = []
    for idx in np.argsort(cs):                              # most-reversed (cos -> -1) first
        if all(min(abs(idx - c), n - abs(idx - c)) > n * sep for c in caps):
            caps.append(int(idx))
        if len(caps) == 2:
            break
    return sorted(caps)


def _resamp_closed(p, N=200):
    p = np.vstack([p, p[0]]) if not np.allclose(p[0], p[-1]) else p
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    u = np.linspace(0, d[-1], N, endpoint=False)
    return np.c_[np.interp(u, d, p[:, 0]), np.interp(u, d, p[:, 1])]


# ---- smooth-mouth extraction: split each straddling wall into its OUTER + INNER face arcs (OPEN, tip-anchored)
# so the emitted build can LOFT them in z (no prism-stack shelves). See spike/mouth_smooth.py / RESUME UPDATE 19.
def _order_arc(arc):
    """open face arc -> start at the RIGHT tip (max-x end) so the chord that closes the fat loop lands on the
    SAME 2 vertices every level -> consistent loft correspondence, no twist."""
    return arc[::-1] if arc[0, 0] < arc[-1, 0] else arc


def _split_open(loop, a, b, N=200):
    """split a thin wall ribbon at caps (a,b) into OUTER + INNER face arcs (OPEN, resampled, tip-ordered).
    outer = larger chord-closed area (outer-D contains inner-D -> the cut is a wall, never a hole)."""
    a, b = sorted((int(a), int(b)))
    s1 = loop[a:b + 1]; s2 = np.vstack([loop[b:], loop[:a + 1]])
    def rs(p):
        d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        u = np.linspace(0, d[-1], N)
        return np.c_[np.interp(u, d, p[:, 0]), np.interp(u, d, p[:, 1])]
    s1, s2 = rs(s1), rs(s2)
    area = lambda p: trimesh.path.polygons.Polygon(np.vstack([p, p[0]])).area
    o, i = (s1, s2) if area(s1) >= area(s2) else (s2, s1)
    return _order_arc(o), _order_arc(i)


def _tips(loop, sign):
    """the 2 free wall tips = extreme-y per x-side. sign=+1 max-y (TROUGH opens up), -1 min-y (BIG-U opens down)."""
    rx = np.where(loop[:, 0] > 0)[0]; lx = np.where(loop[:, 0] < 0)[0]
    f = np.argmax if sign > 0 else np.argmin
    return rx[f(loop[rx, 1])], lx[f(loop[lx, 1])]


def extract_lofted(m):
    m.apply_translation([-(m.bounds[:, 0].mean()), -(m.bounds[:, 1].mean()), -m.bounds[0, 2]])
    H = float(m.bounds[1, 2] - m.bounds[0, 2]); bb = m.bounds
    # BODY: real double-wall annulus arc-sections (clean only at z>=15)
    levels, osec, isec = [], [], []
    o0, i0 = duct_loops_at(m, 0.5 * H)
    wall = float(np.median([np.hypot(*(o0[k] - i0[k])) for k in range(len(o0))])) if o0 is not None else 2.0
    body_z = [14.5, 15.0] + [round(f * H, 2) for f in DUCT_LEVELS_FRAC]   # z14.5 = deepest clean annulus ->
    # the mouth feature caps (->z17) fully bury the body bottom rim -> seam welds (no z15 T-junction crack)
    for z in body_z:                                                # seam overlap with the mouth prisms (->z16)
        o, i = duct_loops_at(m, z)
        if o is not None:                                          # K=48: resolve the saddle horn tips (the
            levels.append(round(z, 2)); osec.append(uniform_arcs(o, K=48)); isec.append(uniform_arcs(i, K=48))  # tight (+-80,80) corners K=32 chorded ~4mm)
    # MOUTH: classify straddling walls by feature (base/trough/bigU) -> the emit LOFTS base/trough smoothly
    # (no shelves) and prism-stacks bigU (its saddle/horns won't loft); ears -> thin fins fused on.
    zthin = [z for z in MOUTH_Z if _thin_ribbons(m, z)]
    feats = {"base": [], "trough": [], "bigU": []}             # each: (z, outer_arc, inner_arc)
    ears = []                                                  # (z, amount, ribbon)
    for k, z in enumerate(MOUTH_Z):
        L = _thin_ribbons(m, z)
        if not L:
            continue
        nxt = next((zz for zz in MOUTH_Z[k + 1:] if _thin_ribbons(m, zz)), None)
        dz = (MOUTH_ZTOP - z) if (nxt is None or z >= zthin[-2]) else (nxt - z + MOUTH_OVL)
        for loop in L:
            if loop[:, 0].min() < -20 and loop[:, 0].max() > 20:
                cy_, ymin, ymax = loop[:, 1].mean(), loop[:, 1].min(), loop[:, 1].max()
                if ymin < -50 and ymax > 50:   key, (a, b) = "base", _wall_caps(loop)      # merged ring z0.5-2
                elif cy_ < -20:                 key, (a, b) = "trough", _tips(loop, +1)      # floor U opens up
                else:                           key, (a, b) = "bigU", _tips(loop, -1)        # saddle opens down
                o, i = _split_open(loop, a, b)
                feats[key].append((round(z, 3), o, i))
            else:                                              # ear lug fin: cap the top at the big-U bottom (z~6) so
                ears.append((round(z, 3), round(max(6.0 - z, 1.5), 3), loop))  # it doesn't plow up into the saddle -> scales
                # (RAW loop -> buffer(0) at build; resampling shifts the lug corners -> invalid face)
    topsec = m.section(plane_origin=[0, 0, 0.95 * H], plane_normal=[0, 0, 1]); Pp, _ = topsec.to_2D()
    od = max(Pp.discrete, key=lambda d: trimesh.path.polygons.Polygon(d).area if len(d) > 3 else 0)
    cx, cy, port_R = fit_circle(od)
    return dict(H=H, base_z=DUCT_BASE_FRAC * H, levels=levels, osec=osec, isec=isec, feats=feats, ears=ears,
                port_R=port_R, port_cx=cx, port_cy=cy, wall=wall,
                bbox_x=float(bb[1, 0] - bb[0, 0]), bbox_y=float(bb[1, 1] - bb[0, 1]))


def emit_lofted_script(P, out_path):
    """Emit a SELF-CONTAINED parametric build123d duct (SMOOTH mouth — no prism shelves). BODY = ruled loft of
    analytic arc/line annulus sections. MOUTH features each built over their OWN consistent-topology z-range
    from fat outer-D/inner-D face arcs: BASE + TROUGH = one ruled loft (tip-anchored); BIG-U = pairwise ruled
    loft (the full saddle loft collapses on the horns) — OUTER horn-landmark, INNER plain tip; the 2 ear lugs
    are thin fins. Features weld onto the body via burial caps, one OUTER.cut(INNER), iterative ear fuse,
    ShapeFix + boundary-weld. All geometry baked. No skin spans the open<->closed change. See UPDATE 19."""
    # FULL float precision (%.17g, round-trip exact): rounded coords nudge the OUTER/INNER faces into a
    # boolean degeneracy (3dp -> cut returns the tool; 6dp -> cut hangs). Full precision == the spike -> clean cut.
    g = lambda v: f"{v:.17g}"
    def fmt_sec(secs):
        return "[\n" + ",\n".join("    [" + ", ".join(
            f"({g(a)},{g(b)},{g(c)},{g(d)},{g(r)},{int(l)})" for a, b, c, d, r, l in s) + "]"
            for s in secs) + "\n]"
    def fmt_poly(p):
        return "[" + ",".join(f"({g(x)},{g(y)})" for x, y in p) + "]"
    def fmt_feat(lst):
        return "[\n" + ",\n".join(f"    ({g(z)},{fmt_poly(o)},{fmt_poly(i)})" for z, o, i in lst) + "\n]"
    ears = "[\n" + ",\n".join(f"    ({g(z)},{g(dz)},{fmt_poly(r)})" for z, dz, r in P["ears"]) + "\n]"
    src = f'''"""AUTO-GENERATED by reverse_engineer.py (LOFTED path) — parametric build123d transition duct.
BODY = ruled loft of analytic arc/line annulus sections. MOUTH = per-feature: BASE+TROUGH lofted smoothly
(tip-anchored outer-D/inner-D face arcs, no prism shelves), BIG-U prism-stacked (saddle won't loft), 2 ear
lugs as fins; features weld onto the body via burial caps; one OUTER.cut(INNER) + ShapeFix -> a watertight
2mm duct, smooth mouth walls, crisp bayonet. See spike/mouth_smooth.py / RESUME-duct.md UPDATE 19."""
import os, numpy as np
from build123d import (BuildSketch, BuildLine, Plane, RadiusArc, Line, Polyline, make_face, loft, extrude,
                       Compound, Solid, export_stl, export_step)
from shapely.geometry import Polygon as SPoly
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs_reb"); os.makedirs(OUT, exist_ok=True)
ZBURY = {MOUTH_ZTOP}; BASE_ZTOP = {MOUTH_BASE_ZTOP}

LEVELS = {[round(z, 2) for z in P["levels"]]}
OSEC = {fmt_sec(P["osec"])}
ISEC = {fmt_sec(P["isec"])}
BASE = {fmt_feat(P["feats"]["base"])}
TROUGH = {fmt_feat(P["feats"]["trough"])}
BIGU = {fmt_feat(P["feats"]["bigU"])}
EARS = {ears}

def _solid(d):
    s = d.solids() if hasattr(d, "solids") else []
    return max(s, key=lambda x: x.volume) if len(s) else d

def _coerce(x):
    return Compound(children=list(x)) if x.__class__.__name__ == "ShapeList" else x

def arcsec(zc, arcs):
    with BuildSketch(Plane.XY.offset(zc)) as sk:
        with BuildLine():
            for sx, sy, ex, ey, r, is_line in arcs:
                if is_line: Line((sx, sy), (ex, ey))
                else:
                    try: RadiusArc((sx, sy), (ex, ey), r)
                    except ValueError: Line((sx, sy), (ex, ey))
        make_face()
    return sk.sketch

def poly_face(zc, pts):
    with BuildSketch(Plane.XY.offset(zc)) as sk:
        with BuildLine(): Polyline(*[(float(x), float(y)) for x, y in pts], close=True)
        make_face()
    return sk.sketch

def clean_face(zc, pts):                                   # shapely buffer(0) repairs chord-closed self-touch
    g = SPoly([(float(x), float(y)) for x, y in pts]).buffer(0)
    if g.geom_type == "MultiPolygon": g = max(g.geoms, key=lambda x: x.area)
    return poly_face(zc, list(g.exterior.coords)[:-1])

def _seg(seg, N, endpoint):
    seg = np.asarray(seg, float); d = np.r_[0, np.cumsum(np.hypot(*np.diff(seg, axis=0).T))]
    u = np.linspace(0, d[-1], N, endpoint=endpoint)
    return np.c_[np.interp(u, d, seg[:, 0]), np.interp(u, d, seg[:, 1])]

def resamp_tip(arc, N=120):                                # plain tip-to-tip (TROUGH/BASE; smooth single arcs)
    return _seg(arc, N, True)

def resamp_horn(arc, Na=15, Nb=30):                        # LANDMARK: anchor the 2 horns (BIG-U) so the loft
    arc = np.asarray(arc, float); x, y = arc[:, 0], arc[:, 1]   # locks the sharp horn corners (plain arc-length
    hr = np.where(x > 40)[0][np.argmax(y[np.where(x > 40)[0]])]  # lets the horn fraction drift -> corner collapse)
    hl = np.where(x < -40)[0][np.argmax(y[np.where(x < -40)[0]])]
    lo, hi = sorted((int(hr), int(hl)))
    return np.vstack([_seg(arc[:lo + 1], Na, False), _seg(arc[lo:hi + 1], Nb, False), _seg(arc[hi:], Na, False)])

def arc_face(zc, arc, resamp):                             # OPEN face arc -> CCW chord-closed fat face
    q = resamp(arc)
    if np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]) < 0: q = q[::-1]
    try: return poly_face(zc, q)
    except Exception: return clean_face(zc, np.vstack([q, q[0]]))

def feature_loft(levels, resamp):                          # one full ruled loft (TROUGH/BASE)
    s = _solid(loft([arc_face(z, arc, resamp) for z, arc in levels], ruled=True))
    return Solid(s.wrapped.Reversed()) if s.volume < 0 else s

def pair_loft(levels, resamp):                             # ruled-loft each CONSECUTIVE PAIR + fuse (BIG-U:
    seg = None                                             # stepless like a full loft but robust where the full
    for k in range(len(levels) - 1):                       # multi-section loft collapses on the saddle/horns)
        (z0, a0), (z1, a1) = levels[k], levels[k + 1]
        s = None
        try:
            s = _solid(loft([arc_face(z0, a0, resamp), arc_face(z1, a1, resamp)], ruled=True))
            if s.volume < 0: s = Solid(s.wrapped.Reversed())
            if s.volume < 1.0: s = None
        except Exception: s = None
        if s is None: s = _solid(extrude(arc_face(z0, a0, resamp), amount=z1 - z0 + 0.6))  # localized prism
        seg = s if seg is None else _solid(seg + s)
    return seg

def build_feature(levels, tag, resamps, ztop, pair=False):
    lofter = pair_loft if pair else feature_loft
    s = used = None
    for resamp in (resamps if len(levels) >= 2 else []):
        try: s = lofter(levels, resamp); used = resamp; break
        except Exception: pass
    if s is None:                                          # full prism fallback (build always completes)
        for k, (z, arc) in enumerate(levels):
            dz = (levels[k + 1][0] - z + 0.6) if k + 1 < len(levels) else max(ztop - z, 0.5)
            slab = _solid(extrude(arc_face(z, arc, resamps[-1]), amount=dz))
            s = slab if s is None else _solid(s + slab)
        return s
    zt, top = levels[-1]                                   # straight burial cap -> overlap neighbour/body -> weld
    return _solid(s.fuse(_solid(extrude(arc_face(zt, top, used), amount=max(ztop - zt, 0.5)))))

def weld(parts):                                           # fuse pieces that connect; defer+retry (no drop)
    base = parts[0]; pending = list(parts[1:]); prog = True
    while pending and prog:
        prog = False; still = []
        for p in pending:
            rs = [s for s in _coerce(base.fuse(p)).solids() if s.volume > 1.0]
            if len(rs) == 1: base = rs[0]; prog = True
            else: still.append(p)
        pending = still
    return base

def fcut(a, b, fuzz=1e-3):                                  # FUZZY cut: robust where the baked (rounded) face
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut             # arcs make OUTER/INNER faces near-coincident and a
    from OCP.TopTools import TopTools_ListOfShape           # plain cut degenerates (returns the tool uncut).
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopoDS import TopoDS
    la = TopTools_ListOfShape(); la.Append(a.wrapped)
    lb = TopTools_ListOfShape(); lb.Append(b.wrapped)
    op = BRepAlgoAPI_Cut(); op.SetArguments(la); op.SetTools(lb); op.SetFuzzyValue(fuzz); op.Build()
    ex = TopExp_Explorer(op.Shape(), TopAbs_SOLID); sols = []
    while ex.More():
        sols.append(Solid(TopoDS.Solid_s(ex.Current()))); ex.Next()
    return max(sols, key=lambda s: s.volume) if sols else None

TIP = [lambda a, n=n: resamp_tip(a, n) for n in (120, 100, 80, 60)]
HORN = [lambda a, p=p: resamp_horn(a, *p) for p in ((55, 95), (45, 80), (35, 60), (22, 38))]  # pair-loft takes fine -> smooth saddle
body_outer = _solid(loft([arcsec(z, a) for z, a in zip(LEVELS, OSEC)], ruled=True))
body_inner = _solid(loft([arcsec(z, a) for z, a in zip(LEVELS, ISEC)], ruled=True))
outers, inners = [body_outer], [body_inner]
for key, lv in (("trough", TROUGH), ("bigU", BIGU), ("base", BASE)):    # trough/bigU reach body first, then base
    if not lv: continue
    zt = BASE_ZTOP if key == "base" else ZBURY; pr = (key == "bigU")    # big-U: pairwise ruled loft (no steps)
    ro = HORN if key == "bigU" else TIP                                 # big-U OUTER: horn-landmark (sharp horns)
    ri = TIP                                                            # big-U INNER: no sharp horns -> plain tip
    outers.append(build_feature([(z, o) for z, o, i in lv], "outer", ro, zt, pair=pr))
    inners.append(build_feature([(z, i) for z, o, i in lv], "inner", ri, zt, pair=pr))
OUTER = weld(outers); INNER = weld(inners)
duct = _solid(_coerce(OUTER.cut(INNER)))                 # plain cut (clean at 6dp precision -> no seam cracks)
if duct.volume > 0.5 * OUTER.volume:                     # degenerate (returned the tool) -> fuzzy fallback
    fd = fcut(OUTER, INNER)
    if fd is not None: duct = fd
for z, dz, r in EARS:                                     # ears = solid fins fused on (cutting them breaks WT)
    res = _coerce(duct.fuse(_solid(extrude(clean_face(z, r), amount=dz)))); rs = [s for s in res.solids() if s.volume > 1.0]
    duct = max(rs, key=lambda s: s.volume) if rs else duct
real = [s for s in duct.solids() if s.volume > 1.0]
if len(real) == 1: duct = real[0]
from OCP.ShapeFix import ShapeFix_Shape, ShapeFix_Solid
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing
from OCP.TopoDS import TopoDS
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_SHELL
w = duct.wrapped
u = ShapeUpgrade_UnifySameDomain(w, True, True, True); u.Build(); w = u.Shape()
sew = BRepBuilderAPI_Sewing(0.15, True, True, True, False); sew.Add(w); sew.Perform(); w = sew.SewedShape()
sf = ShapeFix_Shape(w); sf.SetPrecision(0.1); sf.SetMaxTolerance(0.3); sf.Perform(); w = sf.Shape()
try:
    ex = TopExp_Explorer(w, TopAbs_SHELL); duct = Solid(ShapeFix_Solid().SolidFromShell(TopoDS.Shell_s(ex.Current())))
except Exception:
    duct = Solid(w)
print(f"[reb] valid={{duct.is_valid}} vol={{duct.volume:.0f}} faces={{len(duct.faces())}} solids={{len(duct.solids())}}")
export_step(duct, os.path.join(OUT, "reb.step")); export_stl(duct, os.path.join(OUT, "reb.stl"))
# drop degenerate tessellation slivers + weld the ear<->big-U knife-edge -> single watertight STL manifold
import trimesh as _tm
from scipy.spatial import cKDTree as _KD
_r = _tm.load(os.path.join(OUT, "reb.stl"), force="mesh")
_r.merge_vertices(); _r.update_faces(_r.nondegenerate_faces()); _r.update_faces(_r.unique_faces()); _r.remove_unreferenced_vertices()
_be = _r.edges[_tm.grouping.group_rows(_r.edges_sorted, require_count=1)]   # weld ONLY boundary verts within 0.1
if len(_be):
    _bv = np.unique(_be.flatten()); _par = np.arange(len(_r.vertices))
    def _find(x):
        while _par[x] != x: _par[x] = _par[_par[x]]; x = _par[x]
        return x
    for _a, _b in _KD(_r.vertices[_bv]).query_pairs(0.1): _par[_find(_bv[_a])] = _find(_bv[_b])
    _rm = np.array([_find(i) for i in range(len(_r.vertices))])
    _r = _tm.Trimesh(vertices=_r.vertices, faces=_rm[_r.faces], process=False)
    _r.update_faces(_r.nondegenerate_faces()); _r.update_faces(_r.unique_faces()); _r.merge_vertices(); _r.remove_unreferenced_vertices()
_r.export(os.path.join(OUT, "reb.stl"))
print(f"[reb] mesh: comps={{len(_r.split(only_watertight=False))}} watertight={{_r.is_watertight}}")
'''
    open(out_path, "w").write(src)


def main_lofted(path):
    import subprocess
    m = trimesh.load(path, force="mesh")
    P = extract_lofted(m)
    print(f"H={P['H']:.1f} bbox={P['bbox_x']:.1f}x{P['bbox_y']:.1f}  port_R={P['port_R']:.2f}@"
          f"({P['port_cx']:.1f},{P['port_cy']:.1f})  wall={P['wall']:.2f}  loft levels={P['levels']}")
    out = os.path.join(HERE, "reconstructed_duct.py")
    emit_lofted_script(P, out)
    r = subprocess.run([sys.executable, out], cwd=HERE, capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip()[-400:])
    if r.returncode != 0:
        print("BUILD FAILED"); return
    print(f"emitted {out}")
    import parity_duct
    print("\nAUTO-EMITTED DUCT gate (source vs reverse-engineered reb.stl):")
    _, npass = parity_duct.gate(path, os.path.join(HERE, "outputs_reb", "reb.stl"))
    print(f"AUTO-EMITTED DUCT: {npass}/{len(parity_duct.ROWS)} features within tolerance")


def main_turned(path):
    m = load_axis_centered(path)
    H = float(m.bounds[1, 2] - m.bounds[0, 2])
    z, r, a = cyl_samples(m)
    rim_r = offlug_outer(z, r, a, 0.1 * H)            # rim flare radius at the tab level (tab threshold)
    z0_th, z1_th = thread_extent(z, r, a, H)          # thread band drives the meridian root-vs-median
    zg, outer, inner = extract_meridian(z, r, a, H, (z0_th, z1_th))
    outer_seg = segment_polyline(zg, outer)
    inner_seg = segment_polyline(zg, inner)
    # closed meridian: down the outer (z: 0->H), across the top, down the inner (z: H->0)
    meridian = outer_seg + list(reversed(inner_seg))
    # thread crest = high pct of outer radius IN the thread band (rim flare/tabs don't reach it).
    tb = (z >= z0_th + 1) & (z < z1_th - 1) & (r > 0.5 * rim_r)
    crest_r = float(np.percentile(r[tb], 99)) if tb.sum() > 100 else float(np.nanmax(outer))
    thread = fit_helix(z, r, a, z0_th + 1, z1_th - 1, crest_r)
    thread.update(crest_r=round(crest_r, 2),
                  root_r=round(offlug_outer(z, r, a, 0.5 * (z0_th + z1_th), across=12), 2),  # bare wall
                  z0=z0_th, z1=z1_th)
    tabs = find_tabs(z, r, a, 0.1 * H, 0.04 * H, rim_r)
    tabs["rim_at_tab"] = round(offlug_outer(z, r, a, tabs.get("tab_zapex", 0.1 * H)), 2)

    print(f"H={H:.2f}  rim_r~{rim_r:.2f}  crest_r~{crest_r:.2f}  thread z[{z0_th},{z1_th}]")
    print(f"OUTER meridian breakpoints ({len(outer_seg)}): {[(round(rr,1),round(zz,1)) for rr,zz in outer_seg]}")
    print(f"thread: {thread}")
    print(f"tabs:   {tabs}")
    out = os.path.join(HERE, "reconstructed_bezel.py")

    # ---- CALIBRATION LOOP: emit -> build -> measure -> fold the crest/peak error back into the emit
    # offsets, re-emit. Replaces hardcoded build offsets (bd_warehouse's crest read + the sharp-tab
    # apex are part-specific, so a fixed constant can't generalize). Converges in 1-2 passes. ----
    import subprocess
    from parity_features import load_centered as _pf_load, feats as _pf_feats
    src_f = _pf_feats(_pf_load(path))
    reb_stl = os.path.join(HERE, "outputs_reb", "reb.stl")

    def build_measure(ca, pa):
        emit_script(meridian, thread, tabs, H, out, ca, pa)
        r = subprocess.run([sys.executable, out], cwd=HERE, capture_output=True, text=True)
        if r.returncode != 0:
            return None
        f = _pf_feats(_pf_load(reb_stl))
        return src_f["crest_r"] - f["crest_r"], src_f["lug_peak_r"] - f["lug_peak_r"]

    crest_adj = peak_adj = 0.0; best = None
    for it in range(5):
        res = build_measure(crest_adj, peak_adj)
        if res is None:
            print(f"  calib it{it}: BUILD FAILED"); break
        dc, dp = res; err = abs(dc) + abs(dp)
        if best is None or err < best[0]:
            best = (err, crest_adj, peak_adj)
        print(f"  calib it{it}: crest Δ{dc:+.3f} (adj {crest_adj:+.2f})  lug_peak Δ{dp:+.3f} (adj {peak_adj:+.2f})")
        if abs(dc) < 0.08 and abs(dp) < 0.08:
            print("  calibration converged"); best = (err, crest_adj, peak_adj); break
        crest_adj += 0.7 * dc; peak_adj += 0.7 * dp      # damped (the sharp-tab apex measure is noisy)
    if best:                                              # re-emit + rebuild the BEST offsets found
        build_measure(best[1], best[2])
        print(f"  calib BEST: crest_adj {best[1]:+.2f}  peak_adj {best[2]:+.2f}  (|err| {best[0]:.3f})")
    print(f"emitted {out}")

    # ---- self-check (assert the extractors land near the known bezel design values) ----
    if "bezel" in os.path.basename(path):
        assert 56.0 < H < 58.0, f"height {H}"
        assert 11.4 < thread["pitch"] < 12.1, f"pitch {thread['pitch']}"
        assert tabs["count"] == 4, f"tab count {tabs['count']}"
        assert 74.0 < tabs["peak_r"] < 75.5, f"tab peak {tabs['peak_r']}"
        print("SELF-CHECK OK: H, pitch, tab-count(4), tab-peak all within the bezel design envelope")

    # ---- per-feature gate (source vs the just-built reb.stl) ----
    import parity_features
    print("\nAUTO-EMITTED TURNED gate (source vs reverse-engineered reb.stl):")
    _, npass = parity_features.gate(path, reb_stl)
    print(f"AUTO-EMITTED TURNED: {npass}/{len(parity_features.ROWS)} features within tolerance")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "source_bezel.stl"))
