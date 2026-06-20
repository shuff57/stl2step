"""3D render of the RIGHT EAR surface: source vs rebuild, zoomed, 2 angles -> shows the bayonet tab shape."""
import os, numpy as np, trimesh
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
HERE=os.path.dirname(os.path.abspath(__file__))
m=trimesh.load(os.path.join(HERE,"source_intake.stl"),force="mesh"); m.apply_translation([-(m.bounds[:,0].mean()),-(m.bounds[:,1].mean()),-m.bounds[0,2]])
r=trimesh.load(os.path.join(HERE,"outputs_reb","duct.stl"),force="mesh"); r.apply_translation([-(r.bounds[:,0].mean()),-(r.bounds[:,1].mean()),-r.bounds[0,2]])
def ear_tris(mesh):
    c=mesh.triangles_center
    keep=(c[:,0]>55)&(c[:,2]<10)&(c[:,1]>-50)&(c[:,1]<10)   # right ear lower (bayonet) region
    return mesh.triangles[keep]
fig=plt.figure(figsize=(20,10))
for col,(mesh,t,cc) in enumerate([(m,"SOURCE",'tan'),(r,"REBUILD",'lightgreen')]):
    tris=ear_tris(mesh)
    for row,(az,el) in enumerate([(-80,12),(-140,12)]):
        ax=fig.add_subplot(2,2,row*2+col+1,projection='3d')
        ax.add_collection3d(Poly3DCollection(tris,alpha=0.7,facecolor=cc,edgecolor='0.3',linewidths=0.15))
        ax.set_xlim(55,98); ax.set_ylim(-50,10); ax.set_zlim(0,10); ax.set_box_aspect((43,60,10))
        ax.view_init(elev=el,azim=az); ax.set_title(t if row==0 else "")
plt.tight_layout(); plt.savefig(os.path.join(HERE,"diag_ear3d.png"),dpi=95); print("wrote diag_ear3d.png")
