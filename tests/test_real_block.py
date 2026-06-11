"""Real-world regression: a heavily engraved (a+b)^3 math block.

This part has decorative text engraved over most of four faces, shattering the
base faces into sub-threshold slivers. Base-face recovery (protect the
outermost plane behind a recess) plus engraving removal must reconstruct the
clean rectangular block: a single valid solid, 6 planar faces, volume close to
50.8 * 50.8 * 25.4 = 65548.
"""
from pathlib import Path

from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_FACE, TopAbs_SOLID
from OCC.Core.BRepCheck import BRepCheck_Analyzer
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepGProp import brepgprop

from reshape.pipeline import convert

FIXTURE = Path(__file__).parent / "fixtures" / "engraved_block.stl"


def _count(shape, typ):
    exp, n = TopExp_Explorer(shape, typ), 0
    while exp.More():
        n += 1
        exp.Next()
    return n


def test_engraved_block_reconstructs_clean_box(tmp_path):
    out = tmp_path / "block.step"
    summary = convert(FIXTURE, out)

    assert summary["faces"] == 6
    assert summary["planes"] == 6

    from OCC.Core.STEPControl import STEPControl_Reader
    from OCC.Core.IFSelect import IFSelect_RetDone
    reader = STEPControl_Reader()
    assert reader.ReadFile(str(out)) == IFSelect_RetDone
    reader.TransferRoots()
    shape = reader.OneShape()

    assert _count(shape, TopAbs_SOLID) == 1
    assert _count(shape, TopAbs_FACE) == 6
    assert BRepCheck_Analyzer(shape).IsValid()

    props = GProp_GProps()
    brepgprop.VolumeProperties(shape, props)
    assert abs(abs(props.Mass()) - 65548.0) < 1000.0  # within ~1.5%
