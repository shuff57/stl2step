"""Generate ground-truth test parts.

We build the BREP ourselves with OpenCASCADE, so the correct answer is known
exactly. The plate is a rectangular block with two through-holes:

    6 planar faces + 2 cylindrical faces = 8 faces, 1 closed solid.

Outputs (next to this file, in fixtures/):
    plate.stl          -- meshed input for the converter
    plate_truth.step   -- original BREP, kept for diffing
    plate_truth.json   -- machine-readable ground truth for tests
"""
from __future__ import annotations

import json
from pathlib import Path

from OCC.Core.gp import gp_Pnt, gp_Dir, gp_Ax2, gp_Vec
from OCC.Core.BRepPrimAPI import (
    BRepPrimAPI_MakeBox,
    BRepPrimAPI_MakeCylinder,
    BRepPrimAPI_MakeCone,
    BRepPrimAPI_MakeSphere,
    BRepPrimAPI_MakeTorus,
)
from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCC.Core.BRepMesh import BRepMesh_IncrementalMesh
from OCC.Core.StlAPI import StlAPI_Writer
from OCC.Core.STEPControl import STEPControl_Writer, STEPControl_AsIs

FIXTURES = Path(__file__).parent / "fixtures"

# Plate dimensions (mm) and hole geometry -- this IS the ground truth.
LX, LY, LZ = 40.0, 30.0, 10.0
HOLE_R = 4.0
HOLES = [(10.0, 15.0), (30.0, 15.0)]  # (x, y) centers, axes along +Z


def build_plate():
    solid = BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), LX, LY, LZ).Shape()
    for cx, cy in HOLES:
        axis = gp_Ax2(gp_Pnt(cx, cy, -1.0), gp_Dir(0, 0, 1))
        # over-tall cylinder so the cut is a clean through-hole
        cyl = BRepPrimAPI_MakeCylinder(axis, HOLE_R, LZ + 2.0).Shape()
        solid = BRepAlgoAPI_Cut(solid, cyl).Shape()
    return solid


# Stepped block (non-convex / prismatic): a big base with a smaller box on top.
# This is the part the single-cell build cannot handle -- the solid is the UNION
# of several MakerVolume cells, not one. Ground truth: 8 planar faces, 0
# cylinders, volume = 40*30*10 + 20*30*10 = 18000.
def build_stepped():
    base = BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), 40.0, 30.0, 10.0).Shape()
    upper = BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 10.0), 20.0, 30.0, 10.0).Shape()
    return BRepAlgoAPI_Fuse(base, upper).Shape()


# Thin slab: the two large faces are closer together (0.6mm) than the merge
# offset tolerance, so a sign-ambiguous plane normal would wrongly fuse them
# into one face. Ground truth: 6 planes, volume 90*70*0.6 = 3780.
def build_thin():
    return BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), 90.0, 70.0, 0.6).Shape()


# Frustum (truncated cone): conical side + top + bottom plane.
# R=20, r=10, h=30 -> half-angle atan((20-10)/30)=18.43deg,
# volume = pi*h*(R^2+R*r+r^2)/3 = pi*7000 = 21991.1.
def build_frustum():
    axis = gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1))
    return BRepPrimAPI_MakeCone(axis, 20.0, 10.0, 30.0).Shape()


# Ball: a single spherical face. r=15 -> volume 4/3*pi*r^3 = 14137.17.
def build_ball():
    return BRepPrimAPI_MakeSphere(gp_Pnt(0, 0, 0), 15.0).Shape()


# Donut: a single toroidal face. major R=30, minor r=8 ->
# volume = 2*pi^2*R*r^2 = 37899.3.
def build_torus():
    axis = gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1))
    return BRepPrimAPI_MakeTorus(axis, 30.0, 8.0).Shape()


# Engraved box: a clean 50x50x20 box with a shallow recessed slot ("engraving")
# cut into the top face. Engraving removal must reconstruct the CLEAN box:
# 6 faces, volume 50*50*20 = 50000. The recess detail (pocket bottom + walls)
# borders only the top face, so it is identified as engraving and dropped.
def build_engraved():
    base = BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), 50.0, 50.0, 20.0).Shape()
    # engraved slot in the top face, deep enough to be its own surface
    slot = BRepPrimAPI_MakeBox(gp_Pnt(12.0, 23.0, 18.5), 26.0, 4.0, 2.0).Shape()
    return BRepAlgoAPI_Cut(base, slot).Shape()


def write_stl(shape, path: Path, lin_deflection=0.05, ang_deflection=0.3):
    BRepMesh_IncrementalMesh(shape, lin_deflection, False, ang_deflection, True)
    writer = StlAPI_Writer()
    writer.SetASCIIMode(False)  # binary STL
    writer.Write(shape, str(path))


def write_step(shape, path: Path):
    w = STEPControl_Writer()
    w.Transfer(shape, STEPControl_AsIs)
    w.Write(str(path))


def write_truth(path: Path):
    truth = {
        "dims": {"lx": LX, "ly": LY, "lz": LZ},
        "hole_radius": HOLE_R,
        "holes": [{"x": x, "y": y, "axis": [0, 0, 1]} for x, y in HOLES],
        "expected_planes": 6,
        "expected_cylinders": 2,
        "expected_faces": 8,
        "expected_solid": True,
    }
    path.write_text(json.dumps(truth, indent=2))


def make_twisted(path):
    """A twisted prism: ruled, non-planar sides -> out of scope for reSHape.

    A 20x20x40 box is densely subdivided so the 60-degree twist along its
    height produces genuinely curved, non-prismatic side faces.  The oracle
    must flag this part as fail (surface deviation >> 5% of bbox diagonal).
    """
    import numpy as np
    import trimesh

    box = trimesh.creation.box(extents=(20, 20, 40))
    for _ in range(4):               # densify so the twist is genuinely curved
        box = box.subdivide()
    v = box.vertices.copy()
    z = v[:, 2]
    t = (z - z.min()) / (z.max() - z.min())     # 0..1 up the height
    ang = t * (np.pi / 3)                        # up to 60 deg twist
    c, s = np.cos(ang), np.sin(ang)
    x = v[:, 0] * c - v[:, 1] * s
    y = v[:, 0] * s + v[:, 1] * c
    v[:, 0], v[:, 1] = x, y
    trimesh.Trimesh(vertices=v, faces=box.faces).export(str(path))
    print(f"  wrote {path}")


def main():
    FIXTURES.mkdir(parents=True, exist_ok=True)

    plate = build_plate()
    write_stl(plate, FIXTURES / "plate.stl")
    write_step(plate, FIXTURES / "plate_truth.step")
    write_truth(FIXTURES / "plate_truth.json")

    stepped = build_stepped()
    write_stl(stepped, FIXTURES / "stepped.stl")
    write_step(stepped, FIXTURES / "stepped_truth.step")
    (FIXTURES / "stepped_truth.json").write_text(json.dumps({
        "expected_planes": 8,
        "expected_cylinders": 0,
        "expected_faces": 8,
        "expected_volume": 18000.0,
        "expected_solid": True,
    }, indent=2))

    thin = build_thin()
    write_stl(thin, FIXTURES / "thin.stl")
    (FIXTURES / "thin_truth.json").write_text(json.dumps({
        "expected_planes": 6,
        "expected_cylinders": 0,
        "expected_faces": 6,
        "expected_volume": 3780.0,
        "expected_solid": True,
    }, indent=2))

    frustum = build_frustum()
    write_stl(frustum, FIXTURES / "frustum.stl")
    write_step(frustum, FIXTURES / "frustum_truth.step")
    (FIXTURES / "frustum_truth.json").write_text(json.dumps({
        "expected_planes": 2,
        "expected_cones": 1,
        "expected_faces": 3,
        "expected_half_angle_deg": 18.4349,
        "expected_volume": 21991.1,
        "expected_solid": True,
    }, indent=2))

    ball = build_ball()
    write_stl(ball, FIXTURES / "ball.stl")
    write_step(ball, FIXTURES / "ball_truth.step")
    (FIXTURES / "ball_truth.json").write_text(json.dumps({
        "expected_spheres": 1,
        "expected_radius": 15.0,
        "expected_volume": 14137.17,
        "expected_solid": True,
    }, indent=2))

    torus = build_torus()
    write_stl(torus, FIXTURES / "torus.stl")
    write_step(torus, FIXTURES / "torus_truth.step")
    (FIXTURES / "torus_truth.json").write_text(json.dumps({
        "expected_tori": 1,
        "expected_major_radius": 30.0,
        "expected_minor_radius": 8.0,
        "expected_volume": 37899.3,
        "expected_solid": True,
    }, indent=2))

    engraved = build_engraved()
    write_stl(engraved, FIXTURES / "engraved.stl")
    (FIXTURES / "engraved_truth.json").write_text(json.dumps({
        "expected_faces_after_removal": 6,
        "expected_volume_after_removal": 50000.0,
        "note": "clean box once the recessed engraving is stripped",
    }, indent=2))

    make_twisted(FIXTURES / "twisted.stl")

    print(f"wrote fixtures to {FIXTURES}")


if __name__ == "__main__":
    main()
