"""Torus primitive: fit a donut.

Ground truth: one toroidal surface, major radius 30, minor radius 8,
volume 37899.3, one closed solid.
"""
from pathlib import Path

import numpy as np
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_SOLID
from OCC.Core.BRepCheck import BRepCheck_Analyzer
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepGProp import brepgprop

from reshape.io_mesh import load_mesh
from reshape.segment import segment
from reshape.fit import fit_primitives, Torus, Plane, Cylinder, Cone, Sphere
from reshape.merge import consolidate
from reshape.build import build_solid

FIXTURE = Path(__file__).parent / "fixtures" / "torus.stl"


def _pipeline():
    mesh = load_mesh(FIXTURE)
    labels = segment(mesh)
    prims = consolidate(mesh, labels, fit_primitives(mesh, labels))
    return mesh, labels, prims


def test_fits_a_single_torus():
    _, _, prims = _pipeline()
    assert sum(isinstance(p, Torus) for p in prims) == 1
    assert all(not isinstance(p, (Plane, Cylinder, Cone, Sphere)) for p in prims)


def test_torus_radii():
    _, _, prims = _pipeline()
    t = next(p for p in prims if isinstance(p, Torus))
    assert abs(t.major_radius - 30.0) < 0.2
    assert abs(t.minor_radius - 8.0) < 0.1


def test_torus_axis_is_z():
    _, _, prims = _pipeline()
    t = next(p for p in prims if isinstance(p, Torus))
    axis = t.axis_dir / np.linalg.norm(t.axis_dir)
    assert abs(abs(axis @ np.array([0, 0, 1.0])) - 1.0) < 1e-2


def test_torus_builds_to_correct_solid():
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
    assert abs(abs(props.Mass()) - 37899.3) < 200.0
