"""Stage 7 -- verify: fidelity of the reconstructed STEP vs the input mesh."""
from pathlib import Path

import numpy as np
import trimesh
from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone

from reshape.verify import step_to_mesh

FIX = Path(__file__).parent / "fixtures"


def _read_step(path):
    r = STEPControl_Reader()
    assert r.ReadFile(str(path)) == IFSelect_RetDone
    r.TransferRoots()
    return r.OneShape()


def test_step_to_mesh_tessellates_solid():
    shape = _read_step(FIX / "plate_truth.step")
    m = step_to_mesh(shape)
    assert isinstance(m, trimesh.Trimesh)
    assert len(m.faces) > 0
    assert np.all(np.isfinite(m.bounds))
