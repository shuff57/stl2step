"""Stage 4-5 -- build BREP: analytic faces -> sewn watertight solid.

Each region becomes a trimmed analytic face (true plane / true cylinder),
bounded by its mesh-region boundary loops. Because adjacent regions share the
exact same boundary mesh edges, the faces sew into a closed (watertight) solid.
"""
from pathlib import Path

from OCC.Core.TopoDS import TopoDS_Solid
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_FACE, TopAbs_SOLID, TopAbs_SHELL
from OCC.Core.BRepCheck import BRepCheck_Analyzer
from OCC.Core.ShapeAnalysis import ShapeAnalysis_Shell
from OCC.Core.TopoDS import topods

from stl2step.io_mesh import load_mesh
from stl2step.segment import segment
from stl2step.fit import fit_primitives
from stl2step.build import build_solid

FIXTURE = Path(__file__).parent / "fixtures" / "plate.stl"


def _solid():
    mesh = load_mesh(FIXTURE)
    labels = segment(mesh, feature_angle_deg=25.0)
    prims = fit_primitives(mesh, labels)
    return build_solid(mesh, labels, prims)


def _count(shape, typ):
    exp = TopExp_Explorer(shape, typ)
    n = 0
    while exp.More():
        n += 1
        exp.Next()
    return n


def test_result_is_a_single_solid():
    solid = _solid()
    assert _count(solid, TopAbs_SOLID) == 1


def test_solid_has_eight_faces():
    solid = _solid()
    assert _count(solid, TopAbs_FACE) == 8


def test_solid_is_valid():
    solid = _solid()
    assert BRepCheck_Analyzer(solid).IsValid()


def test_shell_has_no_free_boundary():
    # watertight: a closed shell has no free (single-face) edges
    solid = _solid()
    exp = TopExp_Explorer(solid, TopAbs_SHELL)
    assert exp.More()
    shell = topods.Shell(exp.Current())
    sa = ShapeAnalysis_Shell()
    sa.LoadShells(shell)
    sa.CheckOrientedShells(shell, True, False)
    assert not sa.HasFreeEdges()
