"""Overlay source vs v6 rebuild at mouth sections (z=3 must show bayonet step + clean ear tips) + locate
the src->reb >2mm residual (the missing-surface 20%)."""
import os, numpy as np, trimesh
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE=os.path.dirname(os.path.abspath(__file__))
m=trimesh.load(os.path.join(HERE,"source_intake.stl"),force="mesh")
m.apply_translation([-(m.bounds[:,0].mean()),-(m.bounds[:,1].mean()),-m.bounds[0,2]])
r=trimesh.load(os.path.join(HERE,"outputs_reb","_m6.stl"),force="mesh")
r.apply_translation([-(r.bounds[:,0].mean()),-(r.bounds[:,1].mean()),-r.bounds[0,2]])

def secxy(mesh,z):
    ss=mesh.section(plane_origin=[0,0,z],plane_normal=[0,0,1]); out=[]
    if ss is None: return out
    for e in ss.entities:
        p=ss.vertices[e.points][:,:2]
        if len(p)>5: out.append(p)
    return out

fig,axs=plt.subplots(1,4,figsize=(22,6))
for ax,z in zip(axs,[1,3,6,10]):
    for p in secxy(m,z): ax.plot(p[:,0],p[:,1],"-",color="tan",lw=2.0)
    for p in secxy(r,z): ax.plot(p[:,0],p[:,1],"-",color="green",lw=1.0)
    ax.set_aspect("equal"); ax.set_title(f"z={z}  (tan=source, green=rebuild)"); ax.grid(alpha=0.3)
plt.tight_layout(); plt.savefig(os.path.join(HERE,"diag_m6_sec.png"),dpi=100)
print("wrote diag_m6_sec.png")

# residual: source mouth points colored by distance to rebuild
pp,_=trimesh.sample.sample_surface(m,80000,seed=1); dd=trimesh.proximity.closest_point(r,pp)[1]
sel=pp[:,2]<14
fig=plt.figure(figsize=(16,6))
for i,(az,el) in enumerate([(-70,18),(90,0),(0,80)]):
    ax=fig.add_subplot(1,3,i+1,projection="3d")
    s=ax.scatter(pp[sel,0],pp[sel,1],pp[sel,2],c=np.clip(dd[sel],0,5),cmap="hot",s=2)
    ax.view_init(elev=el,azim=az); ax.set_box_aspect((200,200,40)); ax.set_zlim(0,20)
    if i==0: fig.colorbar(s,ax=ax,shrink=0.5,label="src->reb mm")
plt.tight_layout(); plt.savefig(os.path.join(HERE,"diag_m6_resid.png"),dpi=100)
print("wrote diag_m6_resid.png  (worst src points:",f"{np.percentile(dd[sel],95):.2f}mm p95)")
