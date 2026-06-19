"""Stop guessing — SEE it. For one consistently-bad level (f=0.19), overlay: source loop (black),
the segment breakpoints fed to arcs (blue dots), and build123d's ACTUAL extruded section (red). Also
report face/solid validity and how many loops the section returns.

Run: PYTHONUTF8=1 python -u spike/diag_overlay1.py
"""
import os, sys, numpy as np, trimesh
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reverse_engineer as RE
from build123d import BuildSketch, BuildLine, Plane, RadiusArc, ThreePointArc, Line, make_face, extrude, export_stl

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "outputs_reb")
m = trimesh.load(os.path.join(HERE, "source_intake.stl"), force="mesh")
m.apply_translation([-(m.bounds[:, 0].mean()), -(m.bounds[:, 1].mean()), -m.bounds[0, 2]])
H = float(m.bounds[1, 2] - m.bounds[0, 2])

z = 0.19 * H
o, _ = RE.duct_loops_at(m, z, N=480)
arcs = RE.uniform_arcs(o, K=32)
brk = np.array([(a[0], a[1]) for a in arcs])
# midpoints (real loop points) for the ThreePointArc comparison
n = len(o); bp = [round(k * n / 32) for k in range(32)]
mids = [o[(bp[k] + bp[(k + 1) % 32] if bp[(k + 1) % 32] > bp[k] else bp[k] + n + bp[(k + 1) % 32]) // 2 % n] for k in range(32)]

with BuildSketch(Plane.XY) as sk:
    with BuildLine():
        for k, (sx, sy, ex, ey, r, is_line) in enumerate(arcs):
            (Line((sx, sy), (ex, ey)) if is_line else ThreePointArc((sx, sy), tuple(mids[k]), (ex, ey)))
    f = make_face()
print("sketch face area:", sk.sketch.area, " valid:", sk.sketch.is_valid)
solid = extrude(sk.sketch, amount=20)
print("solid valid:", solid.is_valid, " vol:", solid.volume, " faces:", len(solid.faces()))
p = os.path.join(OUT, "_ov.stl"); export_stl(solid, p)
mm = trimesh.load(p, force="mesh")
ss = mm.section(plane_origin=[0, 0, 10], plane_normal=[0, 0, 1])
# RAW 3D vertices (drop z) — avoids to_2D()'s best-fit-plane reframing
ent = max(ss.entities, key=lambda e: len(e.points))
reb = ss.vertices[ent.points][:, :2]
# also show the to_2D version to expose the frame offset
P, _ = ss.to_2D()
disc2 = max(P.discrete, key=lambda d: trimesh.path.polygons.Polygon(d).area if len(d) > 4 else 0)
print("raw-3D section y-range:", round(reb[:,1].min(),1), round(reb[:,1].max(),1),
      " to_2D y-range:", round(disc2[:,1].min(),1), round(disc2[:,1].max(),1),
      " source y-range:", round(o[:,1].min(),1), round(o[:,1].max(),1))

plt.figure(figsize=(9, 9))
plt.plot(o[:, 0], o[:, 1], "k-", lw=1, label="source loop")
plt.plot(reb[:, 0], reb[:, 1], "r-", lw=1, label="build123d section")
plt.plot(brk[:, 0], brk[:, 1], "b.", ms=8, label="arc breakpoints")
for i, (x, y) in enumerate(brk):
    plt.text(x, y, str(i), fontsize=7, color="blue")
plt.axis("equal"); plt.legend(); plt.title(f"f=0.19 z={z:.1f}  K=32 N=480")
plt.savefig(os.path.join(HERE, "diag_overlay1.png"), dpi=110)
print("wrote spike/diag_overlay1.png")
