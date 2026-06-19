"""Probe the OUTER loop through the mouth band (z 0-16). For each level, list the closed loops by area
and the largest loop's bbox + point count, to see whether a single clean closed outer curve exists to
extend the outer loft down to z=0 (the ears drive bbox X). Raw-3D only.

Run: PYTHONUTF8=1 python -u spike/diag_mouthouter.py
"""
import os, sys, numpy as np, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

HERE = os.path.dirname(os.path.abspath(__file__))
m = trimesh.load(os.path.join(HERE, "source_intake.stl"), force="mesh")
m.apply_translation([-(m.bounds[:, 0].mean()), -(m.bounds[:, 1].mean()), -m.bounds[0, 2]])
H = float(m.bounds[1, 2] - m.bounds[0, 2])

for z in [0.5, 2, 4, 6, 8, 10, 12, 14, 16]:
    ss = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if ss is None:
        print(f"z={z:5.1f}  no section"); continue
    loops = []
    for e in ss.entities:
        pts = ss.vertices[e.points][:, :2]
        if len(pts) < 5: continue
        poly = trimesh.path.polygons.Polygon(pts)
        loops.append((poly.area if poly.is_valid else -1, len(pts), pts))
    loops.sort(key=lambda t: t[0], reverse=True)
    desc = []
    for a, n, pts in loops[:4]:
        bx = pts[:, 0].max() - pts[:, 0].min(); by = pts[:, 1].max() - pts[:, 1].min()
        desc.append(f"A={a:7.0f} n={n:3d} bbox={bx:5.1f}x{by:5.1f} y[{pts[:,1].min():6.1f},{pts[:,1].max():6.1f}]")
    print(f"z={z:5.1f}  nloops={len(loops)}  " + "  |  ".join(desc))
