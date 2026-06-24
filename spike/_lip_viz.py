#!/usr/bin/env python3
"""
VTK visualization: render bottom mouth (z0-8) of both reb.stl and source_intake.stl
looking up from below/side. Save as PNG for visual comparison.
"""
import numpy as np
import trimesh
import vtkmodules.all as vtk
from vtkmodules.util import numpy_support

def align_mesh(mesh):
    """Translate mesh so min-z is at 0, XY centered at origin"""
    mesh = trimesh.Trimesh(
        vertices=mesh.vertices.copy(),
        faces=mesh.faces,
        process=False
    )
    min_z = mesh.vertices[:, 2].min()
    mesh.vertices[:, 2] -= min_z
    center_xy = mesh.centroid[:2]
    mesh.vertices[:, 0] -= center_xy[0]
    mesh.vertices[:, 1] -= center_xy[1]
    return mesh

def crop_mesh_z(mesh, z_max=8):
    """Extract only faces with centroids in z0-z_max band"""
    centroids = mesh.triangles_center
    mask = (centroids[:, 2] >= 0) & (centroids[:, 2] <= z_max)
    faces_in_band = mesh.faces[mask]

    # Keep only vertices referenced by these faces
    used_verts = np.unique(faces_in_band.flatten())
    vert_map = {old: new for new, old in enumerate(used_verts)}

    new_verts = mesh.vertices[used_verts]
    new_faces = np.array([[vert_map[v] for v in face] for face in faces_in_band])

    return trimesh.Trimesh(vertices=new_verts, faces=new_faces, process=False)

def render_mesh_vtk(mesh, filename, title):
    """Render a mesh with VTK and save to PNG"""
    # Create VTK mesh from trimesh
    verts = mesh.vertices
    faces = mesh.faces

    # Build VTK unstructured grid
    points = vtk.vtkPoints()
    points.SetNumberOfPoints(len(verts))
    for i, v in enumerate(verts):
        points.SetPoint(i, v[0], v[1], v[2])

    # Create cells (triangles)
    cells = vtk.vtkCellArray()
    for face in faces:
        cell = vtk.vtkTriangle()
        for j, vertex_id in enumerate(face):
            cell.GetPointIds().SetId(j, vertex_id)
        cells.InsertNextCell(cell)

    # Create polydata
    polydata = vtk.vtkPolyData()
    polydata.SetPoints(points)
    polydata.SetPolys(cells)

    # Mapper and actor
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputData(polydata)

    actor = vtk.vtkActor()
    actor.SetMapper(mapper)
    actor.GetProperty().SetColor(0.8, 0.8, 0.9)
    actor.GetProperty().EdgeVisibilityOn()
    actor.GetProperty().SetEdgeColor(0.2, 0.2, 0.3)

    # Renderer
    renderer = vtk.vtkRenderer()
    renderer.AddActor(actor)
    renderer.SetBackground(1.0, 1.0, 1.0)

    # Camera: looking up from below-side at the lip
    camera = vtk.vtkCamera()
    # Position: south-east-below (looking at the bottom rim)
    # bounds shape: (2, 3) = [min_point, max_point]
    bbox_min = mesh.bounds[0]
    bbox_max = mesh.bounds[1]
    center = (bbox_min + bbox_max) / 2
    extents = bbox_max - bbox_min
    radius = max(extents) / 2

    # Camera position: 45° around, looking up and inward
    camera.SetPosition(
        center[0] + radius * 0.6,
        center[1] - radius * 0.6,
        center[2] - radius * 0.3
    )
    camera.SetFocalPoint(center[0], center[1], center[2] + radius * 0.2)
    camera.SetViewUp(0, 0, 1)
    renderer.SetActiveCamera(camera)
    renderer.ResetCamera()

    # Render window and filter
    window = vtk.vtkRenderWindow()
    window.AddRenderer(renderer)
    window.SetSize(1200, 800)

    # Use offscreen rendering
    window.OffScreenRenderingOn()

    # Render and capture
    window.Render()

    # Write to PNG
    png_writer = vtk.vtkPNGWriter()
    png_writer.SetFileName(filename)

    # Use window-to-image filter
    win_to_img = vtk.vtkWindowToImageFilter()
    win_to_img.SetInput(window)
    win_to_img.Update()

    png_writer.SetInputConnection(win_to_img.GetOutputPort())
    png_writer.Write()

    print(f"Rendered: {filename}")

# Load and process meshes
print("Loading meshes...")
reb_mesh_raw = trimesh.load("spike/outputs_reb/reb.stl")
src_mesh_raw = trimesh.load("spike/source_intake.stl")

print("Aligning meshes...")
reb_mesh = align_mesh(reb_mesh_raw)
src_mesh = align_mesh(src_mesh_raw)

print("Cropping to mouth band (z0-8mm)...")
reb_band = crop_mesh_z(reb_mesh, z_max=8)
src_band = crop_mesh_z(src_mesh, z_max=8)

print(f"Reb band: {len(reb_band.vertices)} verts, {len(reb_band.faces)} faces")
print(f"Src band: {len(src_band.vertices)} verts, {len(src_band.faces)} faces")

print("\nRendering VTK visualizations...")
render_mesh_vtk(reb_band, "spike/_lipdefect_reb.png", "REB Lip/Mouth (z0-8)")
render_mesh_vtk(src_band, "spike/_lipdefect_src.png", "SOURCE Lip/Mouth (z0-8)")

print("\nVisualizations saved:")
print("  spike/_lipdefect_reb.png")
print("  spike/_lipdefect_src.png")
