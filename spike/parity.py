"""Feature-parity gate (what cad-khana does NOT do): compare the rebuilt bezel's THREAD
feature params to the source's measured values. Hard pass/fail, not a surface average."""
import math, sys, numpy as np, trimesh
SRC = {"crest": 71.3, "valley": 65.4, "rate": -30.7}   # measured from source (NOTES/audit)
reb = trimesh.load("spike/outputs/assembly.stl", force="mesh")

def measure(m, zlo, zhi, cu=0.0, cv=0.0):
    p, fidx = trimesh.sample.sample_surface(m, 250000)
    z = p[:,2]; r = np.hypot(p[:,0]-cu, p[:,1]-cv); th = np.arctan2(p[:,1]-cv, p[:,0]-cu)
    rhat = np.c_[p[:,0]-cu, p[:,1]-cv]/np.maximum(r,1e-9)[:,None]
    n = m.face_normals[fidx]; outer = (n[:,0]*rhat[:,0]+n[:,1]*rhat[:,1])>0.2
    rows=[]
    for zz in np.linspace(zlo,zhi,12):
        sel = outer & (np.abs(z-zz)<0.6)
        if sel.sum()<50: continue
        rr,tt=r[sel],th[sel]; top=rr>np.percentile(rr,90)
        caz=math.atan2(np.sin(tt[top]).mean(),np.cos(tt[top]).mean())*180/math.pi
        rows.append((zz,np.percentile(rr,95),np.percentile(rr,10),caz))
    a=np.array(rows); az=np.unwrap(a[:,3]*math.pi/180)*180/math.pi
    return a[:,1].mean(), a[:,2].mean(), np.polyfit(a[:,0],az,1)[0]

crest,valley,rate = measure(reb, 22, 50)   # rib zone only (rim z<17 excluded)
print("=== FEATURE PARITY GATE (build123d bezel vs source) ===")
checks = [("crest radius", crest, SRC["crest"], 0.5),
          ("valley radius", valley, SRC["valley"], 0.6),
          ("helix rate",   rate,  SRC["rate"],   3.0)]
ok=True
for name,got,exp,tol in checks:
    p = abs(got-exp)<=tol; ok &= p
    print(f"  {name:13}: {got:7.2f}  vs source {exp:7.2f}  (tol {tol})  {'PASS' if p else 'FAIL'}")
print(f"\nPARITY {'PASS — every thread feature within tolerance' if ok else 'FAIL'}")
sys.exit(0 if ok else 1)
