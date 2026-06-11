"""Stage 1 -- preprocess: load STL into an internal mesh.

The loader must give us merged vertices, unit per-face normals, and edge
adjacency. Downstream segmentation/fitting depends on all three.
"""
from pathlib import Path

import numpy as np

from stl2step.io_mesh import load_mesh

FIXTURE = Path(__file__).parent / "fixtures" / "plate.stl"


def test_load_returns_mesh_with_consistent_arrays():
    mesh = load_mesh(FIXTURE)
    assert mesh.vertices.ndim == 2 and mesh.vertices.shape[1] == 3
    assert mesh.faces.ndim == 2 and mesh.faces.shape[1] == 3
    assert mesh.faces.shape[0] > 0
    # every face index references a real vertex
    assert mesh.faces.max() < mesh.vertices.shape[0]


def test_coincident_vertices_are_merged():
    # A watertight solid mesh shares vertices; an unmerged STL would have
    # 3 * n_faces vertices. Merged must be far fewer.
    mesh = load_mesh(FIXTURE)
    assert mesh.vertices.shape[0] < mesh.faces.shape[0] * 3


def test_face_normals_are_unit_length():
    mesh = load_mesh(FIXTURE)
    norms = np.linalg.norm(mesh.face_normals, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-6)


def test_mesh_is_manifold_every_edge_shared_by_two_faces():
    # For a closed solid, each undirected edge belongs to exactly two faces.
    mesh = load_mesh(FIXTURE)
    counts = {}
    for tri in mesh.faces:
        for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
            key = (int(min(a, b)), int(max(a, b)))
            counts[key] = counts.get(key, 0) + 1
    assert set(counts.values()) == {2}


def test_face_adjacency_pairs_share_an_edge():
    mesh = load_mesh(FIXTURE)
    adj = mesh.face_adjacency  # (M, 2) array of face-index pairs
    assert adj.ndim == 2 and adj.shape[1] == 2
    # each adjacent pair must share exactly two vertices
    for i, j in adj[:50]:
        shared = set(mesh.faces[i].tolist()) & set(mesh.faces[j].tolist())
        assert len(shared) == 2
