"""Ear/tab focused overlay: horizontal sections zoomed on the RIGHT ear + a VERTICAL cut through the ear
(shows the bayonet step + tab tip in elevation, which horizontal slices miss)."""
import os, numpy as np, trimesh
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE=os.path.dirname(os.path.abspath(__file__))
m=trimesh.load(os.path.join(HERE,"source_intake.stl"),force="mesh"); m.apply_translation([-(m.bounds[:,0].mean()),-(m.bounds[:,1].mean()),-m.bounds[0,2]])
r=trimesh.load(os.path.join(HERE,"outputs_reb","duct.stl"),force="mesh"); r.apply_translation([-(r.bounds[:,0].mean()),-(r.bounds[:,1].mean()),-r.bounds[0,2]])
def hsec(mesh,z):
    ss=mesh.section(plane_origin=[0,0,z],plane_normal=[0,0,1]);o=[]
    if ss:
        for e in ss.entities:
            p=ss.vertices[e.points][:,:2]
            if len(p)>3: o.append(p)
    return o
def vsec(mesh,plane_o,plane_n,proj):  # vertical cut -> return (u, z) where u = proj axis
    segs=trimesh.intersections.mesh_plane(mesh,plane_normal=plane_n,plane_origin=plane_o)
    if len(segs)==0: return []
    return [np.c_[s[:,proj], s[:,2]] for s in segs]

fig=plt.figure(figsize=(24,10))
# row1: horizontal sections zoomed on right ear
for i,z in enumerate([0.5,2,4,6]):
    ax=fig.add_subplot(2,4,i+1)
    for p in hsec(m,z): ax.plot(p[:,0],p[:,1],"-",color="tan",lw=2.6)
    for p in hsec(r,z): ax.plot(p[:,0],p[:,1],"-",color="green",lw=1.1)
    ax.set_xlim(55,100); ax.set_ylim(-50,95); ax.set_aspect("equal"); ax.set_title(f"RIGHT EAR z={z}"); ax.grid(alpha=0.3)
# row2: vertical cuts through the ear -- XZ plane at y=-30 (proj x), and YZ plane at x=80 (proj y)
ax=fig.add_subplot(2,4,5)
for s in vsec(m,[0,-30,0],[0,1,0],0): ax.plot(s[:,0],s[:,1],".",color="tan",ms=2)
for s in vsec(r,[0,-30,0],[0,1,0],0): ax.plot(s[:,0],s[:,1],".",color="green",ms=1)
ax.set_xlim(55,100); ax.set_ylim(0,16); ax.set_aspect("equal"); ax.set_title("VERT cut y=-30 (x vs z) — bayonet step"); ax.grid(alpha=0.3)
ax=fig.add_subplot(2,4,6)
for s in vsec(m,[80,0,0],[1,0,0],1): ax.plot(s[:,0],s[:,1],".",color="tan",ms=2)
for s in vsec(r,[80,0,0],[1,0,0],1): ax.plot(s[:,0],s[:,1],".",color="green",ms=1)
ax.set_xlim(-50,95); ax.set_ylim(0,16); ax.set_aspect("equal"); ax.set_title("VERT cut x=80 (y vs z) — tab tip"); ax.grid(alpha=0.3)
ax=fig.add_subplot(2,4,7)
for s in vsec(m,[88,0,0],[1,0,0],1): ax.plot(s[:,0],s[:,1],".",color="tan",ms=2)
for s in vsec(r,[88,0,0],[1,0,0],1): ax.plot(s[:,0],s[:,1],".",color="green",ms=1)
ax.set_xlim(-50,95); ax.set_ylim(0,16); ax.set_aspect("equal"); ax.set_title("VERT cut x=88 (y vs z) — outer ear"); ax.grid(alpha=0.3)
plt.tight_layout(); plt.savefig(os.path.join(HERE,"diag_ear.png"),dpi=92); print("wrote diag_ear.png")

# quantify ear region z0-7, x>55
pp,_=trimesh.sample.sample_surface(m,200000,seed=3); dd=trimesh.proximity.closest_point(r,pp)[1]
ear=(pp[:,2]<7)&(np.abs(pp[:,0])>55)
print(f"EAR region (z<7,|x|>55): cov@1mm {100*np.mean(dd[ear]<1):.0f}% max {dd[ear].max():.1f}mm  src->reb")
pp2,_=trimesh.sample.sample_surface(r,200000,seed=3); dd2=trimesh.proximity.closest_point(m,pp2)[1]
ear2=(pp2[:,2]<7)&(np.abs(pp2[:,0])>55)
print(f"EAR region reb->src: cov@1mm {100*np.mean(dd2[ear2]<1):.0f}% max {dd2[ear2].max():.1f}mm (phantom check)")
