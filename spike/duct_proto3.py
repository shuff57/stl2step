"""Duct rebuild v3 — SYMMETRY + PORT SPLIT (per the catalog + user guidance).
- Bilateral mirror about x=0 (verified exact, median 0.10mm): build the HALF (x>=0) and mirror.
- Each half-section is pinned at its two x=0 crossings (bottom + top), a CONSISTENT landmark at every
  z -> the loft cannot twist asymmetrically (the v1 twist came from a drifting anchor).
- Port SPLIT: loft the saddle body only to z~120 (still saddle), then a straight R75/R73 collar to the
  top -> the loft never has to morph into the small circle (the part that twisted).
- Wall 2.0mm, port R75out/R73in, centered (catalog). Mouth (z<14) deferred to the next pass.
Run: PYTHONUTF8=1 python -u spike/duct_proto3.py"""
import os, numpy as np, trimesh
from build123d import (BuildSketch, BuildLine, Plane, Polyline, Circle, Pos, make_face, loft, extrude,
                       Mode, mirror, export_stl, Axis)

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "source_intake.stl")
m = trimesh.load(SRC, force="mesh")
m.apply_translation([-(m.bounds[:, 0].mean()), -(m.bounds[:, 1].mean()), -m.bounds[0, 2]])
T = float(m.bounds[1, 2] - m.bounds[0, 2])
PORT_R, WALL = 75.0, 2.0


def half_profile(loop2d, K=40):
    """Right half (x>=0) of a closed loop, ordered bottom->top, pinned to x=0 at both ends, K points."""
    d = loop2d
    dd = np.r_[0, np.cumsum(np.hypot(*np.diff(d, axis=0).T))]
    u = np.linspace(0, dd[-1], 400, endpoint=False)
    loop = np.c_[np.interp(u, dd, d[:, 0]), np.interp(u, dd, d[:, 1])]
    loop = np.roll(loop, -int(np.argmin(loop[:, 1])), axis=0)            # start at bottom (x=0, min y)
    if int(np.argmax(loop[:, 0])) > len(loop) // 2:                      # right side (max x) must come
        loop = np.r_[loop[:1], loop[1:][::-1]]                           # first -> else reverse direction
    xs = loop[:, 0]
    k = next((i for i in range(2, len(loop)) if xs[i] < 0), len(loop))   # first crossing to x<0 = top
    half = loop[:k]
    half = half[half[:, 0] >= -0.5]
    # pin endpoints exactly on the symmetry plane (the part is symmetric -> bottom & top are at x=0)
    half = np.vstack([[0.0, half[0, 1]], half, [0.0, half[-1, 1]]])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(half, axis=0).T))]
    uu = np.linspace(0, s[-1], K)
    out = np.c_[np.interp(uu, s, half[:, 0]), np.interp(uu, s, half[:, 1])]
    keep = [out[0]]                                                      # drop near-coincident points
    for p in out[1:]:
        if np.hypot(*(p - keep[-1])) > 0.3:
            keep.append(p)
    return np.array(keep)


def loops_at(zc):
    sec = m.section(plane_origin=[0, 0, zc], plane_normal=[0, 0, 1])
    if sec is None:
        return None, None
    P, _ = sec.to_2D()
    polys = sorted([(trimesh.path.polygons.Polygon(d).area, d) for d in P.discrete
                    if len(d) > 8 and trimesh.path.polygons.Polygon(d).area > 2000], reverse=True)
    if len(polys) < 2:
        return None, None
    return half_profile(polys[0][1]), half_profile(polys[1][1])


def half_face(zc, prof):
    with BuildSketch(Plane.XY.offset(zc)) as sk:
        with BuildLine():
            Polyline(*[(float(x), float(y)) for x, y in prof], close=True)   # closes via the x=0 chord
        make_face()
    return sk.sketch


def main():
    LEVELS = [16, 30, 50, 75, 100, 120]                                 # saddle body; collar handles >120
    outs, ins = {}, {}
    for z in LEVELS:
        o, i = loops_at(z)
        if o is not None:
            outs[z], ins[z] = o, i
    zs = [z for z in LEVELS if z in outs]
    print("levels", zs)
    ho = loft([half_face(2.0, outs[zs[0]])] + [half_face(z, outs[z]) for z in zs])   # skirt z2 + body
    hi = loft([half_face(2.0, ins[zs[0]])] + [half_face(z, ins[z]) for z in zs])
    half_tube = ho - hi
    body = half_tube + mirror(half_tube, about=Plane.YZ)                 # mirror across x=0, union
    # straight port collar z120->157 (annulus R75/R73), centered (catalog: centered, y~-0.85 ~ 0)
    with BuildSketch(Plane.XY.offset(120)) as cs:
        Circle(PORT_R); Circle(PORT_R - WALL, mode=Mode.SUBTRACT)
    collar = extrude(cs.sketch, amount=T - 120)
    duct = body + collar
    sl = duct.solids()
    duct = max(sl, key=lambda s: s.volume) if len(sl) > 1 else duct
    print(f"[v3] valid={duct.is_valid} vol={duct.volume:.0f} faces={len(duct.faces())} solids={len(duct.solids())}")
    export_stl(duct, os.path.join(HERE, "outputs_reb", "duct_v3.stl"))
    print("wrote outputs_reb/duct_v3.stl")


if __name__ == "__main__":
    main()
