import numpy as np, trimesh, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
def load(p):
    m=trimesh.load(p,force="mesh"); m.apply_translation(-m.centroid); return m
panels=[("source_bezel.stl","SOURCE bezel","#4a78b5",(18,125)),
        ("outputs_bezel/assembly.stl","REBUILD bezel","#3aa05a",(18,125)),
        ("source_flange.stl","SOURCE flange","#4a78b5",(28,35)),
        ("outputs_flange/assembly.stl","REBUILD flange","#3aa05a",(28,35))]
fig=plt.figure(figsize=(13,12))
for i,(f,t,c,(el,az)) in enumerate(panels):
    m=load("spike/"+f); ax=fig.add_subplot(2,2,i+1,projection="3d")
    ax.add_collection3d(Poly3DCollection(m.vertices[m.faces],facecolor=c,edgecolor="k",linewidths=0.04))
    b=m.bounds; ctr=(b[0]+b[1])/2; rng=(b[1]-b[0]).max()/2
    ax.set_xlim(ctr[0]-rng,ctr[0]+rng); ax.set_ylim(ctr[1]-rng,ctr[1]+rng); ax.set_zlim(ctr[2]-rng,ctr[2]+rng)
    ax.view_init(elev=el,azim=az); ax.set_title(t,fontsize=12); ax.set_axis_off()
    try: ax.set_box_aspect((1,1,1))
    except: pass
plt.tight_layout(); plt.savefig("spike/compare_all.png",dpi=100,bbox_inches="tight")
print("wrote spike/compare_all.png")
