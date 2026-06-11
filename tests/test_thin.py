"""Regression: a thin slab must not have its two large faces merged.

The top and bottom faces sit 0.6mm apart -- closer than the merge offset
tolerance. They are distinguished only by opposite outward normals, so the
fitted plane normals must be oriented consistently (not sign-ambiguous) and the
merge must use a *signed* normal test. Otherwise the two faces fuse and the box
cannot close.

Ground truth: 6 planes, volume 3780.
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
from stl2step.fit import fit_primitives, Plane
from stl2step.merge import consolidate
from stl2step.build import build_solid

FIXTURE = Path(__file__).parent / "fixtures" / "thin.stl"


def _count(shape, typ):
    exp, n = TopExp_Explorer(shape, typ), 0
    while exp.More():
        n += 1
        exp.Next()
    return n


def _consolidated():
    mesh = load_mesh(FIXTURE)
    labels = segment(mesh)
    return mesh, labels, consolidate(mesh, labels, fit_primitives(mesh, labels))


def test_opposite_faces_not_merged():
    _, _, merged = _consolidated()
    planes = [p for p in merged if isinstance(p, Plane)]
    assert len(planes) == 6  # not 5 -- the two Z faces stay distinct


def test_thin_builds_to_correct_volume():
    mesh, labels, merged = _consolidated()
    solid = build_solid(mesh, labels, merged)
    assert _count(solid, TopAbs_SOLID) == 1
    assert _count(solid, TopAbs_FACE) == 6
    assert BRepCheck_Analyzer(solid).IsValid()
    props = GProp_GProps()
    brepgprop.VolumeProperties(solid, props)
    assert abs(abs(props.Mass()) - 3780.0) < 5.0
