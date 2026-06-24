#!/usr/bin/env python3
"""Diagnose the front-trough fold: is it a pinched single wall (outer/inner faces ~0.19mm apart)
or two stacked feature sheets? Probe wall structure along normals at fold points + VTK render."""
import numpy as np, trimesh
from scipy.spatial import cKDTree

def align(m):
    m = trimesh.Trimesh(vertices=m.vertices.copy(), faces=m.faces.copy(), process=False)
    v = m.vertices; v[:, 2] -= v[:, 2].min()
    for ax in (0, 1): v[:, ax] -= 0.5 * (v[:, ax].min() + v[:, ax].max())
    return m

reb = align(trimesh.load("spike/outputs_reb/reb.stl"))
src = align(trimesh.load("spike/source_intake.stl"))

# --- find front folds (y<-40, z0-8), report the pair geometry ---
c, n, f = reb.triangles_center, reb.face_normals, reb.faces
band = np.where((c[:, 2] >= 0) & (c[:, 2] <= 8) & (c[:, 1] < -40))[0]
tree = cKDTree(c[band])
seen = set(); probes = []
for ii, i in enumerate(band):
    for jj in tree.query_ball_point(c[i], 0.3):
        j = band[jj]
        if j <= i: continue
        if np.dot(n[i], n[j]) > -0.9: continue
        if len(set(f[i]) & set(f[j])) >= 2: continue
        seen.add((i, j))
        if len(probes) < 6: probes.append((i, j))

print(f"front folds (y<-40,z0-8): {len(seen)}")
# ray-probe along the fold normal to count material sheets through the wall at that point
ray = reb.ray
for i, j in probes:
    p = c[i]; d = n[i]
    # cast both directions, collect hit distances
    origins = np.array([p - d * 0.05, p + d * 0.05])
    dirs = np.array([d, -d])
    loc, idx_r, _ = ray.intersects_location(origins, dirs, multiple_hits=True)
    dists = sorted(np.linalg.norm(loc - p, axis=1)) if len(loc) else []
    gap = float(np.linalg.norm(c[i] - c[j]))
    print(f"  fold@({p[0]:6.1f},{p[1]:6.1f},{p[2]:5.2f}) gap={gap:.3f} ndot={np.dot(n[i],n[j]):+.2f} "
          f"sheets within 3mm: {[round(x,2) for x in dists if x<3][:6]}")

# --- VTK render: reb vs src, front mouth (y<-40 clip), z0-9 ---
try:
    import vtk
    def render(mesh, png, clipy=-35):
        keep = mesh.triangles_center[:, 1] < clipy
        sub = mesh.submesh([np.where(keep)[0]], append=True)
        pts = vtk.vtkPoints()
        for v in sub.vertices: pts.InsertNextPoint(*v)
        cells = vtk.vtkCellArray()
        for fa in sub.faces:
            cells.InsertNextCell(3); [cells.InsertCellPoint(int(x)) for x in fa]
        pd = vtk.vtkPolyData(); pd.SetPoints(pts); pd.SetPolys(cells)
        mp = vtk.vtkPolyDataMapper(); mp.SetInputData(pd)
        ac = vtk.vtkActor(); ac.SetMapper(mp); ac.GetProperty().SetColor(0.8,0.8,0.85)
        ac.GetProperty().EdgeVisibilityOn(); ac.GetProperty().SetEdgeColor(0.1,0.1,0.1); ac.GetProperty().SetLineWidth(0.5)
        ren = vtk.vtkRenderer(); ren.AddActor(ac); ren.SetBackground(1,1,1)
        rw = vtk.vtkRenderWindow(); rw.SetOffScreenRendering(1); rw.AddRenderer(ren); rw.SetSize(1100,800)
        cam = ren.GetActiveCamera(); cam.SetPosition(0,-260,40); cam.SetFocalPoint(0,-55,4); cam.SetViewUp(0,0,1)
        ren.ResetCameraClippingRange(); rw.Render()
        wif = vtk.vtkWindowToImageFilter(); wif.SetInput(rw); wif.Update()
        wr = vtk.vtkPNGWriter(); wr.SetFileName(png); wr.SetInputConnection(wif.GetOutputPort()); wr.Write()
        print("wrote", png)
    render(reb, "spike/_ff_reb.png"); render(src, "spike/_ff_src.png")
except Exception as e:
    print("VTK render skipped:", e)
