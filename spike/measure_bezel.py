import numpy as np, trimesh
m=trimesh.load("spike/source_bezel.stl",force="mesh")
b=m.bounds; ext=b[1]-b[0]; ctr=(b[0]+b[1])/2
print("bbox %.2f x %.2f x %.2f"%(ext[0],ext[1],ext[2])," center xy (%.2f,%.2f) zrange %.2f..%.2f"%(ctr[0],ctr[1],b[0,2],b[1,2]))
P,fi=trimesh.sample.sample_surface(m,400000)
x,y,z=P[:,0]-ctr[0],P[:,1]-ctr[1],P[:,2]; r=np.hypot(x,y)
rhat=np.c_[x,y]/np.maximum(r,1e-9)[:,None]; n=m.face_normals[fi]
nrad=n[:,0]*rhat[:,0]+n[:,1]*rhat[:,1]
outer=nrad>0.25; inner=nrad<-0.25
print("\n z   | outer r p50/p95 (wall/crest) | bore r p50 (inner)")
for zz in np.linspace(b[0,2]+0.4,b[1,2]-0.4,22):
    so=outer&(np.abs(z-zz)<0.7); si=inner&(np.abs(z-zz)<0.7)
    o50=np.percentile(r[so],50) if so.sum()>20 else np.nan
    o95=np.percentile(r[so],95) if so.sum()>20 else np.nan
    i50=np.percentile(r[si],50) if si.sum()>20 else np.nan
    print("  %5.1f | %6.2f / %6.2f            | %6.2f"%(zz,o50,o95,i50))
