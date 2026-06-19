"""Feature-based mouth v5 — EXTRUDE-STACK (no ThruSections). Per z-slab, extrude the REAL split outer
face minus the REAL split inner face (so ears + bayonet steps + clean tips survive), union the slabs,
fuse to the body ruled-loft, cut the open top, add the lip. extrude+boolean are robust where loft fails.

Run: PYTHONUTF8=1 python -u spike/mouth_build5.py
"""
import os, sys, numpy as np, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reverse_engineer as RE
from shapely.geometry import Polygon
from build123d import (BuildSketch, BuildLine, Plane, Polyline, RadiusArc, Line, make_face, loft,
                       extrude, Box, Pos, export_stl, export_step)

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "outputs_reb")
m = trimesh.load(os.path.join(HERE, "source_intake.stl"), force="mesh")
m.apply_translation([-(m.bounds[:, 0].mean()), -(m.bounds[:, 1].mean()), -m.bounds[0, 2]])
H = float(m.bounds[1, 2] - m.bounds[0, 2])


def largest_ribbon(z):
    ss = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]); best, bl = None, -1
    for e in ss.entities:
        p = ss.vertices[e.points][:, :2]
        if len(p) < 8: continue
        per = float(np.hypot(*np.diff(np.vstack([p, p[0]]), axis=0).T).sum())
        if per > bl: bl, best = per, p
    return best


def split_faces(loop):
    rx = np.where(loop[:, 0] > 0)[0]; lx = np.where(loop[:, 0] < 0)[0]
    iR = rx[np.argmax(loop[rx, 1])]; iL = lx[np.argmax(loop[lx, 1])]
    a, b = sorted((iR, iL))
    arc1 = loop[a:b + 1]; arc2 = np.vstack([loop[b:], loop[:a + 1]])
    ba = lambda p: (p[:, 0].max() - p[:, 0].min()) * (p[:, 1].max() - p[:, 1].min())
    return (arc1, arc2) if ba(arc1) >= ba(arc2) else (arc2, arc1)


def face(zc, pts):
    with BuildSketch(Plane.XY.offset(zc)) as sk:
        with BuildLine():
            Polyline(*[(float(x), float(y)) for x, y in pts], close=True)
        make_face()
    return sk.sketch


def solid(d):
    s = d.solids() if hasattr(d, "solids") else []
    return max(s, key=lambda x: x.volume) if len(s) else d


# ---- MOUTH extrude-stack (z0 -> ZTOP), real split faces per slab ----
ZTOP = 14.0
zs = np.arange(0.5, ZTOP + 0.01, 1.5)
mouth = None
WALL = 2.0
for k, z in enumerate(zs):
    dz = (zs[k + 1] - z) if k + 1 < len(zs) else (ZTOP - z + 0.5)
    o, isplit = split_faces(largest_ribbon(z))             # real OUTER + INNER faces (ears + bayonet steps)
    slab = None
    try:                                                   # preferred: real split inner -> faithful 2mm wall
        slab = solid(extrude(face(z, o), amount=dz) - extrude(face(z, isplit), amount=dz))
    except Exception:
        slab = None
    if slab is None or slab.volume < 50:                   # fallback: offset inner (robust) where split fails
        ip = Polygon(o).buffer(-WALL)
        if ip.geom_type == "MultiPolygon": ip = max(ip.geoms, key=lambda g: g.area)
        try:
            slab = solid(extrude(face(z, o), amount=dz) - extrude(face(z, np.array(ip.exterior.coords)), amount=dz))
        except Exception as e:
            print(f"slab z={z:.1f} FAIL {str(e)[:50]}"); continue
    mouth = slab if mouth is None else solid(mouth + slab)
print(f"mouth stack: valid={mouth.is_valid} vol={mouth.volume:.0f} faces={len(mouth.faces())}")

# ---- BODY ruled loft (real saddle) z >= ZTOP ----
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
blv, bo, bi = [ZTOP], [], []
o0, i0 = RE.duct_loops_at(m, 15.5); bo.append(RE.uniform_arcs(o0)); bi.append(RE.uniform_arcs(i0))
for f in RE.DUCT_LEVELS_FRAC:
    z = f * H; o, i = RE.duct_loops_at(m, z)
    if o is None: continue
    blv.append(round(z, 2)); bo.append(RE.uniform_arcs(o)); bi.append(RE.uniform_arcs(i))
body = solid(loft([arcsec(z, a) for z, a in zip(blv, bo)], ruled=True)
             - loft([arcsec(z, a) for z, a in zip(blv, bi)], ruled=True))
print(f"body: valid={body.is_valid} vol={body.volume:.0f}")

duct = solid(body + mouth)                                  # fuse
duct = solid(duct - (Pos(0, 122.5, 6.75) * Box(156, 155, 13.5)))   # open-top cut
# sealing lip
lp = RE.lip_band(m, 0.5 * (RE.LIP_Z0 + RE.LIP_Z1))
duct = solid(duct + extrude(face(RE.LIP_Z0, lp), amount=RE.LIP_Z1 - RE.LIP_Z0))
print(f"fused+cut+lip: valid={duct.is_valid} vol={duct.volume:.0f} faces={len(duct.faces())}")
p = os.path.join(OUT, "_m5.stl"); export_stl(duct, p)

# honest both-direction surface measure
reb0 = trimesh.load(p, force="mesh")
for mm in (reb0,): mm.apply_translation([-(mm.bounds[:, 0].mean()), -(mm.bounds[:, 1].mean()), -mm.bounds[0, 2]])
sm = trimesh.load(os.path.join(HERE, "source_intake.stl"), force="mesh")
sm.apply_translation([-(sm.bounds[:, 0].mean()), -(sm.bounds[:, 1].mean()), -sm.bounds[0, 2]])
for A, B, t in [(sm, reb0, "src->reb"), (reb0, sm, "reb->src")]:
    pp, _ = trimesh.sample.sample_surface(A, 60000, seed=4); dd = trimesh.proximity.closest_point(B, pp)[1]; zz = pp[:, 2]
    for lo, hi in [(0, 14), (0, 157)]:
        s = (zz >= lo) & (zz < hi); q = dd[s]
        print(f"  {t} z{lo}-{hi}: med {np.median(q):.2f} p95 {np.percentile(q,95):.2f} cov@2mm {100*np.mean(q<2):.1f}%")

# render bottom vs source
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
reb = trimesh.load(p, force="mesh"); reb.apply_translation([-(reb.bounds[:, 0].mean()), -(reb.bounds[:, 1].mean()), -reb.bounds[0, 2]])
fig = plt.figure(figsize=(15, 6))
for col, (mm, t, c) in enumerate([(m, "SOURCE", "tan"), (reb, "REBUILD v5 extrude-stack", "lightgreen")]):
    for row, (az, el) in enumerate([(-60, 20), (0, 78)]):
        keep = mm.triangles_center[:, 2] < 16; ax = fig.add_subplot(2, 2, row * 2 + col + 1, projection="3d")
        ax.add_collection3d(Poly3DCollection(mm.triangles[keep], alpha=0.6, facecolor=c, edgecolor="0.35", linewidths=0.1))
        ax.set_xlim(-100, 100); ax.set_ylim(-100, 100); ax.set_zlim(0, 16); ax.set_box_aspect((200, 200, 32))
        ax.view_init(elev=el, azim=az); ax.set_title(t if row == 0 else "")
plt.tight_layout(); plt.savefig(os.path.join(HERE, "mouth_build5.png"), dpi=110); print("wrote spike/mouth_build5.png")
