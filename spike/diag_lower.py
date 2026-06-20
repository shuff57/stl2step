"""Diagnose the z<33 band: per-z-band Hausdorff both directions + hotspot locations + section overlays.
Documents WHERE the lower duct deviates so the rebuild method can target it."""
import os, numpy as np, trimesh
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE=os.path.dirname(os.path.abspath(__file__))
m=trimesh.load(os.path.join(HERE,"source_intake.stl"),force="mesh"); m.apply_translation([-(m.bounds[:,0].mean()),-(m.bounds[:,1].mean()),-m.bounds[0,2]])
r=trimesh.load(os.path.join(HERE,"outputs_reb","duct.stl"),force="mesh"); r.apply_translation([-(r.bounds[:,0].mean()),-(r.bounds[:,1].mean()),-r.bounds[0,2]])

print("=== per-z-band (base-z aligned), both directions ===")
for A,B,t in [(m,r,"src->reb"),(r,m,"reb->src")]:
    pp,_=trimesh.sample.sample_surface(A,120000,seed=3); dd=trimesh.proximity.closest_point(B,pp)[1]; zz=pp[:,2]
    print(t)
    for lo in range(0,36,3):
        s=(zz>=lo)&(zz<lo+3); q=dd[s]
        if len(q): print(f"  z{lo:2d}-{lo+3:2d}: med {np.median(q):.2f} p95 {np.percentile(q,95):.2f} max {q.max():5.2f} cov@1mm {100*np.mean(q<1):4.0f}% cov@2mm {100*np.mean(q<2):4.0f}%")

# hotspots below 33 (src points far from reb = MISSING surface)
pp,_=trimesh.sample.sample_surface(m,150000,seed=5); dd=trimesh.proximity.closest_point(r,pp)[1]
sel=(pp[:,2]<33)&(dd>2.0)
print(f"\n=== src->reb MISSING (>2mm) below z33: {100*sel.sum()/((pp[:,2]<33).sum()):.1f}% of lower surface ===")
P=pp[sel]
if len(P):
    # cluster crudely by rounding
    from collections import Counter
    key=np.c_[np.round(P[:,0]/15)*15, np.round(P[:,1]/15)*15, np.round(P[:,2]/5)*5]
    for (x,y,z),n in Counter(map(tuple,key)).most_common(12):
        print(f"  ({x:6.0f},{y:6.0f},z{z:4.0f}) n={n}")

# section overlays z=2,8,16,24,32
def secs(mesh,z):
    ss=mesh.section(plane_origin=[0,0,z],plane_normal=[0,0,1]); out=[]
    if ss:
        for e in ss.entities:
            p=ss.vertices[e.points][:,:2]
            if len(p)>4: out.append(p)
    return out
fig,axs=plt.subplots(1,5,figsize=(26,6))
for ax,z in zip(axs,[2,8,16,24,32]):
    for p in secs(m,z): ax.plot(p[:,0],p[:,1],"-",color="tan",lw=2.4)
    for p in secs(r,z): ax.plot(p[:,0],p[:,1],"-",color="green",lw=1.0)
    ax.set_aspect("equal"); ax.set_title(f"z={z}  tan=src green=reb"); ax.grid(alpha=0.3)
plt.tight_layout(); plt.savefig(os.path.join(HERE,"diag_lower_sec.png"),dpi=95); print("\nwrote diag_lower_sec.png")
