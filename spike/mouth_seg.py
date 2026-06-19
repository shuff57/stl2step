"""Feature-based mouth — step 1: SEGMENT each mouth section's thin saddle wall into its real OUTER and
INNER face curves (instead of the max-radius envelope + smooth offset that smears the ears/notches).

The mouth section is a thin closed ribbon (outer face traced one way, inner face back) open at the top
between the two ear tips. Split the ribbon at the 2 ear tips -> outer arc + inner arc; each is the REAL
wall face (bayonet step + clean tab tip preserved). Close each with a top chord -> a loftable closed
profile. Overlay vs source to verify the faces are faithful before lofting.

Run: PYTHONUTF8=1 python -u spike/mouth_seg.py
"""
import os, sys, numpy as np, trimesh
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

HERE = os.path.dirname(os.path.abspath(__file__))
m = trimesh.load(os.path.join(HERE, "source_intake.stl"), force="mesh")
m.apply_translation([-(m.bounds[:, 0].mean()), -(m.bounds[:, 1].mean()), -m.bounds[0, 2]])


def largest_loop(z):
    ss = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    best, ba = None, -1
    for e in ss.entities:
        p = ss.vertices[e.points][:, :2]
        if len(p) < 8: continue
        a = trimesh.path.polygons.Polygon(p).length          # perimeter (ribbon has ~0 area)
        if a > ba: ba, best = a, p
    return best


def split_faces(loop):
    """Split the thin-ribbon loop into outer + inner face arcs at the 2 ear tips (max-y on each x-side)."""
    L = loop.copy()
    rx = np.where(L[:, 0] > 0)[0]; lx = np.where(L[:, 0] < 0)[0]
    iR = rx[np.argmax(L[rx, 1])]                              # right ear tip (max y, x>0)
    iL = lx[np.argmax(L[lx, 1])]                              # left ear tip  (max y, x<0)
    a, b = sorted((iR, iL))
    arc1 = L[a:b + 1]                                         # one side between tips
    arc2 = np.vstack([L[b:], L[:a + 1]])                     # the other side (wraps)
    # outer = the arc with the larger bbox area (it bows out around the floor); inner = the other
    def bbox_area(p): return (p[:, 0].max() - p[:, 0].min()) * (p[:, 1].max() - p[:, 1].min())
    outer, inner = (arc1, arc2) if bbox_area(arc1) >= bbox_area(arc2) else (arc2, arc1)
    return outer, inner


fig, axs = plt.subplots(1, 4, figsize=(20, 6))
for ax, z in zip(axs, [1, 4, 8, 12]):
    loop = largest_loop(z)
    ax.plot(loop[:, 0], loop[:, 1], "0.8", lw=0.8)
    outer, inner = split_faces(loop)
    ax.plot(outer[:, 0], outer[:, 1], "b-", lw=1.4, label="outer face")
    ax.plot(inner[:, 0], inner[:, 1], "r-", lw=1.4, label="inner face")
    ax.plot([outer[0, 0], outer[-1, 0]], [outer[0, 1], outer[-1, 1]], "g--", lw=0.8)  # top chord
    ax.set_aspect("equal"); ax.set_title(f"z={z}"); ax.legend(fontsize=7); ax.grid(alpha=0.3)
plt.tight_layout(); plt.savefig(os.path.join(HERE, "mouth_seg.png"), dpi=100)
print("wrote spike/mouth_seg.png")
