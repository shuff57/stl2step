"""End-to-end: plate.stl -> plate.step, a watertight 8-face solid."""
from pathlib import Path

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_FACE, TopAbs_SOLID
from OCC.Core.BRepCheck import BRepCheck_Analyzer

from reshape.pipeline import convert

FIXTURE = Path(__file__).parent / "fixtures" / "plate.stl"


def _count(shape, typ):
    exp, n = TopExp_Explorer(shape, typ), 0
    while exp.More():
        n += 1
        exp.Next()
    return n


def test_convert_attaches_fidelity_report(tmp_path):
    from reshape.verify import FidelityReport
    out = tmp_path / "plate.step"
    summary = convert(FIXTURE, out)
    assert out.exists()
    rep = summary["fidelity"]
    assert isinstance(rep, FidelityReport)
    assert rep.verdict != "fail"


def test_convert_writes_valid_step(tmp_path):
    out = tmp_path / "plate.step"
    result = convert(FIXTURE, out)

    assert out.exists()
    # convert reports what it found
    assert result["planes"] == 6
    assert result["cylinders"] == 2
    assert result["faces"] == 8

    reader = STEPControl_Reader()
    assert reader.ReadFile(str(out)) == IFSelect_RetDone
    reader.TransferRoots()
    shape = reader.OneShape()
    assert _count(shape, TopAbs_SOLID) == 1
    assert _count(shape, TopAbs_FACE) == 8
    assert BRepCheck_Analyzer(shape).IsValid()
