"""Stage 2 -- segmentation: triangles -> single-surface regions.

Region-grow across adjacency edges whose dihedral angle is below a feature
threshold. Sharp edges (real CAD edges) break regions apart; gentle facet steps
on a curved surface stay together. On the plate this must recover the 8 faces:
6 planar (top, bottom, 4 sides) + 2 cylindrical (the hole walls).
"""
from pathlib import Path

import numpy as np

from stl2step.io_mesh import load_mesh
from stl2step.segment import segment

FIXTURE = Path(__file__).parent / "fixtures" / "plate.stl"


def _labels():
    mesh = load_mesh(FIXTURE)
    return mesh, segment(mesh, feature_angle_deg=25.0)


def test_every_face_is_labeled():
    mesh, labels = _labels()
    assert labels.shape == (mesh.faces.shape[0],)
    assert labels.min() >= 0  # no unlabeled face
    # labels are dense 0..K-1
    assert set(np.unique(labels).tolist()) == set(range(labels.max() + 1))


def test_plate_has_eight_regions():
    _, labels = _labels()
    assert labels.max() + 1 == 8


def test_six_planar_two_curved_regions():
    mesh, labels = _labels()
    planar, curved = 0, 0
    for r in range(labels.max() + 1):
        normals = mesh.face_normals[labels == r]
        # max angular spread of normals within the region
        avg = normals.mean(axis=0)
        avg /= np.linalg.norm(avg)
        dots = np.clip(normals @ avg, -1, 1)
        spread_deg = np.degrees(np.arccos(dots)).max()
        if spread_deg < 5.0:
            planar += 1
        else:
            curved += 1
    assert planar == 6
    assert curved == 2
