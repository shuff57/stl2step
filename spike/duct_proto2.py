"""Duct rebuild v2 — exploit BILATERAL MIRROR SYMMETRY (x=0, verified median 0.79mm) to kill the loft
twist, and SPLIT the top port ring from the morphing body.

Experiment 1 (this file): does CONSISTENT correspondence (K points at equal arc-length, anchored at the
x=0 saddle bottom = min-y, CCW) loft without the twist? Build each section as a K-point polyline face,
loft outer & inner, subtract. Measure body alignment vs source (port-aligned). If the body goes blue,
correspondence was the bug -> then make it analytic (arcs) + mirror-symmetric + port-split.
Run: PYTHONUTF8=1 python -u spike/duct_proto2.py"""
import os, numpy as np, trimesh
from build123d import BuildSketch, BuildLine, Plane, Polyline, make_face, loft, export_stl
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "source_intake.stl")
m = trimesh.load(SRC, force="mesh")
m.apply_translation([-(m.bounds[:, 0].mean()), -(m.bounds[:, 1].mean()), -m.bounds[0, 2]])
T = float(m.bounds[1, 2] - m.bounds[0, 2])


def loops_at(zc, N=160):
    """Outer + inner loops, each resampled to N points, anchored at min-y (the x=0 saddle bottom,
    a CONSISTENT landmark across every section), forced CCW. None if not 2 clean loops."""
    sec = m.section(plane_origin=[0, 0, zc], plane_normal=[0, 0, 1])
    if sec is None:
        return None, None
    P, _ = sec.to_2D()
    polys = sorted([(trimesh.path.polygons.Polygon(d).area, d) for d in P.discrete
                    if len(d) > 8 and trimesh.path.polygons.Polygon(d).area > 2000], reverse=True)
    if len(polys) < 2:
        return None, None

    def prep(d):
        dd = np.r_[0, np.cumsum(np.hypot(*np.diff(d, axis=0).T))]
        u = np.linspace(0, dd[-1], N, endpoint=False)
        loop = np.c_[np.interp(u, dd, d[:, 0]), np.interp(u, dd, d[:, 1])]
        loop = np.roll(loop, -int(np.argmin(loop[:, 1])), axis=0)         # anchor at min-y (x=0 bottom)
        a2 = np.sum(loop[:, 0] * np.roll(loop[:, 1], -1) - np.roll(loop[:, 0], -1) * loop[:, 1])
        return loop if a2 > 0 else loop[::-1]
    return prep(polys[0][1]), prep(polys[1][1])


def section(zc, loop):
    with BuildSketch(Plane.XY.offset(zc)) as sk:
        with BuildLine():
            Polyline(*[(float(x), float(y)) for x, y in loop], close=True)
        make_face()
    return sk.sketch


def main():
    LEVELS = [16, 30, 50, 75, 100, 125, 145, 154]
    outs, ins = {}, {}
    for z in LEVELS:
        o, i = loops_at(z)
        if o is not None:
            outs[z], ins[z] = o, i
    zs = [z for z in LEVELS if z in outs]
    skirt_o = [section(2.0, outs[zs[0]])]; skirt_i = [section(2.0, ins[zs[0]])]
    outer = loft(skirt_o + [section(z, outs[z]) for z in zs])
    inner = loft(skirt_i + [section(z, ins[z]) for z in zs])
    duct = outer - inner
    print(f"[v2] valid={duct.is_valid} vol={duct.volume:.0f} faces={len(duct.faces())} solids={len(duct.solids())}")
    out = os.path.join(HERE, "outputs_reb", "duct_v2.stl"); export_stl(duct, out)

    # measure body alignment vs source, port-aligned
    def portc(mm):
        pts = np.vstack(trimesh.intersections.mesh_plane(mm, plane_normal=[0, 0, 1],
              plane_origin=[0, 0, mm.bounds[0, 2] + 0.95 * (mm.bounds[1, 2] - mm.bounds[0, 2])]))[:, :2]
        x, y = pts[:, 0], pts[:, 1]; A = np.c_[2 * x, 2 * y, np.ones(len(x))]; b = x * x + y * y
        cx, cy, _ = np.linalg.lstsq(A, b, rcond=None)[0]; mm.apply_translation([-cx, -cy, -mm.bounds[0, 2]]); return mm
    s = portc(trimesh.load(SRC, force="mesh")); r = portc(trimesh.load(out, force="mesh"))
    sp, _ = trimesh.sample.sample_surface(s, 80000, seed=0); rp, _ = trimesh.sample.sample_surface(r, 80000, seed=0)
    d = cKDTree(rp).query(sp)[0]
    for lab, mask in [("body z>16", sp[:, 2] > 16), ("mouth z<16", sp[:, 2] < 16)]:
        dd = d[mask]
        print(f"  {lab:12} cover@1.5={np.mean(dd < 1.5) * 100:4.1f}% @3={np.mean(dd < 3) * 100:4.1f}% median={np.median(dd):.2f}")


if __name__ == "__main__":
    main()
