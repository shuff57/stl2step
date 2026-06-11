"""Regression net: every in-scope fixture must reconstruct without a fail verdict."""
from pathlib import Path

import pytest

from reshape.io_mesh import load_mesh
from reshape.segment import segment
from reshape.fit import fit_primitives
from reshape.merge import consolidate
from reshape.engraving import strip_engraving
from reshape.build import build_solid
from reshape.verify import verify_fidelity

FIX = Path(__file__).parent / "fixtures"
INSCOPE = ["plate", "stepped", "frustum", "ball", "torus", "engraved_block"]


@pytest.mark.parametrize("name", INSCOPE)
def test_inscope_part_reconstructs_faithfully(name):
    mesh = load_mesh(FIX / f"{name}.stl")
    labels = segment(mesh)
    prims = fit_primitives(mesh, labels)
    merged, fs = consolidate(mesh, labels, prims, return_face_surface=True)
    merged = strip_engraving(mesh, merged, fs)
    solid = build_solid(mesh, labels, merged)
    rep = verify_fidelity(mesh, solid, n=8000)
    assert rep.verdict != "fail", f"{name}:\n{rep.summary()}"
