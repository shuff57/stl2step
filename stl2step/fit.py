"""Stage 3 -- fit a typed analytic primitive to each region.

A region is tried as a plane first; if its points are not flat enough it is fit
as a cylinder. Closed-form estimates are refined with scipy least-squares.

Plane:    points lie in a plane -> normal = smallest-variance direction (PCA).
Cylinder: surface normals are perpendicular to the axis, so the axis is the
          null direction of the region's normal matrix. Project points onto the
          plane perpendicular to the axis and fit a circle.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares

from .io_mesh import Mesh


@dataclass
class Plane:
    point: np.ndarray   # a point on the plane (3,)
    normal: np.ndarray  # unit normal (3,)


@dataclass
class Cylinder:
    axis_point: np.ndarray  # a point on the axis (3,)
    axis_dir: np.ndarray    # unit axis direction (3,)
    radius: float


@dataclass
class Cone:
    apex: np.ndarray      # cone apex (3,)
    axis_dir: np.ndarray  # unit axis, oriented toward increasing radius (3,)
    half_angle: float     # radians


def _region_vertex_ids(mesh: Mesh, faces_mask: np.ndarray) -> np.ndarray:
    return np.unique(mesh.faces[faces_mask].reshape(-1))


def _fit_plane(points: np.ndarray) -> tuple[Plane, float]:
    c = points.mean(axis=0)
    u, s, vt = np.linalg.svd(points - c, full_matrices=False)
    normal = vt[-1]                       # smallest singular direction
    resid = np.abs((points - c) @ normal)
    return Plane(point=c, normal=normal / np.linalg.norm(normal)), float(resid.max())


def _orthonormal_basis(d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    d = d / np.linalg.norm(d)
    seed = np.array([1.0, 0, 0]) if abs(d[0]) < 0.9 else np.array([0, 1.0, 0])
    u = np.cross(d, seed); u /= np.linalg.norm(u)
    v = np.cross(d, u)
    return u, v


def _fit_cylinder(points: np.ndarray, normals: np.ndarray) -> tuple[Cylinder, float]:
    # axis = null direction of the normal matrix (normals are perp to axis)
    _, _, vt = np.linalg.svd(normals - normals.mean(axis=0), full_matrices=False)
    axis = vt[-1]
    axis = axis / np.linalg.norm(axis)

    u, v = _orthonormal_basis(axis)
    c = points.mean(axis=0)
    p2 = np.column_stack([(points - c) @ u, (points - c) @ v])  # project to plane

    # algebraic (Kasa) circle fit: x^2+y^2 + D x + E y + F = 0
    A = np.column_stack([p2[:, 0], p2[:, 1], np.ones(len(p2))])
    b = -(p2[:, 0] ** 2 + p2[:, 1] ** 2)
    D, E, F = np.linalg.lstsq(A, b, rcond=None)[0]
    cx, cy = -D / 2, -E / 2
    r = float(np.sqrt(max(cx * cx + cy * cy - F, 0.0)))
    axis_point = c + cx * u + cy * v

    cyl = _refine_cylinder(points, axis, axis_point, r)
    # residual: distance of each point to the cylinder wall
    resid = _cylinder_residuals(points, cyl.axis_dir, cyl.axis_point, cyl.radius)
    return cyl, float(np.abs(resid).max())


def _cylinder_residuals(points, axis, axis_point, r) -> np.ndarray:
    w = points - axis_point
    along = w @ axis
    radial = w - np.outer(along, axis)
    return np.linalg.norm(radial, axis=1) - r


def _refine_cylinder(points, axis, axis_point, r) -> Cylinder:
    u, v = _orthonormal_basis(axis)

    def residuals(x):
        # x = [theta, phi (axis tilt), cu, cv (axis point offset), r]
        th, ph, cu, cv, rr = x
        d = axis + th * u + ph * v
        d = d / np.linalg.norm(d)
        ap = axis_point + cu * u + cv * v
        return _cylinder_residuals(points, d, ap, rr)

    sol = least_squares(residuals, x0=[0, 0, 0, 0, r], method="lm")
    th, ph, cu, cv, rr = sol.x
    d = axis + th * u + ph * v
    d = d / np.linalg.norm(d)
    ap = axis_point + cu * u + cv * v
    return Cylinder(axis_point=ap, axis_dir=d, radius=float(rr))


def _fit_cone(points: np.ndarray, normals: np.ndarray) -> tuple[Cone, float]:
    # A cone's surface normals make a constant angle with the axis, so (like a
    # cylinder) the axis is the least-variance direction of the normals.
    _, _, vt = np.linalg.svd(normals - normals.mean(axis=0), full_matrices=False)
    axis = vt[-1]
    axis = axis / np.linalg.norm(axis)

    # Radius grows linearly along the axis; fit rho = slope * t + intercept and
    # read the apex (rho = 0) and half-angle (atan slope) off the line.
    x0 = points.mean(axis=0)
    t = (points - x0) @ axis
    radial = (points - x0) - np.outer(t, axis)
    rho = np.linalg.norm(radial, axis=1)

    A = np.column_stack([t, np.ones_like(t)])
    slope, intercept = np.linalg.lstsq(A, rho, rcond=None)[0]
    if slope < 0:                      # orient axis toward increasing radius
        axis, t, slope, intercept = -axis, -t, -slope, intercept
    half_angle = float(np.arctan(abs(slope)))
    t_apex = -intercept / slope
    apex = x0 + t_apex * axis

    resid = (rho - (t - t_apex) * slope) * np.cos(half_angle)
    return Cone(apex=apex, axis_dir=axis, half_angle=half_angle), float(np.abs(resid).max())


def fit_primitives(mesh: Mesh, labels: np.ndarray, tol: float | None = None):
    if tol is None:
        diag = np.linalg.norm(mesh.vertices.max(0) - mesh.vertices.min(0))
        tol = 0.01 * diag

    prims = []
    for r in range(int(labels.max()) + 1):
        mask = labels == r
        vids = _region_vertex_ids(mesh, mask)
        pts = mesh.vertices[vids]
        plane, presid = _fit_plane(pts)
        if presid <= tol:
            # SVD gives a sign-ambiguous normal; orient it outward to match the
            # region's mesh normals so parallel faces stay distinguishable.
            mean_n = mesh.face_normals[mask].mean(axis=0)
            if float(plane.normal @ mean_n) < 0:
                plane.normal = -plane.normal
            prims.append(plane)
        else:
            cyl, cresid = _fit_cylinder(pts, mesh.face_normals[mask])
            if cresid <= tol:
                prims.append(cyl)
            else:
                cone, _ = _fit_cone(pts, mesh.face_normals[mask])
                prims.append(cone)
    return prims
