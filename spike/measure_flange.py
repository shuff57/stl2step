import numpy as np, trimesh
m=trimesh.load("spike/source_flange.stl",force="mesh")
b=m.bounds; ext=b[1]-b[0]; ctr=(b[0]+b[1])/2
print("bbox %.2f x %.2f x %.2f (thickness)"%(ext[0],ext[1],ext[2]))
# outer profile + corner radius at mid
sec=m.section(plane_origin=ctr,plane_normal=[0,0,1]); p2,_=sec.to_2D()
polys=sorted(p2.polygons_full,key=lambda g:g.area,reverse=True); outer=polys[0]
xs=np.array(outer.exterior.xy[0]); ys=np.array(outer.exterior.xy[1]); rr=np.hypot(xs,ys)
print("outer span %.2f x %.2f, corner r(max) %.2f vs half-edge %.2f -> corner fillet ~%.1f"%(
    np.ptp(xs),np.ptp(ys),rr.max(),np.ptp(xs)/2, rr.max()-np.ptp(xs)/2 if rr.max()>np.ptp(xs)/2 else 0))
print("interior loops at mid:",len(outer.interiors))
for h in outer.interiors:
    hx=np.array(h.xy[0]); hy=np.array(h.xy[1]); c=(hx.mean(),hy.mean()); rad=np.hypot(hx-c[0],hy-c[1])
    print("   hole c(%.1f,%.1f) r=%.2f (round? std %.2f)"%(c[0],c[1],rad.mean(),rad.std()))
# bore radius vs z (central ring 50..85)
P,_=trimesh.sample.sample_surface(m,300000); r=np.hypot(P[:,0],P[:,1]); z=P[:,2]
ring=(r>50)&(r<85)
print("\nbore wall r(z) profile (samples r in 50..85):")
for zz in np.linspace(b[0,2]+0.3,b[1,2]-0.3,10):
    s=ring&(np.abs(z-zz)<0.5)
    if s.sum()>30: print("   z=%5.2f  bore r p10/p50/p90 = %.2f / %.2f / %.2f"%(zz,*np.percentile(r[s],[10,50,90])))
# overall radius histogram (find feature radii)
print("\nradius peaks:")
h,e=np.histogram(r,bins=160)
for i in np.argsort(h)[::-1][:8]:
    print("   r~%.2f n=%d"%((e[i]+e[i+1])/2,h[i]))
