"""reb_bedleg.py — parametric rebuild of 'bed leg.stl' -> STEP + STL.

Decomposition (measured from the scan, see bedleg_params.json):
  1. turned + REEDED body = ruled loft of 60-lobe wavy sections (crest on the meridian rs(z),
     valleys cut down by depth(z); gentle helix). A plain revolve loses the reeding texture.
  2. quarter CUT          = remove the {x>W, y>W} quadrant for z >= floor_z (flat wedge floor)
  3. two mounting BORES   = blind counterbored circular holes (Ø11.9 -> Ø9.9), one per radial wall

Parametric: meridian polyline + analytic flute modulation + analytic cut/bores. No freeform 3D
surface fits. Run:  PYTHONUTF8=1 python -u spike/reb_bedleg.py
"""
import os, json
import numpy as np
from build123d import (BuildPart, BuildSketch, BuildLine, Plane, Polyline,
                       make_face, loft, Box, Cylinder, Align, Pos, Rot, Axis, Vector,
                       export_step, export_stl)

HERE = os.path.dirname(os.path.abspath(__file__))
P = json.load(open(os.path.join(HERE, "bedleg_params.json")))
MER = np.array(P["meridian"])  # [[z, r], ...] base->top  (the CREST meridian)
FLOOR = P["floor_z"]           # wedge floor z
ZMAX = P["zmax"]
rs = lambda z: float(np.interp(z, MER[:, 0], MER[:, 1]))

# --- 1. REEDED BODY: 60-lobe helical flutes. crest sits on rs(z); valleys cut down by depth(z).
# The groove cross-section G(psi) is the EMPIRICAL profile extracted from the scan (asymmetric, sharp
# valley) — not a cosine. Helix phase phi(z)=PHI_A+PHI_B*z is the measured order-60 phase, so the reb
# reeds also CLOCK to the scan.
N = 60                                                 # flute count (measured)
# Reeding runs the whole turning: bulge (z<190) AND the upper neck (z~194..272, meanR~64). depth here
# = measured order-60 flute amplitude / 0.30 (the groove profile's order-60 content). Shoulder dips at z~194.
DZ = np.array([[5,.10],[20,.10],[40,.118],[60,.114],[80,.095],[96,.09],[110,.22],[117,.26],[124,.39],
               [138,.46],[152,.474],[166,.45],[180,.41],[187,.385],[190,.30],[194,.05],[200,.16],[212,.36],
               [224,.34],[242,.32],[254,.29],[266,.36],[272,.12],[ZMAX,0.0]])
depth = lambda z: float(np.interp(z, DZ[:, 0], DZ[:, 1]))
PHI_A, PHI_B = -31.4519, 0.28752                       # helix: order-60 phase (rad) = PHI_A + PHI_B*z
GT = np.array(json.load(open(os.path.join(HERE, "bedleg_groove.json"))))   # groove profile, crest@0..valley
GPSI = np.linspace(0, 2 * np.pi, len(GT), endpoint=False)
M = 720                                                # samples/section (12 per flute -> sharp valley)
th = np.linspace(0, 2 * np.pi, M, endpoint=False)
# Flutes clock with z (PHI_B), so a ruled loft chords across the spiraling crest BETWEEN stations and
# undercuts the valley. 4mm spacing across the whole reeded run (0..272) keeps the crest <~1.1deg off-station.
# Top rim (z272..top) needs ~1mm stations: the outer wall holds r78.3 to z~276 then rounds over — a
# 4mm gap there chord-cuts the rim ~1.7mm short. Dense rim stations let the loft follow that round.
levels = sorted(set([*range(0, 273, 4), 274, 275, 276, 277, 278, 279, ZMAX]))

sections = []
for z in levels:
    psi = (N * th - (PHI_A + PHI_B * z)) % (2 * np.pi)
    g = np.interp(psi, GPSI, GT, period=2 * np.pi)                  # 0 at crest -> 1 at valley
    r = rs(z) - depth(z) * g
    pts = list(zip((r * np.cos(th)).tolist(), (r * np.sin(th)).tolist()))
    with BuildSketch(Plane.XY.offset(z)) as s:
        with BuildLine():
            Polyline(*pts, close=True)
        make_face()
    sections.append(s.sketch)
with BuildPart() as leg:
    loft(sections, ruled=False)   # smooth (not ruled) -> no horizontal facet bands between stations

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
