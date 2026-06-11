"""Strip engraving: remove recessed decorative detail embedded in one face.

Engraving (text, logos, decorative marks) appears as a cluster of small surfaces
that sits *inside* a single larger face -- the whole cluster borders exactly one
big face. Real features differ: a through-hole borders two faces, a fillet/chamfer
borders two faces, a step ledge is itself a large face. So we remove only the
small-surface clusters whose sole large neighbour is one base face; that base
face is then extended to fill in the recess, reconstructing the clean part.
"""
from __future__ import annotations

import numpy as np

from .io_mesh import Mesh


def _surface_areas(mesh: Mesh, face_surface: np.ndarray, n_surf: int) -> np.ndarray:
    tris = mesh.vertices[mesh.faces]
    areas = 0.5 * np.linalg.norm(
        np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]), axis=1
    )
    out = np.zeros(n_surf)
    for s in range(n_surf):
        out[s] = areas[face_surface == s].sum()
    return out


def strip_engraving(mesh: Mesh, primitives, face_surface: np.ndarray,
                    small_frac: float = 0.05):
    """Return primitives with engraving surfaces removed."""
    n = len(primitives)
    if n == 0:
        return list(primitives)

    area = _surface_areas(mesh, face_surface, n)
    total = float(area.sum())
    small = area < small_frac * total

    # surface adjacency from shared mesh edges
    neighbors: list[set] = [set() for _ in range(n)]
    for f, g in mesh.face_adjacency:
        a, b = int(face_surface[f]), int(face_surface[g])
        if a >= 0 and b >= 0 and a != b:
            neighbors[a].add(b)
            neighbors[b].add(a)

    # connected components among small surfaces (edges between two small ones)
    comp = [-1] * n
    components: list[list[int]] = []
    for s in range(n):
        if not small[s] or comp[s] != -1:
            continue
        stack, members = [s], []
        comp[s] = len(components)
        while stack:
            u = stack.pop()
            members.append(u)
            for v in neighbors[u]:
                if small[v] and comp[v] == -1:
                    comp[v] = len(components)
                    stack.append(v)
        components.append(members)

    # a component is engraving if its only large neighbour is a single face
    remove = set()
    for members in components:
        large_neighbors = set()
        for u in members:
            large_neighbors |= {v for v in neighbors[u] if not small[v]}
        if len(large_neighbors) == 1:
            remove.update(members)

    return [p for s, p in enumerate(primitives) if s not in remove]
