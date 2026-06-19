"""Feature-based mouth v6 — SEPARATE-SOLID-FUSE (cracks the open<->closed transition by NOT lofting across it).
The mouth = 3 discrete thin walls: floor TROUGH + 2 EARS (bayonet lugs). Each feature is built as its own
solid (outer-face loft - inner-face loft, mirroring the proven body path) with CONSISTENT topology over its
own z-range, then FUSED onto the closed body annulus. No skin spans the open<->closed topology change.

Run: PYTHONUTF8=1 python -u spike/mouth_feat2.py [--trough-only]
"""
import os, sys, numpy as np, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reverse_engineer as RE
from build123d import (BuildSketch, BuildLine, Plane, Polyline, RadiusArc, Line, make_face, loft,
                       extrude, Box, Pos, mirror, export_stl)

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "outputs_reb")
TROUGH_ONLY = "--trough-only" in sys.argv
m = trimesh.load(os.path.join(HERE, "source_intake.stl"), force="mesh")
m.apply_translation([-(m.bounds[:, 0].mean()), -(m.bounds[:, 1].mean()), -m.bounds[0, 2]])
H = float(m.bounds[1, 2] - m.bounds[0, 2])


def loops_at(z, per_min=40.0):
    ss = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]); out = []
    for e in ss.entities:
        p = ss.vertices[e.points][:, :2]
        if len(p) < 6: continue
        per = float(np.hypot(*np.diff(np.vstack([p, p[0]]), axis=0).T).sum())
        if per < per_min: continue
        out.append((per, p))
    return out


def trough_ribbon(z):
    L = loops_at(z)
    cands = [p for _, p in L if p[:, 0].min() < -20 and p[:, 0].max() > 20 and p[:, 1].mean() < -30]
    return min(cands, key=lambda p: p[:, 1].mean()) if cands else None


def ear_ribbon(z, side=+1):
    L = loops_at(z)
    cands = [p for _, p in L if (p[:, 0].mean() * side) > 40 and (p[:, 1].max() - p[:, 1].min()) > 60]
    return max(cands, key=lambda p: p[:, 1].max() - p[:, 1].min()) if cands else None


def bigU_ribbon(z):
    """The upper saddle wall (shoulders rising to the horns, high y-centroid, spans x)."""
    L = loops_at(z)
    cands = [p for _, p in L if p[:, 0].min() < -40 and p[:, 0].max() > 40 and p[:, 1].mean() > 0]
    return max(cands, key=lambda p: p[:, 1].max() - p[:, 1].min()) if cands else None


def split_oi(loop):
    """Split a thin wall ribbon into OUTER + INNER face curves at its 2 free tips (max-y per x-side).
    Returns each as an open polyline (caller closes with a chord)."""
    L = loop.copy()
    rx = np.where(L[:, 0] > 0)[0]; lx = np.where(L[:, 0] < 0)[0]
    iR = rx[np.argmax(L[rx, 1])]; iL = lx[np.argmax(L[lx, 1])]
    a, b = sorted((iR, iL))
    arc1 = L[a:b + 1]; arc2 = np.vstack([L[b:], L[:a + 1]])
    ba = lambda p: (p[:, 0].max() - p[:, 0].min()) * (p[:, 1].max() - p[:, 1].min())
    outer, inner = (arc1, arc2) if ba(arc1) >= ba(arc2) else (arc2, arc1)
    return outer, inner


def closed_resamp(arc, N):
    """Open face curve -> closed fat loop (chord joins the 2 ends), arc-length resampled + anchored."""
    p = np.vstack([arc, arc[0]])                          # close with chord
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    u = np.linspace(0, d[-1], N, endpoint=False)
    q = np.c_[np.interp(u, d, p[:, 0]), np.interp(u, d, p[:, 1])]
    q = np.roll(q, -int(np.argmin(q[:, 1])), axis=0)      # anchor min-y, CCW -> loft-consistent
    a2 = np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])
    if a2 < 0:
        q = q[::-1]; q = np.roll(q, -int(np.argmin(q[:, 1])), axis=0)
    return q


def poly_face(zc, pts):
    with BuildSketch(Plane.XY.offset(zc)) as sk:
        with BuildLine():
            Polyline(*[(float(x), float(y)) for x, y in pts], close=True)
        make_face()
    return sk.sketch


def clean_face(zc, pts):
    """make_face via a shapely-validated polygon: buffer(0) repairs the self-intersection that makes the
    raw chord-closed inner curve a 'command not done'. Returns the largest valid ring as a planar face."""
    from shapely.geometry import Polygon as SPoly
    g = SPoly([(float(x), float(y)) for x, y in pts]).buffer(0)
    if g.geom_type == "MultiPolygon":
        g = max(g.geoms, key=lambda x: x.area)
    ring = np.asarray(g.exterior.coords)
    return poly_face(zc, ring)


def solid(d):
    s = d.solids() if hasattr(d, "solids") else []
    return max(s, key=lambda x: x.volume) if len(s) else d


def arcsec(zc, arcs):
    with BuildSketch(Plane.XY.offset(zc)) as sk:
        with BuildLine():
            for sx, sy, ex, ey, r, il in arcs:
                if il: Line((sx, sy), (ex, ey))
                else:
                    try: RadiusArc((sx, sy), (ex, ey), r)
                    except ValueError: Line((sx, sy), (ex, ey))
        make_face()
    return sk.sketch


def resamp_closed(p, N):
    p = np.vstack([p, p[0]]) if not np.allclose(p[0], p[-1]) else p
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    u = np.linspace(0, d[-1], N, endpoint=False)
    return np.c_[np.interp(u, d, p[:, 0]), np.interp(u, d, p[:, 1])]


def feature_solid(zsecs, N=240, straddle=True):
    """zsecs: list of (z, ribbon). EXTRUDE-STACK: per slab extrude the wall cross-section, union slabs.
    Extrude is robust where loft 'command not done's on these profiles. Each ribbon is its OWN feature
    (trough/bigU/ear), extracted separately -> no cross-feature smear.
      straddle=True  (trough/bigU, span x=0): split into outer-face D - inner-face D (robust thin wall).
      straddle=False (a single ear, one x-side): make_face the closed ribbon directly + extrude."""
    out = None
    for k, (z, rib) in enumerate(zsecs):
        dz = (zsecs[k + 1][0] - z) if k + 1 < len(zsecs) else 0.0
        if dz <= 0: continue
        try:
            if straddle:
                o, i = split_oi(rib)
                slab = solid(extrude(poly_face(z, closed_resamp(o, N)), amount=dz)
                             - extrude(poly_face(z, closed_resamp(i, N)), amount=dz))
            else:
                slab = solid(extrude(poly_face(z, resamp_closed(rib, N)), amount=dz))
        except Exception as e:
            print(f"   slab z={z:.1f} FAIL {str(e)[:40]}"); continue
        out = slab if out is None else solid(out + slab)
    return out


def split_caps(loop, N=160):
    """Split a thin wall ribbon at its 2 mutually-farthest points (the ribbon's real wall-end caps) into
    OUTER + INNER face polylines, each arc-length resampled. OUTER = the side whose chord-closed polygon has
    the LARGER area (guarantees outer-D contains inner-D so outer-D - inner-D = the wall, never a hole)."""
    P = loop
    D = np.sum((P[:, None, :] - P[None, :, :]) ** 2, axis=-1)
    i, j = np.unravel_index(np.argmax(D), D.shape); a, b = sorted((int(i), int(j)))
    s1 = P[a:b + 1]; s2 = np.vstack([P[b:], P[:a + 1]])
    def rs(p):
        d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        u = np.linspace(0, d[-1], N)
        return np.c_[np.interp(u, d, p[:, 0]), np.interp(u, d, p[:, 1])]
    s1, s2 = rs(s1), rs(s2)
    area = lambda p: trimesh.path.polygons.Polygon(np.vstack([p, p[0]])).area
    return (s1, s2) if area(s1) >= area(s2) else (s2, s1)   # (outer, inner) — outer encloses more


def thin_loops(z):
    """Only the open-mouth thin-WALL ribbons (area/perimeter ~1-3mm); excludes the fat body-annulus loops
    (area/per ~37) that appear at z>=13 -> filling those would make a solid disk = interior phantom."""
    out = []
    for per, loop in loops_at(z, per_min=40.0):
        a = trimesh.path.polygons.Polygon(loop).area if len(loop) > 3 else 0.0
        if a < 8.0 * per: out.append((per, loop))
    return out


# ---- BODY: closed annulus loft (clean only at z>=15), kept as fat OUTER + INNER solids (subtract at the end) ----
blv, bo, bi = [], [], []
for f in RE.DUCT_LEVELS_FRAC:
    z = f * H; o, i = RE.duct_loops_at(m, z)
    if o is None: continue
    blv.append(round(z, 2)); bo.append(RE.uniform_arcs(o)); bi.append(RE.uniform_arcs(i))
body_outer = solid(loft([arcsec(z, a) for z, a in zip(blv, bo)], ruled=True))
body_inner = solid(loft([arcsec(z, a) for z, a in zip(blv, bi)], ruled=True))
print(f"body O/I: vol={body_outer.volume:.0f}/{body_inner.volume:.0f} zlevels={blv[0]}..{blv[-1]}")


# ---- MOUTH: fat OUTER-D / INNER-D prisms per (z, loop). Each loop's outer-face region (closed by a chord
# at its 2 caps) is a FAT prism; fusing fat prisms welds cleanly (no thin-wall cap slivers). Open mouth stays
# open because regions exist ONLY where a wall loop exists. duct = (body_outer + mouth_outerD) - (body_inner
# + mouth_innerD): one subtract of two clean fat solids -> a watertight 2mm duct across the open<->closed seam.
MZ = list(np.arange(0.5, 14.01, 1.0))                       # open-mouth band up to the near-closed sections (z14)
OVL = 0.6                                                   # z-overlap so adjacent prisms interpenetrate -> weld
ZTOP = 16.0  # top prism (z14 near-annulus profile) meets body @15.7
outers, inners, ears = [body_outer], [body_inner], []
zthin = [z for z in MZ if thin_loops(z)]
for k, z in enumerate(MZ):
    L = thin_loops(z)
    if not L: continue
    nxt = next((zz for zz in MZ[k + 1:] if thin_loops(zz)), None)
    dz = (ZTOP - z) if (nxt is None or z >= zthin[-2]) else (nxt - z + OVL)
    for _, loop in L:
        spans = loop[:, 0].min() < -20 and loop[:, 0].max() > 20    # straddles x=0 -> trough/bigU/base
        try:
            if spans:                                              # fat outer-D - inner-D (cuts clean)
                o, i = split_caps(loop)
                outers.append(solid(extrude(clean_face(z, o), amount=dz)))
                inners.append(solid(extrude(clean_face(z, i), amount=dz)))
            else:                                                  # EAR fin: thin solid, +1.5 z to bridge base/bigU
                ears.append(solid(extrude(clean_face(z, resamp_closed(loop, 200)), amount=dz + 1.5)))
        except Exception as e:
            print(f"   z={z:.1f} loop FAIL {str(e)[:40]}")
print(f"prisms: {len(outers)-1} outer / {len(inners)-1} inner / {len(ears)} ear")
from build123d import Compound
def coerce(x):
    return Compound(children=list(x)) if x.__class__.__name__ == "ShapeList" else x
OUTER = coerce(outers[0].fuse(*outers[1:]))
INNER = coerce(inners[0].fuse(*inners[1:]))
print(f"OUTER solids={len(OUTER.solids())} INNER solids={len(INNER.solids())}")
duct = OUTER.cut(INNER)
for ear in ears:                                                   # iterative fuse (multi-fuse can blow up)
    res = coerce(duct.fuse(ear)); rs = [s for s in res.solids() if s.volume > 1.0]
    duct = max(rs, key=lambda s: s.volume) if rs else duct
real = [s for s in duct.solids() if s.volume > 1.0]
print(f"duct: solids={len(duct.solids())} real={len(real)} vols={[round(s.volume) for s in real]}")
if len(real) == 1:
    duct = real[0]
from OCP.ShapeFix import ShapeFix_Shape, ShapeFix_Solid
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing
from build123d import Solid, export_step
from OCP.TopoDS import TopoDS
w = duct.wrapped
if os.environ.get("UNIFY", "1") == "1":
    uni = ShapeUpgrade_UnifySameDomain(w, True, True, True); uni.Build(); w = uni.Shape()  # merge coplanar faces
sew = BRepBuilderAPI_Sewing(0.05, True, True, True, False); sew.Add(w); sew.Perform()  # stitch seam gaps
w = sew.SewedShape()
sf = ShapeFix_Shape(w); sf.SetPrecision(0.05); sf.SetMaxTolerance(0.2); sf.Perform(); w = sf.Shape()
try:                                                                                   # close shell -> solid
    from OCP.TopExp import TopExp_Explorer; from OCP.TopAbs import TopAbs_SHELL
    ex = TopExp_Explorer(w, TopAbs_SHELL); sh = TopoDS.Shell_s(ex.Current())
    fs = ShapeFix_Solid(); w = fs.SolidFromShell(sh)
except Exception as e:
    print(f"   solidify skip {str(e)[:40]}")
duct = Solid(w)
print(f"final: valid={duct.is_valid} vol={duct.volume:.0f}")
p = os.path.join(OUT, "_m6.stl"); export_stl(duct, p)
export_step(duct, os.path.join(OUT, "_m6.step"))
print("exported")

# ---- MEASURE both directions ----
reb = trimesh.load(p, force="mesh")
print(f"reb: components={len(reb.split(only_watertight=False))} watertight={reb.is_watertight} "
      f"vol={reb.volume:.0f} z[{reb.bounds[0,2]:.1f},{reb.bounds[1,2]:.1f}]")
reb.apply_translation([-(reb.bounds[:, 0].mean()), -(reb.bounds[:, 1].mean()), -reb.bounds[0, 2]])
for A, B, t in [(m, reb, "src->reb"), (reb, m, "reb->src")]:
    pp, _ = trimesh.sample.sample_surface(A, 60000, seed=4); dd = trimesh.proximity.closest_point(B, pp)[1]; zz = pp[:, 2]
    for lo, hi in [(0, 14), (14, 157), (0, 157)]:
        s = (zz >= lo) & (zz < hi); q = dd[s]
        if not len(q): print(f"  {t} z{lo:3d}-{hi:3d}: EMPTY"); continue
        print(f"  {t} z{lo:3d}-{hi:3d}: med {np.median(q):.2f} p95 {np.percentile(q,95):.2f} cov@2mm {100*np.mean(q<2):.1f}%")
print("OK")
