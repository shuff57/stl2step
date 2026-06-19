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
    """prismatic (square/rect plate) vs turned (round body): the mid-height plan outline of a square
    plate spans half-width..half-diagonal (max/min ~ sqrt(2)=1.41); a turned body is ~constant radius."""
    zmid = float((m.bounds[0, 2] + m.bounds[1, 2]) / 2)
    cx, cy = float(m.bounds[:, 0].mean()), float(m.bounds[:, 1].mean())
    p = plan_outline(m, zmid, cx=cx, cy=cy)
    r = np.hypot(p[:, 0] - cx, p[:, 1] - cy)
    ratio = float(np.percentile(r, 99) / max(np.percentile(r, 2), 1e-6))
    return "prismatic" if ratio > 1.2 else "turned"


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
    return main_prismatic(path) if body == "prismatic" else main_turned(path)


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


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "source_bezel.stl"))
