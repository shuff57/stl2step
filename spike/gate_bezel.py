import numpy as np, trimesh
src=trimesh.load("spike/source_bezel.stl",force="mesh")
reb=trimesh.load("spike/outputs_bezel/assembly.stl",force="mesh")
# center both in xy, align z-min to 0
for m in (src,reb):
    c=m.centroid.copy(); m.apply_translation([-c[0],-c[1],-m.bounds[0,2]])
diag=np.linalg.norm(src.bounds[1]-src.bounds[0])
def dev(a,b,k):
    p,_=trimesh.sample.sample_surface(a,k); _,d,_=trimesh.proximity.closest_point(b,p); return d
# search best z-rotation (thread phase)
best=None
for deg in range(0,360,6):
    R=trimesh.transformations.rotation_matrix(np.radians(deg),[0,0,1])
    rr=reb.copy(); rr.apply_transform(R)
    d=dev(rr,src,6000); rms=np.sqrt((d**2).mean())
    if best is None or rms<best[1]: best=(deg,rms)
deg0=best[0]
# refine +-6
for deg in [deg0+x for x in (-4,-2,0,2,4)]:
    R=trimesh.transformations.rotation_matrix(np.radians(deg),[0,0,1])
    rr=reb.copy(); rr.apply_transform(R)
    d=dev(rr,src,6000); rms=np.sqrt((d**2).mean())
    if rms<best[1]: best=(deg,rms)
deg0=best[0]
R=trimesh.transformations.rotation_matrix(np.radians(deg0),[0,0,1])
reb.apply_transform(R)
d=np.concatenate([dev(reb,src,60000),dev(src,reb,60000)])
print(f"=== BEZEL parity (Hausdorff, best phase {deg0} deg) ===")
print(f"  bbox diag {diag:.1f}mm")
print(f"  rms  {np.sqrt((d**2).mean()):.3f}mm ({100*np.sqrt((d**2).mean())/diag:.3f}%)")
print(f"  p95  {np.percentile(d,95):.3f}mm ({100*np.percentile(d,95)/diag:.3f}%)")
print(f"  max  {d.max():.3f}mm ({100*d.max()/diag:.3f}%)")
print(f"  bbox src {np.round(src.bounds[1]-src.bounds[0],2)} reb {np.round(reb.bounds[1]-reb.bounds[0],2)}")
