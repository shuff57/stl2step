import numpy as np, trimesh, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

def load_centered(path):
    m = trimesh.load(path, force="mesh")
    m.apply_translation(-m.centroid)
    return m

src = load_centered("spike/source_bezel.stl")
reb = load_centered("spike/outputs/assembly.stl")

fig = plt.figure(figsize=(13,6.5))
for i,(m,title,col) in enumerate([(src,"SOURCE (scan mesh)","#4a78b5"),
                                   (reb,"REBUILD (build123d, parametric)","#3aa05a")]):
    ax = fig.add_subplot(1,2,i+1,projection="3d")
    tris = m.vertices[m.faces]
    pc = Poly3DCollection(tris, facecolor=col, edgecolor="k", linewidths=0.05, alpha=1.0)
    ax.add_collection3d(pc)
    b = m.bounds; ctr=(b[0]+b[1])/2; rng=(b[1]-b[0]).max()/2
    for set_lim,c in [(ax.set_xlim,0),(ax.set_ylim,1),(ax.set_zlim,2)]:
        set_lim(ctr[c]-rng, ctr[c]+rng)
    ax.view_init(elev=18, azim=125)
    ax.set_title(title, fontsize=12); ax.set_axis_off()
    try: ax.set_box_aspect((1,1,1))
    except Exception: pass
plt.tight_layout()
plt.savefig("spike/compare.png", dpi=110, bbox_inches="tight")
print("wrote spike/compare.png  src tris", len(src.faces), " reb tris", len(reb.faces))
