#!/usr/bin/env python3
"""Experiment: collapse the doubled-sheet folds at the bayonet junction by welding ONLY the
verts of anti-parallel near-coincident face pairs (NOT a global merge, which shreds the fine wall).
Operates on the existing reb.stl; reports fold count + watertight before/after. If it works, fold
the same weld into reverse_engineer.py's STL-cleanup tail."""
import numpy as np, trimesh
from scipy.spatial import cKDTree

def folds(m, zmax=8.0, d=0.3, antidot=-0.9):
    c, n, f = m.triangles_center, m.face_normals, m.faces
    band = np.where((c[:, 2] >= c[:, 2].min()) & (c[:, 2] <= c[:, 2].min() + zmax))[0]
    tree = cKDTree(c[band]); cnt = 0; vset = set()
    for ii, i in enumerate(band):
        for jj in tree.query_ball_point(c[i], d):
            j = band[jj]
            if j <= i: continue
            if np.dot(n[i], n[j]) > antidot: continue
            if len(set(f[i]) & set(f[j])) >= 2: continue
            cnt += 1; vset.update(f[i]); vset.update(f[j])
    return cnt, np.array(sorted(vset), dtype=int)

m = trimesh.load("spike/outputs_reb/reb.stl")
m.merge_vertices(); m.update_faces(m.nondegenerate_faces()); m.update_faces(m.unique_faces())
n0, vset = folds(m)
print(f"before: folds={n0}  watertight={m.is_watertight}  faces={len(m.faces)}")

# weld ONLY the doubled-sheet verts within WELD mm (union-find), then drop dup/degenerate faces
for WELD in (0.18, 0.25, 0.3):
    mm = trimesh.Trimesh(vertices=m.vertices.copy(), faces=m.faces.copy(), process=False)
    par = np.arange(len(mm.vertices))
    def find(x):
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    sub = mm.vertices[vset]
    for a, b in cKDTree(sub).query_pairs(WELD): par[find(vset[a])] = find(vset[b])
    rm = np.array([find(i) for i in range(len(mm.vertices))])
    mm = trimesh.Trimesh(vertices=mm.vertices, faces=rm[mm.faces], process=False)
    mm.update_faces(mm.nondegenerate_faces()); mm.update_faces(mm.unique_faces())
    mm.merge_vertices(); mm.remove_unreferenced_vertices()
    n1, _ = folds(mm)
    comps = len(mm.split(only_watertight=False))
    print(f"WELD={WELD}: folds {n0}->{n1}  watertight={mm.is_watertight}  comps={comps}  faces={len(mm.faces)}")
