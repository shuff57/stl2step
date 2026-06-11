"""Stage 6 -- export: BREP solid -> STEP, and survive a round-trip read."""
from pathlib import Path

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_FACE, TopAbs_SOLID

from stl2step.io_mesh import load_mesh
from stl2step.segment import segment
from stl2step.fit import fit_primitives
from stl2step.build import build_solid
from stl2step.export import write_step

FIXTURE = Path(__file__).parent / "fixtures" / "plate.stl"


def _count(shape, typ):
    exp, n = TopExp_Explorer(shape, typ), 0
    while exp.More():
        n += 1
        exp.Next()
    return n


def test_step_roundtrip_preserves_solid_and_faces(tmp_path):
    mesh = load_mesh(FIXTURE)
    labels = segment(mesh)
    solid = build_solid(mesh, labels, fit_primitives(mesh, labels))

    out = tmp_path / "plate.step"
    write_step(solid, out)
    assert out.exists() and out.stat().st_size > 0

    reader = STEPControl_Reader()
    assert reader.ReadFile(str(out)) == IFSelect_RetDone
    reader.TransferRoots()
    shape = reader.OneShape()

    assert _count(shape, TopAbs_SOLID) == 1
    assert _count(shape, TopAbs_FACE) == 8
