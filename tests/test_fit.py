"""Stage 3 -- fitting: region -> typed analytic primitive.

Each region is classified and fit as a Plane or a Cylinder, then refined.
Against the known plate: 6 planes + 2 cylinders, hole radius 4.0, hole axes
along +Z, plane normals axis-aligned.
"""
from pathlib import Path

import numpy as np

from stl2step.io_mesh import load_mesh
from stl2step.segment import segment
from stl2step.fit import fit_primitives, Plane, Cylinder

FIXTURE = Path(__file__).parent / "fixtures" / "plate.stl"


def _fit():
    mesh = load_mesh(FIXTURE)
    labels = segment(mesh, feature_angle_deg=25.0)
    return fit_primitives(mesh, labels)


def test_one_primitive_per_region():
    prims = _fit()
    assert len(prims) == 8


def test_six_planes_two_cylinders():
    prims = _fit()
    assert sum(isinstance(p, Plane) for p in prims) == 6
    assert sum(isinstance(p, Cylinder) for p in prims) == 2


def test_cylinder_radius_matches_known_hole():
    prims = _fit()
    cyls = [p for p in prims if isinstance(p, Cylinder)]
    for c in cyls:
        assert abs(c.radius - 4.0) < 1e-2


def test_cylinder_axis_is_z():
    prims = _fit()
    cyls = [p for p in prims if isinstance(p, Cylinder)]
    for c in cyls:
        axis = c.axis_dir / np.linalg.norm(c.axis_dir)
        assert abs(abs(axis @ np.array([0, 0, 1.0])) - 1.0) < 1e-3


def test_plane_normals_are_axis_aligned():
    prims = _fit()
    planes = [p for p in prims if isinstance(p, Plane)]
    axes = np.eye(3)
    for p in planes:
        n = p.normal / np.linalg.norm(p.normal)
        # close to one of +/- X, Y, Z
        assert np.max(np.abs(axes @ n)) > 0.999
