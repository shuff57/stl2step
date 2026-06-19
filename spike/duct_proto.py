"""PROTOTYPE lofted-duct reverse-engineer. Loft the main tube from ANALYTIC arc-wire sections
(outer + inner), z~14 (first clean double-wall) -> top. Bottom lip + clip-ears deferred (the
documented residual, like the bezel text). Verifies the no-freeform loft builds a valid hollow duct
and measures the key features. Run: PYTHONUTF8=1 python -u spike/duct_proto.py"""
import os, numpy as np, trimesh
from build123d import (BuildPart, BuildSketch, BuildLine, Plane, RadiusArc, Line, make_face, loft,
                       Mode, export_stl, export_step)

HERE = os.path.dirname(os.path.abspath(__file__))
m = trimesh.load(os.path.join(HERE, "source_intake.stl"), force="mesh")
m.apply_translation([-(m.bounds[:, 0].mean()), -(m.bounds[:, 1].mean()), -m.bounds[0, 2]])
T = float(m.bounds[1, 2] - m.bounds[0, 2])


def circ_fit(P):
    x, y = P[:, 0], P[:, 1]; A = np.c_[2 * x, 2 * y, np.ones(len(x))]; b = x * x + y * y
    cx, cy, c = np.linalg.lstsq(A, b, rcond=None)[0]; R = float(np.sqrt(c + cx * cx + cy * cy))
    return cx, cy, R, float(np.abs(np.hypot(x - cx, y - cy) - R).max())


def arc_decomp(loop, tol=0.6, mp=4):
    """Greedy tangent-arc fit of a closed ordered loop -> [(start, end, signed_radius, is_line)]."""
    n = len(loop); brk = [0]; i = 0
    while i < n - 1:
        j = i + mp; last = j
        while j <= n:
            seg = loop[i:j + 1] if j < n else np.vstack([loop[i:], loop[:1]])
            if circ_fit(seg)[3] < tol:
                last = j; j += 1
            else:
                break
        brk.append(min(last, n)); i = last
    # distinct, well-spaced breakpoints (>= mp apart, circularly) so no arc gets a zero-length chord
    raw = sorted(set(b % n for b in brk)); brk = []
    for b in raw:
        if not brk or b - brk[-1] >= mp:
            brk.append(b)
    if len(brk) >= 2 and (n - brk[-1]) + brk[0] < mp:           # last wrap too short -> drop it
        brk.pop()
    if len(brk) < 4:                                            # near-circular section fits as one
        brk = [0, n // 4, n // 2, 3 * n // 4]                  # circle -> 4 arcs (still closes cleanly)
    out = []
    for k in range(len(brk)):
        a, b = brk[k], brk[(k + 1) % len(brk)]
        seg = loop[a:b + 1] if b > a else np.vstack([loop[a:], loop[:b + 1]])
        s, e, mid = loop[a], loop[b], seg[len(seg) // 2]
        chord = e - s
        if np.hypot(*chord) < 1.0:                              # degenerate -> skip (keeps wire closed)
            continue
        if len(seg) < 3:
            out.append((s, e, 0.0, True)); continue
        cx, cy, R, _ = circ_fit(seg)
        side = np.sign(chord[0] * (mid - s)[1] - chord[1] * (mid - s)[0])
        is_line = R > 1000 or R < np.hypot(*chord) / 2 * 1.002
        out.append((s, e, float(side * R), bool(is_line)))
    return out


def _anchor(loop):
    """Roll a closed loop so index 0 is the rightmost point + force CCW winding, so sections across z
    CORRESPOND (OCCT loft connects wires vertex-to-vertex; a consistent start + winding is required)."""
    i0 = int(np.argmax(loop[:, 0]))
    loop = np.roll(loop, -i0, axis=0)
    area2 = np.sum(loop[:, 0] * np.roll(loop[:, 1], -1) - np.roll(loop[:, 0], -1) * loop[:, 1])
    return loop if area2 > 0 else loop[::-1]


def loops_at(zc):
    """Outer + inner anchored loops (uniform-resampled) at height zc, or (None,None) if not 2 clean loops."""
    sec = m.section(plane_origin=[0, 0, zc], plane_normal=[0, 0, 1])
    if sec is None:
        return None, None
    P, _ = sec.to_2D()
    polys = [(trimesh.path.polygons.Polygon(d).area, d) for d in P.discrete if len(d) > 8]
    polys = [p for p in polys if p[0] > 2000]                  # drop tiny ear fragments
    if len(polys) < 2:
        return None, None
    polys.sort(reverse=True)

    def resamp(d, N=240):
        dd = np.r_[0, np.cumsum(np.hypot(*np.diff(d, axis=0).T))]
        u = np.linspace(0, dd[-1], N, endpoint=False)
        return _anchor(np.c_[np.interp(u, dd, d[:, 0]), np.interp(u, dd, d[:, 1])])
    return resamp(polys[0][1]), resamp(polys[1][1])            # outer (biggest), inner (2nd)


def uniform_arcs(loop, K=32, arc_tol=0.7):
    """K segments at fixed perimeter fractions (CONSISTENT edge count across sections -> OCCT loft
    corresponds them). A span is an ARC only if a circle fits it well (residual < arc_tol) and the
    radius is sane; otherwise a LINE. Both are analytic (no splines) -> rule-clean. Finer K keeps the
    corner spans short so a line approximates them within tolerance."""
    n = len(loop); brk = [round(k * n / K) for k in range(K)]
    out = []
    for k in range(K):
        a, b = brk[k], brk[(k + 1) % K]
        seg = loop[a:b + 1] if b > a else np.vstack([loop[a:], loop[:b + 1]])
        s, e, mid = loop[a], loop[b], seg[len(seg) // 2]
        chord = e - s; clen = np.hypot(*chord)
        if len(seg) < 4 or clen < 1e-6:
            out.append((s, e, 0.0, True)); continue
        cx, cy, R, md = circ_fit(seg)
        if md > arc_tol or R > 800 or R < clen / 2 * 1.02:     # bad/degenerate arc -> line
            out.append((s, e, 0.0, True)); continue
        side = np.sign(chord[0] * (mid - s)[1] - chord[1] * (mid - s)[0])
        out.append((s, e, float(side * R), False))
    return out


def make_section(zc, loop):
    """A placed Sketch (arc-wire face) at height zc, for loft()."""
    with BuildSketch(Plane.XY.offset(zc)) as sk:
        with BuildLine():
            for s, e, r, is_line in uniform_arcs(loop):
                p0, p1 = (float(s[0]), float(s[1])), (float(e[0]), float(e[1]))
                Line(p0, p1) if is_line else RadiusArc(p0, p1, r)
        make_face()
    return sk.sketch


ZS = [16, 30, 50, 75, 100, 125, 145, 154]                      # clean double-wall band (z=14 mouth fails)
Z_BASE = 2.0                                                   # straight skirt down to ~base (mouth deferred)


def main():
    outs, ins = {}, {}
    for z in ZS:
        o, i = loops_at(z)
        if o is not None:
            outs[z], ins[z] = o, i
    zs = [z for z in ZS if z in outs]
    print(f"loft levels with clean double-wall: {zs}")
    # extend a straight skirt from the lowest clean profile down to the base (the mouth lip + clip-ears
    # are deferred — the documented residual, like the bezel text). Preserves overall height.
    zlo = zs[0]
    osec = [make_section(Z_BASE, outs[zlo])] + [make_section(z, outs[z]) for z in zs]
    isec = [make_section(Z_BASE, ins[zlo])] + [make_section(z, ins[z]) for z in zs]
    outer = loft(osec); inner = loft(isec)
    duct = outer - inner
    print(f"[duct] valid={duct.is_valid} vol={duct.volume:.0f} faces={len(duct.faces())} solids={len(duct.solids())}")

    OUT = os.path.join(HERE, "outputs_reb"); os.makedirs(OUT, exist_ok=True)
    export_stl(duct, os.path.join(OUT, "reb.stl")); export_step(duct, os.path.join(OUT, "reb.step"))
    print("wrote outputs_reb/reb.stl")


if __name__ == "__main__":
    main()
