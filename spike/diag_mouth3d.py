"""Definitive 3D look at the mouth: render the bottom 20mm of the source mesh from 4 angles so the
flange/ear/floor/lip structure is unambiguous before choosing a build recipe.

Run: PYTHONUTF8=1 python -u spike/diag_mouth3d.py
"""
import os, sys, numpy as np, trimesh
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

HERE = os.path.dirname(os.path.abspath(__file__))
m = trimesh.load(os.path.join(HERE, "source_intake.stl"), force="mesh")
m.apply_translation([-(m.bounds[:, 0].mean()), -(m.bounds[:, 1].mean()), -m.bounds[0, 2]])
# keep faces whose centroid is in the bottom 24mm
fc = m.triangles_center
keep = fc[:, 2] < 24
tris = m.triangles[keep]

fig = plt.figure(figsize=(16, 4.5))
for i, (az, el, ttl) in enumerate([(-60, 20, "iso"), (0, 0, "front +y look -y"),
                                   (90, 0, "side"), (0, 89, "top-down")]):
    ax = fig.add_subplot(1, 4, i + 1, projection="3d")
    pc = Poly3DCollection(tris, alpha=0.6, facecolor="tan", edgecolor="0.4", linewidths=0.05)
    ax.add_collection3d(pc)
    ax.set_xlim(-100, 100); ax.set_ylim(-100, 100); ax.set_zlim(0, 24)
    ax.set_box_aspect((200, 200, 60)); ax.view_init(elev=el, azim=az)
    ax.set_title(ttl); ax.set_xlabel("x"); ax.set_ylabel("y")
plt.tight_layout(); plt.savefig(os.path.join(HERE, "diag_mouth3d.png"), dpi=110)
print("wrote spike/diag_mouth3d.png  (bottom 24mm,", keep.sum(), "faces)")
