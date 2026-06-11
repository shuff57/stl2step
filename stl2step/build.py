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
from OCC.Core.gp import gp_Pnt, gp_Dir, gp_Pln, gp_Ax3
from OCC.Core.Geom import Geom_CylindricalSurface
from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCC.Core.BOPAlgo import BOPAlgo_MakerVolume
from OCC.Core.TopTools import TopTools_ListOfShape
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_SOLID
from OCC.Core.TopoDS import topods
from OCC.Core.BRepGProp import brepgprop
from OCC.Core.GProp import GProp_GProps

from .io_mesh import Mesh
from .fit import Plane, Cylinder


def _mesh_volume(mesh: Mesh) -> float:
    v = mesh.vertices[mesh.faces]               # (F,3,3)
    cross = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    return abs(float(np.sum(np.einsum("ij,ij->i", v[:, 0], cross)) / 6.0))


def _plane_face(p: Plane, half: float):
    pln = gp_Pln(gp_Pnt(*p.point), gp_Dir(*p.normal))
    return BRepBuilderAPI_MakeFace(pln, -half, half, -half, half).Face()


def _cylinder_face(c: Cylinder, half: float):
    ax3 = gp_Ax3(gp_Pnt(*c.axis_point), gp_Dir(*c.axis_dir))
    surf = Geom_CylindricalSurface(ax3, c.radius)
    return BRepBuilderAPI_MakeFace(surf, 0.0, 2 * math.pi, -half, half, 1e-6).Face()


def _solid_volume(solid) -> float:
    props = GProp_GProps()
    brepgprop.VolumeProperties(solid, props)
    return abs(props.Mass())


def build_solid(mesh: Mesh, labels: np.ndarray, primitives):
    diag = float(np.linalg.norm(mesh.vertices.max(0) - mesh.vertices.min(0)))
    half = 2.0 * diag  # oversize so every surface spans the whole part

    faces = TopTools_ListOfShape()
    for prim in primitives:
        if isinstance(prim, Plane):
            faces.Append(_plane_face(prim, half))
        elif isinstance(prim, Cylinder):
            faces.Append(_cylinder_face(prim, half))
        else:  # pragma: no cover
            raise TypeError(f"unsupported primitive: {type(prim)}")

    mv = BOPAlgo_MakerVolume()
    mv.SetArguments(faces)
    mv.SetIntersect(True)
    mv.SetAvoidInternalShapes(True)
    mv.Perform()
    result = mv.Shape()

    target = _mesh_volume(mesh)
    best, best_err = None, None
    exp = TopExp_Explorer(result, TopAbs_SOLID)
    while exp.More():
        solid = topods.Solid(exp.Current())
        err = abs(_solid_volume(solid) - target)
        if best_err is None or err < best_err:
            best, best_err = solid, err
        exp.Next()

    if best is None:
        raise RuntimeError("MakerVolume produced no solid")
    return best
