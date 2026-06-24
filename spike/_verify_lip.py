#!/usr/bin/env python3
"""Ground-truth verify: lip-band coverage (bbox-mean aligned) + REAL fold count
(anti-parallel only, edge-adjacent excluded). Corrects _band_metric.py / _fold_count.py."""
import numpy as np, trimesh
from scipy.spatial import cKDTree

def align(m):
    m = trimesh.Trimesh(vertices=m.vertices.copy(), faces=m.faces.copy(), process=False)
    v = m.vertices
    v[:, 2] -= v[:, 2].min()
    # PROTOCOL: xy bbox-mean (bbox center), NOT centroid
    for ax in (0, 1):
        v[:, ax] -= 0.5 * (v[:, ax].min() + v[:, ax].max())
    return m

def band_cov(a, b, zmax=6.0, n=120000):
    # sample both, keep z<=zmax, NN both directions
    pa = trimesh.sample.sample_surface(a, n)[0]; pa = pa[pa[:, 2] <= zmax]
    pb = trimesh.sample.sample_surface(b, n)[0]; pb = pb[pb[:, 2] <= zmax]
    out = {}
    for name, s, t in (("src->reb", pb, pa), ("reb->src", pa, pb)):
        # s = reference points, measured against t
        d = cKDTree(t).query(s)[0]
        out[name] = dict(n=len(s), cov05=100*np.mean(d <= 0.5), cov1=100*np.mean(d <= 1.0),
                         p99=np.percentile(d, 99), maxd=d.max())
    return out

def real_folds(m, zmax=8.0, dcent=0.3, antidot=-0.9):
    """anti-parallel face pairs at near-coincident centroids, excluding edge-adjacent."""
    c = m.triangles_center; nrm = m.face_normals
    band = np.where((c[:, 2] >= 0) & (c[:, 2] <= zmax))[0]
    bc, bn, bf = c[band], nrm[band], m.faces[band]
    # adjacency: faces sharing >=2 verts are edge-neighbors -> not folds
    tree = cKDTree(bc); folds = []
    for i in range(len(band)):
        for j in tree.query_ball_point(bc[i], dcent):
            if j <= i:
                continue
            if np.dot(bn[i], bn[j]) > antidot:   # require ANTI-parallel (opposing)
                continue
            if len(set(bf[i]) & set(bf[j])) >= 2:  # shares an edge -> adjacent, skip
                continue
            folds.append((bc[i] + bc[j]) / 2)
    return np.array(folds) if folds else np.zeros((0, 3))

reb = align(trimesh.load("spike/outputs_reb/reb.stl"))
src = align(trimesh.load("spike/source_intake.stl"))
print(f"reb {len(reb.faces)} faces | src {len(src.faces)} faces")
print(f"reb xy-extent x[{reb.vertices[:,0].min():.1f},{reb.vertices[:,0].max():.1f}] "
      f"y[{reb.vertices[:,1].min():.1f},{reb.vertices[:,1].max():.1f}]")
print(f"src xy-extent x[{src.vertices[:,0].min():.1f},{src.vertices[:,0].max():.1f}] "
      f"y[{src.vertices[:,1].min():.1f},{src.vertices[:,1].max():.1f}]")

print("\n== LIP BAND z0-6 (bbox-mean aligned) ==")
for k, v in band_cov(reb, src).items():
    print(f"  {k}: cov@0.5={v['cov05']:.1f}%  cov@1={v['cov1']:.1f}%  "
          f"p99={v['p99']:.2f}mm  max={v['maxd']:.2f}mm  (n={v['n']})")

print("\n== REAL FOLDS z0-8 (anti-parallel, edge-adjacent excluded) ==")
rf = real_folds(reb); sf = real_folds(src)
print(f"  reb anti-parallel folds: {len(rf)}   src: {len(sf)}")
if len(rf):
    print(f"  reb fold z-range {rf[:,2].min():.1f}-{rf[:,2].max():.1f}  "
          f"x[{rf[:,0].min():.1f},{rf[:,0].max():.1f}] y[{rf[:,1].min():.1f},{rf[:,1].max():.1f}]")
    # region breakdown (mouth feature footprints): front trough lip, saddle/bigU, side ears
    x, y, z = rf[:, 0], rf[:, 1], rf[:, 2]
    reg = {
        "front-trough-lip (y<-40)": y < -40,
        "saddle/bigU (y>40)":       y > 40,
        "mid/side (-40<=y<=40)":    (y >= -40) & (y <= 40),
        "ear-zone (|x|>60)":        np.abs(x) > 60,
    }
    for name, m in reg.items():
        print(f"    {name:28s}: {m.sum():4d}  ({100*m.mean():.0f}%)")
    zb = {"z3-5": (z >= 3) & (z < 5), "z5-6.5": (z >= 5) & (z < 6.5), "z6.5-8": (z >= 6.5) & (z <= 8)}
    print("    z-bands: " + "  ".join(f"{k}={m.sum()}" for k, m in zb.items()))
