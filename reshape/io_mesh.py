"""Stage 1 -- preprocess: STL -> internal mesh.

Wraps trimesh to give downstream stages exactly what they need: merged
vertices, unit per-face normals, and face adjacency over shared edges.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import trimesh


@dataclass
class Mesh:
    vertices: np.ndarray        # (V, 3) float
    faces: np.ndarray           # (F, 3) int
    face_normals: np.ndarray    # (F, 3) unit
    face_adjacency: np.ndarray  # (M, 2) int -- face-index pairs sharing an edge
    vertex_normals: np.ndarray  # (V, 3) unit -- smooth normals at vertices


def load_mesh(path: str | Path) -> Mesh:
    # process=True merges coincident vertices and fixes winding.
    tm = trimesh.load(str(path), process=True, force="mesh")
    return Mesh(
        vertices=np.asarray(tm.vertices, dtype=float),
        faces=np.asarray(tm.faces, dtype=np.int64),
        face_normals=np.asarray(tm.face_normals, dtype=float),
        face_adjacency=np.asarray(tm.face_adjacency, dtype=np.int64),
        vertex_normals=np.asarray(tm.vertex_normals, dtype=float),
    )
