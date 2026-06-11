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

from .io_mesh import Mesh
from .fit import Plane, Cylinder, Cone, Sphere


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


def _centroid(solid) -> np.ndarray:
    props = GProp_GProps()
    brepgprop.VolumeProperties(solid, props)
    c = props.CentreOfMass()
    return np.array([c.X(), c.Y(), c.Z()])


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
        else:  # pragma: no cover
            raise TypeError(f"unsupported primitive: {type(prim)}")

    # MakerVolume intersects all surfaces and partitions space into cells.
    mv = BOPAlgo_MakerVolume()
    mv.SetArguments(faces)
    mv.SetIntersect(True)
    mv.SetAvoidInternalShapes(True)
    mv.Perform()

    # Keep every cell whose interior is inside the original mesh; the part is
    # their union. (Convex parts -> 1 cell; stepped/non-convex -> several;
    # hole "plug" cells fall outside the mesh and are dropped.)
    ref = trimesh.Trimesh(vertices=mesh.vertices, faces=mesh.faces, process=False)
    cells, centroids = [], []
    exp = TopExp_Explorer(mv.Shape(), TopAbs_SOLID)
    while exp.More():
        solid = topods.Solid(exp.Current())
        cells.append(solid)
        centroids.append(_centroid(solid))
        exp.Next()
    if not cells:
        raise RuntimeError("MakerVolume produced no solid")

    inside = ref.contains(np.array(centroids))
    kept = [c for c, ins in zip(cells, inside) if ins]
    if not kept:
        raise RuntimeError("no MakerVolume cell lies inside the mesh")

    fused = kept[0]
    for c in kept[1:]:
        fused = BRepAlgoAPI_Fuse(fused, c).Shape()

    # Merge coplanar / co-cylindrical faces and collinear edges left by the
    # boolean so the result has the minimal analytic face set.
    usd = ShapeUpgrade_UnifySameDomain(fused, True, True, True)
    usd.Build()
    result = usd.Shape()

    exp = TopExp_Explorer(result, TopAbs_SOLID)
    if exp.More():
        return topods.Solid(exp.Current())
    return result
