#!/usr/bin/env python3
"""
Lip-band metric: area-sampled coverage (z0-6 only) for both reb.stl and source_intake.stl
Metrics: cov@1mm, cov@0.5mm, p99, max_dev in BOTH directions.
Aligns meshes by centering both at origin (XY).
"""
import numpy as np
import trimesh
from scipy.spatial import cKDTree

def align_mesh(mesh):
    """
    Translate mesh so:
    - min-z is at 0
    - XY is centered at origin (by centroid)
    """
    mesh = trimesh.Trimesh(
        vertices=mesh.vertices.copy(),
        faces=mesh.faces,
        process=False
    )
    # Z: min -> 0
    min_z = mesh.vertices[:, 2].min()
    mesh.vertices[:, 2] -= min_z

    # XY: center at origin
    center_xy = mesh.centroid[:2]
    mesh.vertices[:, 0] -= center_xy[0]
    mesh.vertices[:, 1] -= center_xy[1]

    return mesh

def sample_band(mesh, z_max=6, samples=10000):
    """Sample surface points within z=0 to z=z_max"""
    # Sample uniformly across surface
    points, face_idx = trimesh.sample.sample_surface(mesh, count=samples)

    # Filter by z range
    mask = (points[:, 2] >= 0) & (points[:, 2] <= z_max)
    band_points = points[mask]

    return band_points

def compute_directional_coverage(source_pts, reb_pts, thresholds=[0.5, 1.0]):
    """
    Compute coverage: for each source point, find closest reb point.
    Coverage = % of source points within threshold distance.
    """
    tree = cKDTree(reb_pts)
    distances, _ = tree.query(source_pts)

    max_dev = distances.max()
    p99 = np.percentile(distances, 99)

    results = {"max_dev": max_dev, "p99": p99}
    for thresh in thresholds:
        cov = 100.0 * (distances <= thresh).sum() / len(distances)
        results[f"cov@{thresh}mm"] = cov

    return results

# Load meshes
print("Loading meshes...")
reb_mesh_raw = trimesh.load("spike/outputs_reb/reb.stl")
src_mesh_raw = trimesh.load("spike/source_intake.stl")

print(f"Reb mesh (raw): {len(reb_mesh_raw.vertices)} verts, {len(reb_mesh_raw.faces)} faces")
print(f"Src mesh (raw): {len(src_mesh_raw.vertices)} verts, {len(src_mesh_raw.faces)} faces")

# Align meshes
print("\nAligning meshes (z-min->0, XY centered)...")
reb_mesh = align_mesh(reb_mesh_raw)
src_mesh = align_mesh(src_mesh_raw)

print(f"Reb centroid after alignment: {reb_mesh.centroid}")
print(f"Src centroid after alignment: {src_mesh.centroid}")

# Sample bands (z0-6)
print("\nSampling lip band (z0-6mm)...")
reb_band = sample_band(reb_mesh, z_max=6, samples=15000)
src_band = sample_band(src_mesh, z_max=6, samples=15000)

print(f"Reb band points: {len(reb_band)}")
print(f"Src band points: {len(src_band)}")

# Bidirectional coverage
print("\n" + "="*60)
print("LIP-BAND METRIC (z0-6mm)")
print("="*60)

print("\nSOURCE -> REB (source points covered by reb):")
src_to_reb = compute_directional_coverage(src_band, reb_band)
for k, v in src_to_reb.items():
    if "cov" in k:
        print(f"  {k}: {v:.2f}%")
    else:
        print(f"  {k}: {v:.4f} mm")

print("\nREB -> SOURCE (reb points covered by source):")
reb_to_src = compute_directional_coverage(reb_band, src_band)
for k, v in reb_to_src.items():
    if "cov" in k:
        print(f"  {k}: {v:.2f}%")
    else:
        print(f"  {k}: {v:.4f} mm")

print("\n" + "="*60)
# Verdict: is the metric honest?
print("VERDICT: ", end="")
avg_cov_05 = (src_to_reb["cov@0.5mm"] + reb_to_src["cov@0.5mm"]) / 2
if avg_cov_05 < 80:
    print("METRIC IS MASKING A SIGNIFICANT DEFECT (cov@0.5mm < 80%)")
    print(f"  MAGNITUDE: avg cov@0.5mm = {avg_cov_05:.1f}%")
    print(f"  MAX DEV: {src_to_reb['max_dev']:.3f}mm (src->reb), {reb_to_src['max_dev']:.3f}mm (reb->src)")
elif src_to_reb["max_dev"] > 2.0 or reb_to_src["max_dev"] > 2.0:
    print("METRIC PARTIALLY HONEST: max_dev > 2mm indicates localized severe errors")
else:
    print("METRIC APPEARS HONEST: good bidirectional coverage at 0.5mm threshold")
