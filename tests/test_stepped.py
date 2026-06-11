"""Robustness: a non-convex stepped block.

The solid is the UNION of several MakerVolume cells, not a single cell. This is
the case the volume-matching single-cell selection gets wrong; the build must
instead keep every cell whose interior is inside the mesh and fuse them.

Ground truth: 8 planar faces, 0 cylinders, volume 18000.
"""
from pathlib import Path

from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_FACE, TopAbs_SOLID
from OCC.Core.BRepCheck import BRepCheck_Analyzer
from OCC.Core.BRepGProp import brepgprop
from OCC.Core.GProp import GProp_GProps

from stl2step.io_mesh import load_mesh
from stl2step.segment import segment
from stl2step.fit import fit_primitives, Plane, Cylinder
from stl2step.build import build_solid

FIXTURE = Path(__file__).parent / "fixtures" / "stepped.stl"


def _count(shape, typ):
    exp, n = TopExp_Explorer(shape, typ), 0
    while exp.More():
        n += 1
        exp.Next()
    return n


def _volume(shape):
    props = GProp_GProps()
    brepgprop.VolumeProperties(shape, props)
    return abs(props.Mass())


def _solid():
    mesh = load_mesh(FIXTURE)
    labels = segment(mesh)
    prims = fit_primitives(mesh, labels)
    return build_solid(mesh, labels, prims), prims


def test_stepped_fits_eight_planes():
    _, prims = _solid()
    assert sum(isinstance(p, Plane) for p in prims) == 8
    assert sum(isinstance(p, Cylinder) for p in prims) == 0


def test_stepped_is_single_valid_solid():
    solid, _ = _solid()
    assert _count(solid, TopAbs_SOLID) == 1
    assert BRepCheck_Analyzer(solid).IsValid()


def test_stepped_volume_matches_mesh():
    solid, _ = _solid()
    assert abs(_volume(solid) - 18000.0) < 1.0


def test_stepped_has_eight_faces():
    solid, _ = _solid()
    assert _count(solid, TopAbs_FACE) == 8
