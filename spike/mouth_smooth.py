"""Smooth mouth v1 — per-FEATURE LOFT (kills the prism-stack shelves).
Group the straddling mouth ribbons by feature (BASE z0.5-2 / TROUGH low-y / BIG-U high-y), loft each
feature's fat outer-D and inner-D across its OWN consistent-topology z-range (rotation-minimizing
correspondence so the saddle loops don't twist), subtract, fuse ears, ShapeFix. No skin spans the
open<->closed change; each feature lofts only within its own topology.

Run: PYTHONUTF8=1 python -u spike/mouth_smooth.py
"""
import os, sys, numpy as np, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reverse_engineer as RE
from build123d import (BuildSketch, BuildLine, Plane, Polyline, make_face, loft, extrude,
                       Compound, Solid, export_stl, export_step)
from shapely.geometry import Polygon as SPoly

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "outputs_reb")
m = trimesh.load(os.path.join(HERE, "source_intake.stl"), force="mesh")
m.apply_translation([-(m.bounds[:, 0].mean()), -(m.bounds[:, 1].mean()), -m.bounds[0, 2]])
H = float(m.bounds[1, 2] - m.bounds[0, 2])


def solid(d):
    s = d.solids() if hasattr(d, "solids") else []
    return max(s, key=lambda x: x.volume) if len(s) else d


def coerce(x):
    return Compound(children=list(x)) if x.__class__.__name__ == "ShapeList" else x


def arcsec(zc, arcs):
    from build123d import RadiusArc, Line
    with BuildSketch(Plane.XY.offset(zc)) as sk:
        with BuildLine():
            for sx, sy, ex, ey, r, il in arcs:
                if il: Line((sx, sy), (ex, ey))
                else:
                    try: RadiusArc((sx, sy), (ex, ey), r)
                    except ValueError: Line((sx, sy), (ex, ey))
        make_face()
    return sk.sketch


def clean_ring(pts):
    """shapely buffer(0) -> a valid simple ring (repairs chord-closed self-touch). Returns Nx2 exterior."""
    g = SPoly([(float(x), float(y)) for x, y in pts]).buffer(0)
    if g.geom_type == "MultiPolygon": g = max(g.geoms, key=lambda x: x.area)
    return np.asarray(g.exterior.coords)[:-1]


def resamp(p, N):
    p = np.vstack([p, p[0]]) if not np.allclose(p[0], p[-1]) else p
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    u = np.linspace(0, d[-1], N, endpoint=False)
    return np.c_[np.interp(u, d, p[:, 0]), np.interp(u, d, p[:, 1])]


def ccw_miny(q):
    """anchor min-y, force CCW (loft-consistent base orientation)."""
    q = np.roll(q, -int(np.argmin(q[:, 1])), axis=0)
    a2 = np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])
    if a2 < 0:
        q = q[::-1]; q = np.roll(q, -int(np.argmin(q[:, 1])), axis=0)
    return q


def align_to(prev, cur):
    """roll cur to minimize sum||cur_rolled - prev|| (rotation-minimizing correspondence; no twist)."""
    best = None
    for s in range(len(cur)):
        c = np.roll(cur, s, axis=0)
        cost = float(np.sum((c - prev) ** 2))
        if best is None or cost < best[0]: best = (cost, c)
    return best[1]


def poly_face(zc, pts):
    with BuildSketch(Plane.XY.offset(zc)) as sk:
        with BuildLine():
            Polyline(*[(float(x), float(y)) for x, y in pts], close=True)
        make_face()
    return sk.sketch


def _seg(seg, N, endpoint):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(seg, axis=0).T))]
    u = np.linspace(0, d[-1], N, endpoint=endpoint)
    return np.c_[np.interp(u, d, seg[:, 0]), np.interp(u, d, seg[:, 1])]


def resamp_tip(arc, N=120):
    """plain tip-to-tip resample (both tips kept). For TROUGH/BASE: smooth single arcs that loft directly."""
    return _seg(arc, N, True)


def resamp_horn(arc, Na=15, Nb=30):
    """LANDMARK resample for BIG-U: anchor the 2 horns (max-y per x-side) at fixed indices so the loft
    correspondence locks the sharp horn corners (plain arc-length lets the horn fraction drift level->level
    -> the ruled loft cuts the corner and collapses). Coarse (Na/Nb small) so the OCCT full loft completes."""
    x, y = arc[:, 0], arc[:, 1]
    hr = np.where(x > 40)[0][np.argmax(y[np.where(x > 40)[0]])]
    hl = np.where(x < -40)[0][np.argmax(y[np.where(x < -40)[0]])]
    lo, hi = sorted((int(hr), int(hl)))
    return np.vstack([_seg(arc[:lo + 1], Na, False), _seg(arc[lo:hi + 1], Nb, False), _seg(arc[hi:], Na, False)])


def arc_face(zc, arc, resamp):
    """closed fat face from an OPEN face arc: resample (tip or landmark), close with the chord, force CCW (so
    lofted solids are positive — outer/inner are opposite ribbon halves -> opposite winding). buffer(0)
    fallback repairs a self-touching chord. CCW is applied per arc so the loft correspondence is preserved."""
    q = resamp(arc)
    if np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]) < 0:
        q = q[::-1]
    try:
        return poly_face(zc, q)
    except Exception:
        return poly_face(zc, clean_ring(np.vstack([q, q[0]])))


def feature_loft(levels, resamp):
    """levels = list of (z, OPEN face arc). Resample each arc with a consistent correspondence (tips/horns
    at fixed indices -> no twist), close with the chord, ruled-loft. Reverse if the loft came out inverted."""
    s = solid(loft([arc_face(z, arc, resamp) for z, arc in levels], ruled=True))
    if s.volume < 0:
        s = Solid(s.wrapped.Reversed())
    return s


def pair_loft(levels, resamp):
    """ruled-loft each CONSECUTIVE PAIR and fuse -> the SAME stepless piecewise-ruled surface as a full loft,
    but robust where the full multi-section loft chokes/collapses (each pair is just 2 sections). Adjacent
    segments share the exact section face -> fuse welds them (like the old prism stack, but tapered not
    vertical => no shelves). A pair that lofts bad (collapsed/zero) falls back to a 1mm prism for THAT pair
    only -> a hairline step on that one segment instead of a lost wall."""
    seg = None
    for k in range(len(levels) - 1):
        (z0, a0), (z1, a1) = levels[k], levels[k + 1]
        s = None
        try:
            s = solid(loft([arc_face(z0, a0, resamp), arc_face(z1, a1, resamp)], ruled=True))
            if s.volume < 0:
                s = Solid(s.wrapped.Reversed())
            if s.volume < 1.0:
                s = None
        except Exception:
            s = None
        if s is None:                                      # localized prism fallback (this pair only)
            s = solid(extrude(arc_face(z0, a0, resamp), amount=z1 - z0 + 0.6))
        seg = s if seg is None else solid(seg + s)
    return seg


# ---- extract mouth ribbons, classify by feature ----
def _rs(p, N):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    u = np.linspace(0, d[-1], N)
    return np.c_[np.interp(u, d, p[:, 0]), np.interp(u, d, p[:, 1])]


def _order_arc(arc):
    """open face arc -> start at the RIGHT tip (max-x endpoint). Tip-anchored so the chord closing the
    fat loop (poly_face close=True) lands on the SAME 2 vertices every level -> no loft twist."""
    return arc[::-1] if arc[0, 0] < arc[-1, 0] else arc


def _ord_split(loop, a, b, N):
    """split the thin wall ribbon at caps (a,b) into the OUTER + INNER face arcs (OPEN, tip-anchored).
    outer = larger chord-closed area (outer-D contains inner-D -> cut is a wall, never a hole)."""
    a, b = sorted((int(a), int(b)))
    s1 = loop[a:b + 1]; s2 = np.vstack([loop[b:], loop[:a + 1]])
    s1, s2 = _rs(s1, N), _rs(s2, N)
    area = lambda p: SPoly(np.vstack([p, p[0]])).area
    o, i = (s1, s2) if area(s1) >= area(s2) else (s2, s1)
    return _order_arc(o), _order_arc(i)                     # OPEN arcs; poly_face(close=True) adds the chord


def split_caps(loop, N=200):
    """BASE merged ring: split at the 2 sharpest curvature U-turns (the real wall ends)."""
    a, b = RE._wall_caps(loop)
    return _ord_split(loop, a, b, N)


def split_tips(loop, side_sign, N=200):
    """split a straddling wall at its 2 free tips = extreme-y per x-side. side_sign=+1 -> max-y tips
    (TROUGH opens up); -1 -> min-y tips (BIG-U opens down). Robust where curvature grabs a horn instead."""
    rx = np.where(loop[:, 0] > 0)[0]; lx = np.where(loop[:, 0] < 0)[0]
    f = np.argmax if side_sign > 0 else np.argmin
    return _ord_split(loop, rx[f(loop[rx, 1])], lx[f(loop[lx, 1])], N)


def classify(m):
  MOUTH_Z = list(np.arange(0.5, 14.01, 1.0))
  feats = {"base": [], "trough": [], "bigU": []}   # each: list of (z, outer_ring, inner_ring)
  ears = []                                        # (z, dz, ribbon)
  zthin = [z for z in MOUTH_Z if RE._thin_ribbons(m, z)]
  for k, z in enumerate(MOUTH_Z):
    L = RE._thin_ribbons(m, z)
    if not L: continue
    for loop in L:
        spans = loop[:, 0].min() < -20 and loop[:, 0].max() > 20
        if not spans:
            nxt = next((zz for zz in MOUTH_Z[k + 1:] if RE._thin_ribbons(m, zz)), None)
            dz = (16.0 - z) if (nxt is None or z >= zthin[-2]) else (nxt - z + 0.6)
            ears.append((round(z, 3), round(dz + 1.5, 3), loop)); continue
        cy = loop[:, 1].mean(); ymin, ymax = loop[:, 1].min(), loop[:, 1].max()
        if ymin < -50 and ymax > 50:   key, (o, i) = "base", split_caps(loop)      # merged ring z0.5-2
        elif cy < -20:                  key, (o, i) = "trough", split_tips(loop, +1)  # floor U opens up
        else:                           key, (o, i) = "bigU", split_tips(loop, -1)    # saddle opens down
        feats[key].append((round(z, 3), o, i))
  return feats, ears


def build_body(m):
  # ---- BODY: ruled loft of analytic arc/line annulus sections ----
  levels, osec, isec = [], [], []
  for z in [14.5, 15.0] + [round(f * H, 2) for f in RE.DUCT_LEVELS_FRAC]:
    o, i = RE.duct_loops_at(m, z)
    if o is None: continue
    levels.append(round(z, 2)); osec.append(RE.uniform_arcs(o, K=48)); isec.append(RE.uniform_arcs(i, K=48))
  body_outer = solid(loft([arcsec(z, a) for z, a in zip(levels, osec)], ruled=True))
  body_inner = solid(loft([arcsec(z, a) for z, a in zip(levels, isec)], ruled=True))
  print(f"body O/I vol={body_outer.volume:.0f}/{body_inner.volume:.0f}")
  return body_outer, body_inner


def main():
  feats, ears = classify(m)
  for k in feats: print(f"  {k}: z={[round(z,1) for z,_,_ in feats[k]]}")
  print(f"  ears: {len(ears)} fins")
  body_outer, body_inner = build_body(m)
  # ---- MOUTH: per-feature loft of fat outer-D / inner-D (+ burial cap into the body) ----
  outers, inners = [body_outer], [body_inner]
  ZTOP = {"base": 4.0, "trough": ZBURY, "bigU": ZBURY}  # base bridges JUST to the trough (z3.5); higher overshoots

  TIP = [lambda a, n=n: resamp_tip(a, n) for n in (120, 100, 80, 60)]
  HORN = [lambda a, p=p: resamp_horn(a, *p) for p in ((55, 95), (45, 80), (35, 60), (22, 38))]  # pair-loft takes fine
  RES_O = {"base": TIP, "trough": TIP, "bigU": HORN}   # big-U OUTER: horn-landmark (sharp horns won't arc-align)
  RES_I = {"base": TIP, "trough": TIP, "bigU": TIP}    # big-U INNER: no sharp horns -> plain tip lofts clean
  for key in ("trough", "bigU", "base"):                # weld order: body<-trough/bigU (reach body), then base
    lv = feats[key]
    if not lv: continue
    pr = (key == "bigU")                                # big-U: pairwise ruled loft (full loft collapses)
    so = build_feature(key, [(z, o) for z, o, _ in lv], "outer", RES_O[key], ztop=ZTOP[key], pair=pr)
    si = build_feature(key, [(z, i) for z, _, i in lv], "inner", RES_I[key], ztop=ZTOP[key], pair=pr)
    if so: outers.append(so)
    if si: inners.append(si)
  OUTER = weld(outers); INNER = weld(inners)        # iterative weld -> single solids (compound-cut hangs)
  print(f"OUTER vol={OUTER.volume:.0f} solids={len(OUTER.solids())} INNER vol={INNER.volume:.0f} solids={len(INNER.solids())}")
  cutres = OUTER.cut(INNER)
  print(f"cut result solids vols={sorted([round(s.volume) for s in coerce(cutres).solids()])[-4:]}")
  duct = solid(coerce(cutres))                       # cut -> ShapeList; keep the wall solid
  for z, dz, rib in ears:                            # cap the ear at the big-U bottom (z~6) so it doesn't plow
    fin = solid(extrude(poly_face(z, clean_ring(rib)), amount=max(6.0 - z, 1.5)))  # up into the saddle -> scales
    res = coerce(duct.fuse(fin)); rs = [s for s in res.solids() if s.volume > 1.0]
    duct = max(rs, key=lambda s: s.volume) if rs else duct
  real = [s for s in duct.solids() if s.volume > 1.0]
  print(f"duct solids={len(duct.solids())} real={len(real)} vols={[round(s.volume) for s in real]}")
  if len(real) == 1: duct = real[0]
  duct = finalize(duct)
  print(f"final valid={duct.is_valid} vol={duct.volume:.0f} faces={len(duct.faces())}")
  p = os.path.join(OUT, "_msm.stl"); export_stl(duct, p); export_step(duct, os.path.join(OUT, "_msm.step"))
  measure(p)


ZBURY = 17.0   # mouth feature tops extrude straight up to here -> buried in the body annulus -> weld seam


def _cap(z, arc, resamp, ztop=ZBURY):
    """straight prism from the feature's top arc up to ztop (overlap the neighbour feature/body -> weld)."""
    return solid(extrude(arc_face(z, arc, resamp), amount=max(ztop - z, 0.5)))


def build_feature(key, levels, tag, resamps, ztop=ZBURY, pair=False):
    """Build the feature wall stepless + a straight cap up to `ztop` (overlap neighbour/body -> weld).
    pair=False: one full ruled loft (TROUGH/BASE — lofts cleanly). pair=True: pairwise ruled loft fused
    (BIG-U — the full loft collapses/chokes on the saddle; pairwise is robust and equally stepless).
    `resamps` tried finest->coarsest. Prism-stack only if every loft refuses (build always completes)."""
    lofter = pair_loft if pair else feature_loft
    s = used = None
    for resamp in (resamps if len(levels) >= 2 else []):
        try:
            s = lofter(levels, resamp); used = resamp
            print(f"  loft {key}/{tag}: vol={s.volume:.0f} z[{s.bounding_box().min.Z:.1f},{s.bounding_box().max.Z:.1f}]"); break
        except Exception as e:
            last = str(e)[:30]
    if s is None:
        if len(levels) >= 2: print(f"  loft {key}/{tag} FAIL {last} -> extrude-stack")
        for k, (z, arc) in enumerate(levels):
            dz = (levels[k + 1][0] - z + 0.6) if k + 1 < len(levels) else max(ztop - z, 0.5)
            slab = solid(extrude(arc_face(z, arc, resamps[-1]), amount=dz))
            s = slab if s is None else solid(s + slab)
        return s
    zt, top = levels[-1]
    return solid(s.fuse(_cap(zt, top, used, ztop)))


def weld(parts):
    """fuse pieces that connect (result = ONE solid), defer the rest, retry until stable. Order-independent;
    reports anything that truly can't connect instead of silently keeping-largest (which drops features)."""
    base = parts[0]; pending = list(parts[1:]); progress = True
    while pending and progress:
        progress = False; still = []
        for p in pending:
            res = coerce(base.fuse(p)); rs = [s for s in res.solids() if s.volume > 1.0]
            if len(rs) == 1:
                base = rs[0]; progress = True
            else:
                still.append(p)
        pending = still
    if pending:
        print(f"  weld: {len(pending)} piece(s) did NOT connect")
    return base


def finalize(duct):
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
        ex = TopExp_Explorer(w, TopAbs_SHELL); return Solid(ShapeFix_Solid().SolidFromShell(TopoDS.Shell_s(ex.Current())))
    except Exception:
        return Solid(w)


def _weld_boundary(r, tol=0.1):
    """weld ONLY open-edge (boundary) vertices that are within tol of each other -> closes the degenerate
    knife-edge sliver at the ear<->big-U horn (3 coincident-but-unmerged verts) WITHOUT touching the bulk
    mesh (a global merge over-welds the fine curved-wall tessellation -> shreds it)."""
    from scipy.spatial import cKDTree
    be = r.edges[trimesh.grouping.group_rows(r.edges_sorted, require_count=1)]
    if not len(be):
        return r
    bv = np.unique(be.flatten())
    parent = np.arange(len(r.vertices))
    def find(x):
        while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for a, b in cKDTree(r.vertices[bv]).query_pairs(tol):
        parent[find(bv[a])] = find(bv[b])
    remap = np.array([find(i) for i in range(len(r.vertices))])
    r2 = trimesh.Trimesh(vertices=r.vertices, faces=remap[r.faces], process=False)
    r2.update_faces(r2.nondegenerate_faces()); r2.update_faces(r2.unique_faces())
    r2.merge_vertices(); r2.remove_unreferenced_vertices()
    return r2


def clean_export(p):
    """drop degenerate tessellation slivers (coincident-face triangles at the loft<->prism seams) + weld the
    boundary knife-edge -> single watertight STL manifold; the BREP/STEP is already a valid solid."""
    r = trimesh.load(p, force="mesh")
    r.merge_vertices(); r.update_faces(r.nondegenerate_faces()); r.update_faces(r.unique_faces())
    r.remove_unreferenced_vertices()
    r = _weld_boundary(r)
    r.export(p)
    return r


def measure(p):
    clean_export(p)
    reb = trimesh.load(p, force="mesh")
    be = reb.edges[trimesh.grouping.group_rows(reb.edges_sorted, require_count=1)]
    print(f"reb components={len(reb.split(only_watertight=False))} watertight={reb.is_watertight} "
          f"open_edges={len(be)} vol={reb.volume:.0f} z[{reb.bounds[0,2]:.1f},{reb.bounds[1,2]:.1f}]")
    reb.apply_translation([-(reb.bounds[:, 0].mean()), -(reb.bounds[:, 1].mean()), -reb.bounds[0, 2]])
    for A, B, t in [(m, reb, "src->reb"), (reb, m, "reb->src")]:
        pp, _ = trimesh.sample.sample_surface(A, 60000, seed=4); dd = trimesh.proximity.closest_point(B, pp)[1]; zz = pp[:, 2]
        for lo, hi in [(0, 14), (14, 157), (0, 157)]:
            s = (zz >= lo) & (zz < hi); q = dd[s]
            if not len(q): print(f"  {t} z{lo:3d}-{hi:3d}: EMPTY"); continue
            print(f"  {t} z{lo:3d}-{hi:3d}: med {np.median(q):.2f} p95 {np.percentile(q,95):.2f} p99 {np.percentile(q,99):.2f} cov@1mm {100*np.mean(q<1):.1f}%")
    print("OK")


if __name__ == "__main__":
    main()
