"""Stage 3 (cones): fit a conical surface to a frustum.

The frustum is a truncated cone: one conical side + a top and bottom plane.
Ground truth: 2 planes + 1 cone, half-angle 18.43 deg, volume 21991.1, a
single watertight 3-face solid.
"""
from pathlib import Path

import numpy as np
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_FACE, TopAbs_SOLID
from OCC.Core.BRepCheck import BRepCheck_Analyzer
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepGProp import brepgprop

from stl2step.io_mesh import load_mesh
from stl2step.segment import segment
from stl2step.fit import fit_primitives, Plane, Cylinder, Cone
from stl2step.merge import consolidate
from stl2step.build import build_solid

FIXTURE = Path(__file__).parent / "fixtures" / "frustum.stl"


def _count(shape, typ):
    exp, n = TopExp_Explorer(shape, typ), 0
    while exp.More():
        n += 1
        exp.Next()
    return n


def _pipeline():
    mesh = load_mesh(FIXTURE)
    labels = segment(mesh)
    prims = consolidate(mesh, labels, fit_primitives(mesh, labels))
    return mesh, labels, prims


def test_fits_two_planes_one_cone():
    _, _, prims = _pipeline()
    assert sum(isinstance(p, Plane) for p in prims) == 2
    assert sum(isinstance(p, Cone) for p in prims) == 1
    assert sum(isinstance(p, Cylinder) for p in prims) == 0


def test_cone_half_angle_is_accurate():
    _, _, prims = _pipeline()
    cone = next(p for p in prims if isinstance(p, Cone))
    assert abs(np.degrees(cone.half_angle) - 18.4349) < 0.5


def test_cone_axis_is_z():
    _, _, prims = _pipeline()
    cone = next(p for p in prims if isinstance(p, Cone))
    axis = cone.axis_dir / np.linalg.norm(cone.axis_dir)
    assert abs(abs(axis @ np.array([0, 0, 1.0])) - 1.0) < 1e-2


def test_frustum_builds_to_correct_solid():
    mesh, labels, prims = _pipeline()
    solid = build_solid(mesh, labels, prims)
    assert _count(solid, TopAbs_SOLID) == 1
    assert _count(solid, TopAbs_FACE) == 3
    assert BRepCheck_Analyzer(solid).IsValid()
    props = GProp_GProps()
    brepgprop.VolumeProperties(solid, props)
    assert abs(abs(props.Mass()) - 21991.1) < 50.0
