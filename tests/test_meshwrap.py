"""Mesh-wrap fallback: a faithful tessellated BREP solid from a mesh."""
from pathlib import Path

from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_SOLID, TopAbs_FACE
from OCC.Core.BRepCheck import BRepCheck_Analyzer

from reshape.io_mesh import load_mesh
from reshape.meshwrap import mesh_to_solid
from reshape.verify import verify_fidelity

FIX = Path(__file__).parent / "fixtures"


def _count(shape, typ):
    exp, n = TopExp_Explorer(shape, typ), 0
    while exp.More():
        n += 1
        exp.Next()
    return n


def test_mesh_to_solid_is_faithful_valid_solid():
    mesh = load_mesh(FIX / "plate.stl")
    solid = mesh_to_solid(mesh)

    assert _count(solid, TopAbs_SOLID) == 1
    # one BREP face per mesh triangle (minus any defensively-skipped degenerates)
    assert _count(solid, TopAbs_FACE) >= len(mesh.faces) - 2
    assert BRepCheck_Analyzer(solid).IsValid()

    rep = verify_fidelity(mesh, solid, n=8000)
    assert rep.verdict != "fail", rep.summary()
    assert rep.max_dev < 0.01      # it *is* the mesh -> ~zero deviation
