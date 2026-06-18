import numpy as np, trimesh, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
src=trimesh.load("spike/source_bezel.stl",force="mesh"); reb=trimesh.load("spike/outputs_bezel/assembly.stl",force="mesh")
for m in (src,reb): m.apply_translation([-m.centroid[0],-m.centroid[1],-m.bounds[0,2]])
# best phase (reuse coarse search)
def dev(a,b,k): p,_=trimesh.sample.sample_surface(a,k); _,d,_=trimesh.proximity.closest_point(b,p); return p,d
best=None
for deg in range(0,360,6):
    R=trimesh.transformations.rotation_matrix(np.radians(deg),[0,0,1]); rr=reb.copy(); rr.apply_transform(R)
    _,d=dev(rr,src,4000); r=np.sqrt((d**2).mean())
    if best is None or r<best[1]: best=(deg,r)
reb.apply_transform(trimesh.transformations.rotation_matrix(np.radians(best[0]),[0,0,1]))
# per-face deviation of rebuild vs source
fc=reb.triangles_center; _,d,_=trimesh.proximity.closest_point(src,fc)
fig=plt.figure(figsize=(7,8)); ax=fig.add_subplot(111,projection="3d")
import matplotlib.cm as cm
norm=plt.Normalize(0,3.0); cols=cm.turbo(norm(d))
pc=Poly3DCollection(reb.vertices[reb.faces],facecolors=cols,linewidths=0); ax.add_collection3d(pc)
b=reb.bounds; ctr=(b[0]+b[1])/2; rng=(b[1]-b[0]).max()/2
ax.set_xlim(ctr[0]-rng,ctr[0]+rng); ax.set_ylim(ctr[1]-rng,ctr[1]+rng); ax.set_zlim(ctr[2]-rng,ctr[2]+rng)
ax.view_init(elev=18,azim=125); ax.set_axis_off()
ax.set_title("BEZEL rebuild — deviation from source (mm)  [blue=0  red>=3]",fontsize=11)
m=cm.ScalarMappable(norm=norm,cmap="turbo"); m.set_array([]); fig.colorbar(m,ax=ax,shrink=0.5,label="mm")
try: ax.set_box_aspect((1,1,1))
except: pass
plt.tight_layout(); plt.savefig("spike/heatmap.png",dpi=110,bbox_inches="tight")
print("wrote heatmap; phase",best[0],"median dev %.2fmm"%np.median(d),"p95 %.2fmm"%np.percentile(d,95))
