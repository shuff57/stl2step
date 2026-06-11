"""Sphere primitive: fit a ball.

Ground truth: a single spherical surface, radius 15, center origin,
volume 14137.17, one closed solid.
"""
from pathlib import Path

import numpy as np
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_SOLID
from OCC.Core.BRepCheck import BRepCheck_Analyzer
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepGProp import brepgprop

from stl2step.io_mesh import load_mesh
from stl2step.segment import segment
from stl2step.fit import fit_primitives, Sphere, Plane, Cylinder, Cone
from stl2step.merge import consolidate
from stl2step.build import build_solid

FIXTURE = Path(__file__).parent / "fixtures" / "ball.stl"


def _pipeline():
    mesh = load_mesh(FIXTURE)
    labels = segment(mesh)
    prims = consolidate(mesh, labels, fit_primitives(mesh, labels))
    return mesh, labels, prims


def test_fits_a_single_sphere():
    _, _, prims = _pipeline()
    assert sum(isinstance(p, Sphere) for p in prims) == 1
    assert all(not isinstance(p, (Plane, Cylinder, Cone)) for p in prims)


def test_sphere_radius_and_center():
    _, _, prims = _pipeline()
    s = next(p for p in prims if isinstance(p, Sphere))
    assert abs(s.radius - 15.0) < 1e-2
    assert np.linalg.norm(s.center) < 1e-2


def test_ball_builds_to_correct_solid():
    mesh, labels, prims = _pipeline()
    solid = build_solid(mesh, labels, prims)
    exp, n = TopExp_Explorer(solid, TopAbs_SOLID), 0
    while exp.More():
        n += 1
        exp.Next()
    assert n == 1
    assert BRepCheck_Analyzer(solid).IsValid()
    props = GProp_GProps()
    brepgprop.VolumeProperties(solid, props)
    assert abs(abs(props.Mass()) - 14137.17) < 50.0
