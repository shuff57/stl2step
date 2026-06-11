"""The GUI's core action: convert a part and write the STEP beside the original."""
import shutil
from pathlib import Path

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone

from stl2step.gui import convert_beside_original

FIXTURE = Path(__file__).parent / "fixtures" / "plate.stl"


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
