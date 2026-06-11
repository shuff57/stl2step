"""Stage 4-5 -- build a watertight BREP solid from analytic primitives.

Rather than hand-order trimmed wires, we hand OpenCASCADE the analytic
*surfaces* (planes sized to the part, cylinders as full tubes) and let
BOPAlgo_MakerVolume compute their exact intersections and assemble the solid
cells. Intersections of analytic surfaces are analytic curves (lines, circles),
so the resulting BREP has clean analytic edges -- the Tier-3 goal.

MakerVolume yields several cells (for the plate: the part plus two cylinder
plugs). We select the cell whose volume matches the input mesh.
"""
from __future__ import annotations

import math

import numpy as np
import trimesh
from OCC.Core.gp import gp_Pnt, gp_Dir, gp_Pln, gp_Ax3
from OCC.Core.Geom import (
    Geom_CylindricalSurface,
    Geom_ConicalSurface,
    Geom_SphericalSurface,
    Geom_ToroidalSurface,
)
from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCC.Core.BOPAlgo import BOPAlgo_MakerVolume
from OCC.Core.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCC.Core.TopTools import TopTools_ListOfShape
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_SOLID
from OCC.Core.TopoDS import topods
from OCC.Core.BRepGProp import brepgprop
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepClass3d import BRepClass3d_SolidClassifier
from OCC.Core.TopAbs import TopAbs_IN

from .io_mesh import Mesh
from .fit import Plane, Cylinder, Cone, Sphere, Torus


def _plane_face(p: Plane, half: float):
    pln = gp_Pln(gp_Pnt(*p.point), gp_Dir(*p.normal))
    return BRepBuilderAPI_MakeFace(pln, -half, half, -half, half).Face()


def _cylinder_face(c: Cylinder, half: float):
    ax3 = gp_Ax3(gp_Pnt(*c.axis_point), gp_Dir(*c.axis_dir))
    surf = Geom_CylindricalSurface(ax3, c.radius)
    return BRepBuilderAPI_MakeFace(surf, 0.0, 2 * math.pi, -half, half, 1e-6).Face()


def _cone_face(c: Cone, vmax: float):
    # Reference radius 0 at the apex; v runs along the slant from apex outward.
    ax3 = gp_Ax3(gp_Pnt(*c.apex), gp_Dir(*c.axis_dir))
    surf = Geom_ConicalSurface(ax3, c.half_angle, 0.0)
    return BRepBuilderAPI_MakeFace(surf, 0.0, 2 * math.pi, 1e-3, vmax, 1e-6).Face()


def _sphere_face(s: Sphere):
    ax3 = gp_Ax3(gp_Pnt(*s.center), gp_Dir(0, 0, 1))
    surf = Geom_SphericalSurface(ax3, s.radius)
    return BRepBuilderAPI_MakeFace(
        surf, 0.0, 2 * math.pi, -math.pi / 2, math.pi / 2, 1e-6
    ).Face()


def _torus_face(t: Torus):
    ax3 = gp_Ax3(gp_Pnt(*t.center), gp_Dir(*t.axis_dir))
    surf = Geom_ToroidalSurface(ax3, t.major_radius, t.minor_radius)
    return BRepBuilderAPI_MakeFace(
        surf, 0.0, 2 * math.pi, 0.0, 2 * math.pi, 1e-6
    ).Face()


def _mesh_interior_samples(ref, mesh, n: int = 18, cap: int = 400) -> np.ndarray:
    """Deterministic grid of points lying inside the mesh material."""
    lo, hi = mesh.vertices.min(0), mesh.vertices.max(0)
    axes = [np.linspace(lo[i], hi[i], n + 2)[1:-1] for i in range(3)]
    gx, gy, gz = np.meshgrid(*axes, indexing="ij")
    pts = np.column_stack([gx.ravel(), gy.ravel(), gz.ravel()])
    pts = pts[ref.contains(pts)]
    if len(pts) > cap:
        pts = pts[:: len(pts) // cap + 1]
    return pts


def _contains_any(solid, points: np.ndarray) -> bool:
    cls = BRepClass3d_SolidClassifier(solid)
    for p in points:
        cls.Perform(gp_Pnt(float(p[0]), float(p[1]), float(p[2])), 1e-7)
        if cls.State() == TopAbs_IN:
            return True
    return False


def build_solid(mesh: Mesh, labels: np.ndarray, primitives):
    diag = float(np.linalg.norm(mesh.vertices.max(0) - mesh.vertices.min(0)))
    half = 2.0 * diag  # oversize so every surface spans the whole part

    faces = TopTools_ListOfShape()
    for prim in primitives:
        if isinstance(prim, Plane):
            faces.Append(_plane_face(prim, half))
        elif isinstance(prim, Cylinder):
            faces.Append(_cylinder_face(prim, half))
        elif isinstance(prim, Cone):
            # extend the conical face past the farthest vertex from the apex
            vmax = 1.3 * float(np.linalg.norm(mesh.vertices - prim.apex, axis=1).max())
            faces.Append(_cone_face(prim, vmax))
        elif isinstance(prim, Sphere):
            faces.Append(_sphere_face(prim))
        elif isinstance(prim, Torus):
            faces.Append(_torus_face(prim))
        else:  # pragma: no cover
            raise TypeError(f"unsupported primitive: {type(prim)}")

    # MakerVolume intersects all surfaces and partitions space into cells.
    mv = BOPAlgo_MakerVolume()
    mv.SetArguments(faces)
    mv.SetIntersect(True)
    mv.SetAvoidInternalShapes(True)
    mv.Perform()

    # Keep every cell that holds part material; the part is their union.
    # (Convex -> 1 cell; stepped/non-convex -> several; hole "plug" cells hold
    # no material and are dropped.) We test cells against interior sample points
    # of the mesh rather than a cell centroid, which would fall in the hole of a
    # non-convex cell (e.g. a torus).
    ref = trimesh.Trimesh(vertices=mesh.vertices, faces=mesh.faces, process=False)
    samples = _mesh_interior_samples(ref, mesh)
    cells = []
    exp = TopExp_Explorer(mv.Shape(), TopAbs_SOLID)
    while exp.More():
        cells.append(topods.Solid(exp.Current()))
        exp.Next()
    if not cells:
        raise RuntimeError("MakerVolume produced no solid")

    kept = [c for c in cells if _contains_any(c, samples)]
    if not kept:
        raise RuntimeError("no MakerVolume cell holds part material")

    fused = kept[0]
    for c in kept[1:]:
        fused = BRepAlgoAPI_Fuse(fused, c).Shape()

    # Merge coplanar / co-cylindrical faces and collinear edges left by the
    # boolean so the result has the minimal analytic face set. On pathological
    # inputs (e.g. organic meshes) this can fail; keep the un-unified fused
    # solid rather than crashing.
    try:
        usd = ShapeUpgrade_UnifySameDomain(fused, True, True, True)
        usd.Build()
        result = usd.Shape()
    except RuntimeError:
        result = fused

    exp = TopExp_Explorer(result, TopAbs_SOLID)
    if exp.More():
        return topods.Solid(exp.Current())
    return result
