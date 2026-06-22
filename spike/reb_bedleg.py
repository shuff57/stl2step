"""reb_bedleg.py — parametric rebuild of 'bed leg.stl' -> STEP + STL.

Decomposition (measured from the scan, see bedleg_params.json):
  1. turned BODY  = revolve of the measured meridian rs(z) — a smooth surface of revolution
  2. quarter CUT  = remove the {x>W, y>W} quadrant for z >= floor_z, R3.17 fillets on the cut edges
  3. two mounting BORES = blind counterbored circular holes (Ø11.9 -> Ø9.9), one per radial wall

Parametric: meridian polyline revolve + analytic cut/bores. No freeform 3D surface fits.
Run:  PYTHONUTF8=1 python -u spike/reb_bedleg.py
"""
import os, json
import numpy as np
from build123d import (BuildPart, BuildSketch, BuildLine, Plane, Polyline,
                       make_face, revolve, Box, Cylinder, Align, Pos, Rot, Axis, Vector,
                       export_step, export_stl)

HERE = os.path.dirname(os.path.abspath(__file__))
P = json.load(open(os.path.join(HERE, "bedleg_params.json")))
MER = np.array(P["meridian"])  # [[z, r], ...] base->top  (the meridian)
FLOOR = P["floor_z"]           # wedge floor z
ZMAX = P["zmax"]

# --- 1. SMOOTH TURNED BODY = revolve the measured meridian (closed back along the axis) ---
prof = [(0.0, float(MER[0, 0]))] + [(float(r), float(z)) for z, r in MER] + [(0.0, float(MER[-1, 0]))]
with BuildPart() as leg:
    with BuildSketch(Plane.XZ) as sk:
        with BuildLine():
            Polyline(*prof, close=True)
        make_face()
    revolve(axis=Axis.Z)

# Cuts in ALGEBRA mode with absolute Pos(...) * Box(...) — unambiguous placement.
# The two radial walls are NOT through the axis: each is offset W past centre (corner at (W,W)).
MIN = (Align.MIN, Align.MIN, Align.MIN)
big = 300.0
W = -3.17                                                              # wall offset from axis (measured)
# Quadrant cut {x>W, y>W}, z>=floor, with R=|W| fillets on the inner vertical corner + the two floor
# edges (measured: all cut edges round at R3.17; the inner-corner arc centres exactly on the axis).
Hb = ZMAX - FLOOR + 20
wbox = Pos(W, W, FLOOR) * Box(big, big, Hb, align=MIN)
_ev = wbox.edges().filter_by(Axis.Z).sort_by_distance(Vector(W, W, FLOOR + Hb / 2))[0]   # inner vertical
_eb = wbox.edges().group_by(Axis.Z)[0].sort_by_distance(Vector(W, W, FLOOR))[:2]          # 2 floor edges
wedge = wbox.fillet(3.17, [_ev] + list(_eb))
# Mounting holes: blind COUNTERBORED bores (NOT slots) — Ø11.9 entry then Ø9.9, ~26mm deep,
# centred (55.25, z 234.95), drilled into each wall. Built as Z-cylinders rotated onto the bore axis;
# align=MIN so each runs 0..-len from its start face, overlapping the cut mouth by 1mm.
CC = (Align.CENTER, Align.CENTER, Align.MIN)
HZ, R_CB, R_HOLE, Y_STEP, Y_BOT = 234.95, 5.95, 4.95, -16.5, -29.6   # counterbore depth / hole bottom
# +X wall: axis along -Y (Rot X=90 sends local +Z -> -Y)
holeX_cb = Pos(55.25, 1.0, HZ) * Rot(X=90) * Cylinder(R_CB,   1.0 - Y_STEP, align=CC)
holeX_dr = Pos(55.25, Y_STEP, HZ) * Rot(X=90) * Cylinder(R_HOLE, Y_STEP - Y_BOT, align=CC)
# +Y wall: axis along -X (Rot Y=-90 sends local +Z -> -X)
holeY_cb = Pos(1.0, 55.25, HZ) * Rot(Y=-90) * Cylinder(R_CB,   1.0 - Y_STEP, align=CC)
holeY_dr = Pos(Y_STEP, 55.25, HZ) * Rot(Y=-90) * Cylinder(R_HOLE, Y_STEP - Y_BOT, align=CC)

solid = leg.part - wedge - holeX_cb - holeX_dr - holeY_cb - holeY_dr
print("volume mm^3:", round(solid.volume, 1), "| valid:", solid.is_valid)
export_step(solid, os.path.join(HERE, "bedleg_reb.step"))
export_stl(solid, os.path.join(HERE, "bedleg_reb.stl"))
print("wrote bedleg_reb.step / .stl")
