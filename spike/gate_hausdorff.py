import sys, numpy as np, trimesh
src=trimesh.load(sys.argv[1],force="mesh"); reb=trimesh.load(sys.argv[2],force="mesh")
diag=np.linalg.norm(src.bounds[1]-src.bounds[0])
def dev(a,b,k=60000):
    p,_=trimesh.sample.sample_surface(a,k); _,d,_=trimesh.proximity.closest_point(b,p); return d
d1=dev(reb,src); d2=dev(src,reb); d=np.concatenate([d1,d2])
print(f"  bbox diag {diag:.1f}mm  samples {len(d)}")
print(f"  rms   {np.sqrt((d**2).mean()):.3f}mm  ({100*np.sqrt((d**2).mean())/diag:.3f}%)")
print(f"  p95   {np.percentile(d,95):.3f}mm  ({100*np.percentile(d,95)/diag:.3f}%)")
print(f"  max   {d.max():.3f}mm  ({100*d.max()/diag:.3f}%)")
sb=src.bounds[1]-src.bounds[0]; rb=reb.bounds[1]-reb.bounds[0]
print(f"  bbox src {np.round(sb,2)}  reb {np.round(rb,2)}")
