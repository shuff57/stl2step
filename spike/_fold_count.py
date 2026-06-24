#!/usr/bin/env python3
"""
Fold/coincident-face count: detect near-parallel face pairs with coincident centroids.
In the mouth region (z0-8), count face pairs where:
  - Centroids within ~0.3mm
  - Normals anti-parallel (|dot| > 0.95)
This detects overlapping/folded faces from the discrete-feature overlap-fuse approach.
"""
import numpy as np
import trimesh
from scipy.spatial import cKDTree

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

def detect_fold_pairs(mesh, z_max=8, centroid_thresh=0.3, normal_thresh=0.95):
    """
    Detect coincident-face pairs in the z0-z_max band.
    Returns: fold_count, cluster_locations (list of xyz tuples)
    """
    # Get face centroids and normals
    centroids = mesh.triangles_center
    normals = mesh.face_normals

    # Filter to z-band
    mask = (centroids[:, 2] >= 0) & (centroids[:, 2] <= z_max)
    band_idx = np.where(mask)[0]
    band_cents = centroids[band_idx]
    band_norms = normals[band_idx]

    print(f"  Faces in z0-{z_max}: {len(band_idx)} / {len(mesh.faces)}")

    # Build KD-tree for centroid proximity
    tree = cKDTree(band_cents)
    fold_pairs = set()
    cluster_locations = []

    # For each face, find neighbors within centroid_thresh
    for i, idx_i in enumerate(band_idx):
        neighbors = tree.query_ball_point(band_cents[i], r=centroid_thresh)

        for j_local in neighbors:
            if i >= j_local:
                continue  # avoid double-counting
            j_global = band_idx[j_local]

            # Check normal anti-parallelism
            dot_product = abs(np.dot(band_norms[i], band_norms[j_local]))
            if dot_product > normal_thresh:
                fold_pairs.add((i, j_local))
                # Record location (average of the two face centroids)
                loc = (band_cents[i] + band_cents[j_local]) / 2
                cluster_locations.append(loc)

    return len(fold_pairs), cluster_locations

# Load meshes
print("Loading meshes...")
reb_mesh_raw = trimesh.load("spike/outputs_reb/reb.stl")
src_mesh_raw = trimesh.load("spike/source_intake.stl")

print(f"Reb mesh: {len(reb_mesh_raw.vertices)} verts, {len(reb_mesh_raw.faces)} faces")
print(f"Src mesh: {len(src_mesh_raw.vertices)} verts, {len(src_mesh_raw.faces)} faces")

# Align
print("Aligning meshes...")
reb_mesh = align_mesh(reb_mesh_raw)
src_mesh = align_mesh(src_mesh_raw)

# Detect folds in mouth region (z0-8)
print("\n" + "="*60)
print("FOLD/COINCIDENT-FACE COUNT (z0-8mm)")
print("="*60)

print("\nREB (rebuild):")
reb_folds, reb_locs = detect_fold_pairs(reb_mesh, z_max=8, centroid_thresh=0.3, normal_thresh=0.95)
print(f"  Fold count: {reb_folds}")

print("\nSOURCE (original):")
src_folds, src_locs = detect_fold_pairs(src_mesh, z_max=8, centroid_thresh=0.3, normal_thresh=0.95)
print(f"  Fold count: {src_folds}")

print("\n" + "="*60)
print(f"DELTA: reb {reb_folds} vs source {src_folds} (hypothesis: ~55 vs ~7)")
if reb_folds > 3 * src_folds:
    print(">>> SIGNIFICANT EXCESS OF FOLDS IN REB: consistent with overlap-fuse defect")
else:
    print(">>> Fold delta not conclusive (may indicate different mesh topology)")

# Cluster analysis: where are the reb folds?
if reb_locs:
    reb_locs = np.array(reb_locs)
    print(f"\nREB fold cluster statistics:")
    print(f"  Count: {len(reb_locs)}")
    print(f"  Z range: {reb_locs[:, 2].min():.3f} - {reb_locs[:, 2].max():.3f} mm")
    print(f"  XY bbox: x=[{reb_locs[:, 0].min():.1f}, {reb_locs[:, 0].max():.1f}] "
          f"y=[{reb_locs[:, 1].min():.1f}, {reb_locs[:, 1].max():.1f}]")

    # Find densest regions (k-means-like clustering)
    if len(reb_locs) > 10:
        # Sort by z to identify bands
        sorted_z = np.sort(reb_locs[:, 2])
        z_gaps = np.diff(sorted_z)
        if len(z_gaps) > 0:
            print(f"  Z distribution (sorted): min={sorted_z[0]:.3f}, p25={np.percentile(sorted_z, 25):.3f}, "
                  f"p50={np.percentile(sorted_z, 50):.3f}, p75={np.percentile(sorted_z, 75):.3f}, max={sorted_z[-1]:.3f}")

            # Identify multi-face overlap clusters by proximity in XY
            if len(reb_locs) > 20:
                print(f"\n  Top fold-cluster locations (first 20):")
                for i, loc in enumerate(reb_locs[:20]):
                    print(f"    [{i+1:2d}] xyz=({loc[0]:6.2f}, {loc[1]:6.2f}, {loc[2]:5.2f})")

if src_locs:
    src_locs = np.array(src_locs)
    print(f"\nSOURCE fold cluster statistics:")
    print(f"  Count: {len(src_locs)}")
    if len(src_locs) > 0:
        print(f"  Z range: {src_locs[:, 2].min():.3f} - {src_locs[:, 2].max():.3f} mm")
        print(f"  XY bbox: x=[{src_locs[:, 0].min():.1f}, {src_locs[:, 0].max():.1f}] "
              f"y=[{src_locs[:, 1].min():.1f}, {src_locs[:, 1].max():.1f}]")
