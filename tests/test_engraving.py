"""Engraving removal: strip recessed detail embedded in a single face.

Engraving is a cluster of small surfaces bordering exactly one larger face. It
is removed, and the base face is extended to reconstruct the clean part. Real
features (through-holes border two faces, step ledges are large, fillets border
two faces) must NOT be removed.

The engraved box becomes a clean 6-face box, volume 50000.
"""
from pathlib import Path

import numpy as np
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_FACE, TopAbs_SOLID
from OCC.Core.BRepCheck import BRepCheck_Analyzer
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepGProp import brepgprop

from reshape.io_mesh import load_mesh
from reshape.segment import segment
from reshape.fit import fit_primitives, Plane
from reshape.merge import consolidate
from reshape.engraving import strip_engraving
from reshape.build import build_solid

FIXTURE = Path(__file__).parent / "fixtures" / "engraved.stl"


def _count(shape, typ):
    exp, n = TopExp_Explorer(shape, typ), 0
    while exp.More():
        n += 1
        exp.Next()
    return n


def _surfaces():
    mesh = load_mesh(FIXTURE)
    labels = segment(mesh)
    prims, face_surface = consolidate(
        mesh, labels, fit_primitives(mesh, labels), return_face_surface=True
    )
    return mesh, labels, prims, face_surface


def test_engraving_makes_extra_surfaces_before_removal():
    _, _, prims, _ = _surfaces()
    assert len(prims) > 6  # the recess adds detail surfaces


def test_strip_leaves_six_base_planes():
    mesh, _, prims, face_surface = _surfaces()
    kept = strip_engraving(mesh, prims, face_surface)
    assert len(kept) == 6
    assert all(isinstance(p, Plane) for p in kept)


def test_reconstructs_clean_box():
    mesh, labels, prims, face_surface = _surfaces()
    kept = strip_engraving(mesh, prims, face_surface)
    solid = build_solid(mesh, labels, kept)
    assert _count(solid, TopAbs_SOLID) == 1
    assert _count(solid, TopAbs_FACE) == 6
    assert BRepCheck_Analyzer(solid).IsValid()
    props = GProp_GProps()
    brepgprop.VolumeProperties(solid, props)
    assert abs(abs(props.Mass()) - 50000.0) < 50.0
