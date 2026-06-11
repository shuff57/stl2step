"""Stage 3b -- consolidate fragmented regions into one primitive per surface.

Segmentation fragments a single real surface into many regions whenever the
mesh has engraved text, chamfers, or uneven tessellation across that surface.
Each fragment fits the *same* analytic surface, so we group fragments that
agree on surface parameters, refit each group from the union of its points for
accuracy, and drop size slivers (blend bands / noise) that no dominant surface
claims.
"""
from __future__ import annotations

import numpy as np

from .io_mesh import Mesh
from .fit import (
    Plane, Cylinder, Cone, Sphere, Torus,
    _fit_plane, _fit_cylinder, _fit_cone, _fit_sphere, _fit_torus,
)


def _plane_match(a: Plane, b: Plane, angle_tol, offset_tol) -> bool:
    na, nb = a.normal, b.normal
    # signed (not abs): opposite-facing faces are different surfaces, even when
    # they sit within offset_tol of each other (thin parts).
    if float(na @ nb) < np.cos(np.radians(angle_tol)):
        return False
    return abs(float((b.point - a.point) @ na)) < offset_tol


def _cylinder_match(a: Cylinder, b: Cylinder, angle_tol, offset_tol, radius_tol) -> bool:
    ua, ub = a.axis_dir, b.axis_dir
    if abs(float(ua @ ub)) < np.cos(np.radians(angle_tol)):
        return False
    if abs(a.radius - b.radius) > radius_tol:
        return False
    # distance between the two (parallel) axis lines
    w = b.axis_point - a.axis_point
    perp = w - (w @ ua) * ua
    return float(np.linalg.norm(perp)) < offset_tol


def _cone_match(a: Cone, b: Cone, angle_tol, offset_tol) -> bool:
    if float(a.axis_dir @ b.axis_dir) < np.cos(np.radians(angle_tol)):
        return False
    if abs(a.half_angle - b.half_angle) > np.radians(2 * angle_tol):
        return False
    return float(np.linalg.norm(a.apex - b.apex)) < offset_tol


def _sphere_match(a: Sphere, b: Sphere, offset_tol, radius_tol) -> bool:
    return (abs(a.radius - b.radius) < radius_tol
            and float(np.linalg.norm(a.center - b.center)) < offset_tol)


def _torus_match(a: Torus, b: Torus, angle_tol, offset_tol, radius_tol) -> bool:
    if float(a.axis_dir @ b.axis_dir) < np.cos(np.radians(angle_tol)):
        return False
    if abs(a.major_radius - b.major_radius) > radius_tol:
        return False
    if abs(a.minor_radius - b.minor_radius) > radius_tol:
        return False
    return float(np.linalg.norm(a.center - b.center)) < offset_tol


def consolidate(
    mesh: Mesh,
    labels: np.ndarray,
    primitives,
    *,
    angle_tol_deg: float = 3.0,
    offset_tol: float | None = None,
    radius_tol: float | None = None,
    min_fraction: float = 0.005,
    return_face_surface: bool = False,
):
    """Group same-surface regions, refit each group, drop slivers.

    Returns a consolidated list of primitives (one per real surface). With
    return_face_surface=True, also returns an (F,) array mapping each face to its
    surface index (or -1 for dropped sliver faces).
    """
    diag = float(np.linalg.norm(mesh.vertices.max(0) - mesh.vertices.min(0)))
    if offset_tol is None:
        offset_tol = 0.01 * diag
    if radius_tol is None:
        radius_tol = 0.02 * diag

    tri_counts = np.bincount(labels, minlength=len(primitives))

    # Greedily assign each region to a group of like primitives.
    groups: list[dict] = []  # each: {"rep": primitive, "regions": [ids]}
    for r, prim in enumerate(primitives):
        for g in groups:
            rep = g["rep"]
            if isinstance(prim, Plane) and isinstance(rep, Plane):
                if _plane_match(rep, prim, angle_tol_deg, offset_tol):
                    g["regions"].append(r)
                    break
            elif isinstance(prim, Cylinder) and isinstance(rep, Cylinder):
                if _cylinder_match(rep, prim, angle_tol_deg, offset_tol, radius_tol):
                    g["regions"].append(r)
                    break
            elif isinstance(prim, Cone) and isinstance(rep, Cone):
                if _cone_match(rep, prim, angle_tol_deg, offset_tol):
                    g["regions"].append(r)
                    break
            elif isinstance(prim, Sphere) and isinstance(rep, Sphere):
                if _sphere_match(rep, prim, offset_tol, radius_tol):
                    g["regions"].append(r)
                    break
            elif isinstance(prim, Torus) and isinstance(rep, Torus):
                if _torus_match(rep, prim, angle_tol_deg, offset_tol, radius_tol):
                    g["regions"].append(r)
                    break
        else:
            groups.append({"rep": prim, "regions": [r]})

    total_tris = int(tri_counts.sum())
    out = []
    face_surface = np.full(labels.shape, -1, dtype=np.int64)
    for g in groups:
        region_ids = g["regions"]
        group_tris = int(sum(tri_counts[r] for r in region_ids))
        if group_tris < max(1, min_fraction * total_tris):
            continue  # sliver: blend band or noise, no dominant surface

        face_mask = np.isin(labels, region_ids)
        face_surface[face_mask] = len(out)
        vids = np.unique(mesh.faces[face_mask].reshape(-1))
        pts = mesh.vertices[vids]

        if isinstance(g["rep"], Plane):
            prim, _ = _fit_plane(pts)
            mean_n = mesh.face_normals[face_mask].mean(axis=0)
            if float(prim.normal @ mean_n) < 0:
                prim.normal = -prim.normal
        elif isinstance(g["rep"], Cylinder):
            prim, _ = _fit_cylinder(pts, mesh.face_normals[face_mask])
        elif isinstance(g["rep"], Cone):
            prim, _ = _fit_cone(pts, mesh.face_normals[face_mask])
        elif isinstance(g["rep"], Sphere):
            prim, _ = _fit_sphere(pts)
        else:
            prim, _ = _fit_torus(pts, mesh.vertex_normals[vids])
        out.append(prim)

    if return_face_surface:
        return out, face_surface
    return out
