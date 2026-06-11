"""Stage 2 -- segmentation: cluster triangles into single-surface regions.

A region is a connected set of faces joined only across *smooth* edges --
adjacency pairs whose dihedral angle is below the feature threshold. Sharp
edges (real CAD boundaries) are not traversed, so each fitted surface ends up
as its own region. Facet steps on a cylinder are gentle, so the whole wall
stays one region.
"""
from __future__ import annotations

import numpy as np

from .io_mesh import Mesh


def _find(parent: np.ndarray, i: int) -> int:
    root = i
    while parent[root] != root:
        root = parent[root]
    while parent[i] != root:  # path compression
        parent[i], i = root, parent[i]
    return root


def segment(mesh: Mesh, feature_angle_deg: float = 25.0) -> np.ndarray:
    """Return an (F,) int array labeling each face with a dense region id."""
    n = mesh.faces.shape[0]
    parent = np.arange(n)

    adj = mesh.face_adjacency
    if adj.size:
        nrm = mesh.face_normals
        dots = np.clip(np.sum(nrm[adj[:, 0]] * nrm[adj[:, 1]], axis=1), -1.0, 1.0)
        dihedral = np.degrees(np.arccos(dots))
        smooth = adj[dihedral < feature_angle_deg]
        for a, b in smooth:
            ra, rb = _find(parent, int(a)), _find(parent, int(b))
            if ra != rb:
                parent[ra] = rb

    roots = np.array([_find(parent, i) for i in range(n)])
    # densify root ids -> 0..K-1
    _, labels = np.unique(roots, return_inverse=True)
    return labels.astype(np.int64)
