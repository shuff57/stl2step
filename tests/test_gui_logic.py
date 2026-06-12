"""The GUI's core action: convert a part and write the STEP beside the original."""
import shutil
from pathlib import Path

import trimesh
from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone

from reshape.gui import convert_beside_original, verdict_banner
from reshape.verify import FidelityReport

FIXTURE = Path(__file__).parent / "fixtures" / "plate.stl"


def test_verdict_banner_colors():
    for verdict, color in [("pass", "green"), ("warn", "orange"), ("fail", "red")]:
        rep = FidelityReport(verdict, 1.0, 1.0, 1.0, 0.0, 0.0, (0, 0, 0), True, [])
        text, col = verdict_banner(rep)
        assert verdict.upper() in text.upper()
        assert col == color


def test_render_comparison_writes_png(tmp_path):
    from reshape.render import render_comparison
    a = trimesh.creation.box(extents=(20, 10, 5))
    b = trimesh.creation.box(extents=(20, 10, 5))
    out_path = tmp_path / "comparison.png"
    render_comparison(a, b, out_path)
    assert out_path.exists()
    assert out_path.stat().st_size > 0


def test_writes_step_next_to_input(tmp_path):
    # simulate a user's local part sitting in some folder
    local = tmp_path / "my parts" / "widget.stl"
    local.parent.mkdir(parents=True)
    shutil.copy(FIXTURE, local)

    out_path, summary = convert_beside_original(local)

    # output lands in the SAME folder, same stem, .step extension
    assert out_path == local.with_suffix(".step")
    assert out_path.exists()
    assert out_path.parent == local.parent
    assert summary["faces"] == 8

    reader = STEPControl_Reader()
    assert reader.ReadFile(str(out_path)) == IFSelect_RetDone


def test_method_banner_mesh_fallback():
    from reshape.gui import method_banner
    text, color = method_banner("mesh-fallback")
    assert "fallback" in text.lower()
    assert color == "#1565c0"   # blue


def test_method_banner_analytic_is_none():
    from reshape.gui import method_banner
    assert method_banner("analytic") is None
