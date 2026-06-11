"""Stage 7 -- verify: fidelity of the reconstructed STEP vs the input mesh."""
from pathlib import Path

import numpy as np
import trimesh
from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone

from reshape.verify import step_to_mesh, compare_meshes, FidelityReport, verify_fidelity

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


def test_identity_meshes_score_perfect():
    box = trimesh.creation.box(extents=(20, 10, 5))
    rep = compare_meshes(box, box, n=4000)
    assert isinstance(rep, FidelityReport)
    assert rep.verdict == "pass"
    assert rep.score > 0.95
    assert abs(rep.volume_ratio - 1.0) < 0.01
    assert rep.max_dev < 0.01      # ~0 deviation, normalized
    assert rep.watertight is True


def test_mismatched_meshes_fail():
    a = trimesh.creation.box(extents=(20, 20, 20))
    b = trimesh.creation.box(extents=(20, 20, 4))   # same footprint, 1/5 height
    rep = compare_meshes(a, b, n=4000)
    assert rep.verdict == "fail"
    assert rep.score < 0.5
    assert rep.messages   # explains why


def test_open_mesh_warns_not_fails():
    box = trimesh.creation.box(extents=(20, 10, 5))
    loose = box.copy()
    loose.unmerge_vertices()          # splits shared verts -> not watertight, same geometry
    assert loose.is_watertight is False
    rep = compare_meshes(box, loose, n=4000)
    assert rep.verdict == "warn"
    assert rep.watertight is False
    assert abs(rep.volume_ratio - 1.0) < 0.05   # volume still reported truthfully
    assert rep.max_dev < 0.01                    # geometry is identical
    assert any("closed solid" in m or "watertight" in m for m in rep.messages)


import warnings
import pytest
from reshape.verify import LowFidelityError, apply_fail_policy


def _fail_report():
    return FidelityReport("fail", 0.1, 0.4, 0.5, 0.2, 0.4, (1, 1, 1),
                          False, ["bad"])


def test_policy_raise_on_fail():
    with pytest.raises(LowFidelityError):
        apply_fail_policy(_fail_report(), on_fail="raise")


def test_policy_warn_on_fail():
    with pytest.warns(UserWarning):
        apply_fail_policy(_fail_report(), on_fail="warn")


def test_policy_pass_is_silent():
    ok = FidelityReport("pass", 1.0, 1.0, 1.0, 0.0, 0.0, (0, 0, 0), True, [])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        apply_fail_policy(ok, on_fail="raise")   # must NOT raise on a pass


from reshape.io_mesh import load_mesh
from reshape.segment import segment
from reshape.fit import fit_primitives
from reshape.build import build_solid


def test_verify_fidelity_passes_on_plate():
    mesh = load_mesh(FIX / "plate.stl")
    labels = segment(mesh)
    solid = build_solid(mesh, labels, fit_primitives(mesh, labels))
    rep = verify_fidelity(mesh, solid, n=8000)
    # Plate is in-scope; must not fail.  Expected verdict is "warn": the plate
    # reconstruction has a known ~18% volume over-estimate (Phase-4 defect)
    # that the oracle correctly flags as a warn, not a fail.
    assert rep.verdict != "fail", rep.summary()
    assert rep.verdict in ("pass", "warn")
