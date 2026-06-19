"""Probe: per-z, list the raw section loops (entities) with centroid/extent/perimeter so we can
classify trough vs earL vs earR across the mouth band. Closed-ribbon walls have ~0 area -> use perimeter."""
import os, numpy as np, trimesh
HERE=os.path.dirname(os.path.abspath(__file__))
m=trimesh.load(os.path.join(HERE,"source_intake.stl"),force="mesh")
m.apply_translation([-(m.bounds[:,0].mean()),-(m.bounds[:,1].mean()),-m.bounds[0,2]])
for z in [0.5,1,2,3,4,6,8,10,12,14,16]:
    ss=m.section(plane_origin=[0,0,z],plane_normal=[0,0,1])
    if ss is None: print(z,"none"); continue
    rows=[]
    for e in ss.entities:
        p=ss.vertices[e.points][:,:2]
        if len(p)<6: continue
        per=float(np.hypot(*np.diff(np.vstack([p,p[0]]),axis=0).T).sum())
        if per<20: continue
        cx,cy=p[:,0].mean(),p[:,1].mean()
        rows.append((per,cx,cy,p[:,0].min(),p[:,0].max(),p[:,1].min(),p[:,1].max(),len(p)))
    rows.sort(reverse=True)
    print(f"z={z:5.1f} nloops={len(rows)}")
    for per,cx,cy,xmn,xmx,ymn,ymx,n in rows:
        print(f"    per{per:6.0f} c=({cx:6.1f},{cy:6.1f}) x[{xmn:6.1f},{xmx:6.1f}] y[{ymn:6.1f},{ymx:6.1f}] n={n}")
