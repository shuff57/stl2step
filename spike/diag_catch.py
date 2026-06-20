"""Zoom on the bayonet CATCH (x40-90, y-60..-10, z0-10) where ear meets trough -> the worst region."""
import os, numpy as np, trimesh
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE=os.path.dirname(os.path.abspath(__file__))
m=trimesh.load(os.path.join(HERE,"source_intake.stl"),force="mesh"); m.apply_translation([-(m.bounds[:,0].mean()),-(m.bounds[:,1].mean()),-m.bounds[0,2]])
r=trimesh.load(os.path.join(HERE,"outputs_reb","duct.stl"),force="mesh"); r.apply_translation([-(r.bounds[:,0].mean()),-(r.bounds[:,1].mean()),-r.bounds[0,2]])
def hs(mesh,z):
    ss=mesh.section(plane_origin=[0,0,z],plane_normal=[0,0,1]);o=[]
    if ss:
        for e in ss.entities:
            p=ss.vertices[e.points][:,:2]
            if len(p)>2: o.append(p)
    return o
def vs(mesh,o,n,proj):
    segs=trimesh.intersections.mesh_plane(mesh,plane_normal=n,plane_origin=o)
    return [np.c_[s[:,proj],s[:,2]] for s in segs] if len(segs) else []
fig=plt.figure(figsize=(22,11))
for i,z in enumerate([0.5,2,4,6]):
    ax=fig.add_subplot(2,4,i+1)
    for p in hs(m,z): ax.plot(p[:,0],p[:,1],"-",color="tan",lw=3)
    for p in hs(r,z): ax.plot(p[:,0],p[:,1],"-",color="green",lw=1.2)
    ax.set_xlim(40,92); ax.set_ylim(-62,-8); ax.set_aspect("equal"); ax.set_title(f"CATCH z={z}"); ax.grid(alpha=0.3)
# vertical cuts through the catch
for i,yv in enumerate([-45,-38,-30]):
    ax=fig.add_subplot(2,4,5+i)
    for s in vs(m,[0,yv,0],[0,1,0],0): ax.plot(s[:,0],s[:,1],".",color="tan",ms=3)
    for s in vs(r,[0,yv,0],[0,1,0],0): ax.plot(s[:,0],s[:,1],".",color="green",ms=1.5)
    ax.set_xlim(40,92); ax.set_ylim(0,12); ax.set_aspect("equal"); ax.set_title(f"VERT y={yv} (x vs z)"); ax.grid(alpha=0.3)
plt.tight_layout(); plt.savefig(os.path.join(HERE,"diag_catch.png"),dpi=95); print("wrote diag_catch.png")
