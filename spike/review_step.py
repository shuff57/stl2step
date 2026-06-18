"""Review the exported analytic STEP (B-rep) — validity, watertightness, surface-type census
(plane/cylinder/cone/torus/bspline...), bbox, volume. Confirms the part is genuinely analytic
(no frozen freeform patches) and matches the parametric intent. Run:
PYTHONUTF8=1 python -u spike/review_step.py [path]"""
import sys, os
from collections import Counter
from build123d import import_step
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import (GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Cone, GeomAbs_Sphere,
                         GeomAbs_Torus, GeomAbs_BezierSurface, GeomAbs_BSplineSurface,
                         GeomAbs_SurfaceOfRevolution, GeomAbs_SurfaceOfExtrusion, GeomAbs_OffsetSurface)
from OCP.BRepCheck import BRepCheck_Analyzer

NAMES = {GeomAbs_Plane: "plane", GeomAbs_Cylinder: "cylinder", GeomAbs_Cone: "cone",
         GeomAbs_Sphere: "sphere", GeomAbs_Torus: "torus", GeomAbs_BezierSurface: "bezier",
         GeomAbs_BSplineSurface: "BSPLINE(freeform!)", GeomAbs_SurfaceOfRevolution: "revolution",
         GeomAbs_SurfaceOfExtrusion: "extrusion", GeomAbs_OffsetSurface: "offset"}

path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "outputs_bezel", "assembly.step")
print(f"STEP: {path}")
part = import_step(path)
solids = part.solids()
print(f"solids={len(solids)}  valid={part.is_valid}  volume={part.volume:.0f} mm^3")
bb = part.bounding_box()
print(f"bbox X[{bb.min.X:.2f},{bb.max.X:.2f}] Y[{bb.min.Y:.2f},{bb.max.Y:.2f}] Z[{bb.min.Z:.2f},{bb.max.Z:.2f}]"
      f"  -> OD~{max(bb.max.X-bb.min.X, bb.max.Y-bb.min.Y):.2f}  H={bb.max.Z-bb.min.Z:.2f}")

# OCC validity
shp = part.wrapped
print(f"BRepCheck valid={BRepCheck_Analyzer(shp).IsValid()}")

# surface-type census + radius readout for cones/cylinders
cens = Counter(); cones = []; cyls = []
for f in part.faces():
    s = BRepAdaptor_Surface(f.wrapped)
    t = s.GetType(); cens[t] += 1
    if t == GeomAbs_Cone:
        c = s.Cone(); cones.append((round(c.RefRadius(), 2), round(c.SemiAngle() * 57.2958, 1)))
    elif t == GeomAbs_Cylinder:
        cyls.append(round(s.Cylinder().Radius(), 2))
print(f"faces={len(part.faces())}  edges={len(part.edges())}")
print("surface-type census:")
for t, n in cens.most_common():
    print(f"   {NAMES.get(t, t):22} {n}")
if cyls: print(f"cylinder radii: {sorted(set(cyls))}")
if cones: print(f"cone (refR, halfangle deg): {sorted(set(cones))[:12]}")
freeform = cens.get(GeomAbs_BSplineSurface, 0) + cens.get(GeomAbs_BezierSurface, 0)
# NUANCE: a helical thread swept along a helix has NO analytic STEP surface type (no helicoid
# primitive), so OCCT stores it as B-splines. That is a deterministic PARAMETRIC SWEEP of an
# analytic profile — allowed. What is BANNED is a B-spline FIT to point-cloud/scan data (a frozen
# freeform patch). Heuristic: if the only freeform faces sit in the thread z-band and the body is
# analytic (stage1 = 0 freeform), they are the thread sweep, not a fit.
if not freeform:
    print("\nFREEFORM faces = 0   OK (fully analytic)")
else:
    zsled = []
    for f in part.faces():
        s = BRepAdaptor_Surface(f.wrapped)
        if s.GetType() in (GeomAbs_BSplineSurface, GeomAbs_BezierSurface):
            zb = f.bounding_box(); zsled.append((round(zb.min.Z, 1), round(zb.max.Z, 1)))
    zlo = min(z[0] for z in zsled); zhi = max(z[1] for z in zsled)
    print(f"\nFREEFORM (bspline/bezier) faces = {freeform}; all within z[{zlo},{zhi}]")
    print("   -> expected if this is the helical THREAD (parametric sweep, no analytic helicoid type).")
    print("   -> BANNED only if these are NURBS fit to scan points (a frozen freeform patch).")
