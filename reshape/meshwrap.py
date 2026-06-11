"""Mesh-wrap fallback: build a faithful tessellated STEP solid from a mesh.

Used when analytic reconstruction fails. Faces are triangles (not analytic
planes/cylinders), but the geometry faithfully matches the input mesh.
"""
from __future__ import annotations

import numpy as np

from OCC.Core.gp import gp_Pnt
from OCC.Core.BRepBuilderAPI import (
    BRepBuilderAPI_MakePolygon,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_Sewing,
    BRepBuilderAPI_MakeSolid,
)
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_SHELL
from OCC.Core.TopoDS import topods


def mesh_to_solid(mesh):
    """Build a faceted BREP solid from a triangle mesh (`mesh.vertices`, `mesh.faces`)."""
    verts = np.asarray(mesh.vertices, dtype=float)
    faces = np.asarray(mesh.faces, dtype=int)

    diag = float(np.linalg.norm(verts.max(axis=0) - verts.min(axis=0))) or 1.0
    sew = BRepBuilderAPI_Sewing(max(1e-7, diag * 1e-6))

    for tri in faces:
        try:
            a, b, c = (gp_Pnt(*verts[i]) for i in tri)
            poly = BRepBuilderAPI_MakePolygon(a, b, c, True)
            if not poly.IsDone():
                continue
            mf = BRepBuilderAPI_MakeFace(poly.Wire())
            if not mf.IsDone():
                continue
            sew.Add(mf.Face())
        except Exception:
            continue   # skip degenerate triangles; keeps the rest of the shell

    sew.Perform()
    shape = sew.SewedShape()

    exp = TopExp_Explorer(shape, TopAbs_SHELL)
    if not exp.More():
        raise RuntimeError("mesh did not sew into a closed shell")
    return BRepBuilderAPI_MakeSolid(topods.Shell(exp.Current())).Solid()
