"""Flange (twistlock part 3) — PARAMETRIC build123d, run through the cad-khana flow.
Measured from source_flange.stl: square 158.98 x 158.99 x 8.68, R20 corner fillets,
central bore r72 with a groove to r74.5 in the upper half, 4x r2.54 corner holes at
(+-66,+-66) with an r5.14 counterbore from the top.
"""
from build123d import (
    Align, Axis, BuildLine, BuildPart, BuildSketch, Box, Cylinder, Locations, Plane, Polyline,
    Pos, Mode, Rotation, fillet, make_face, revolve, export_step, export_stl,
)
from cad_khana.mechanism.assembly import Assembly
from cad_khana.mechanism.check import check
from cad_khana.printability.inspect import inspect as printability_inspect
from cad_khana.printability.methods import FDM
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs_flange")  # abs: khana cwd != script dir
os.makedirs(OUT, exist_ok=True)
def stage(p, fname): export_step(p, os.path.join(OUT, fname))

L, W, T, CORNER_R = 158.98, 158.99, 8.68, 20.0
# Bore + groove = a REVOLVED inner profile (the groove is a tapered V-channel, NOT a rectangular
# band — measured: bore r72 below, walls ramp ~45deg out to a peak r74.5 @ z6.2 (base frame), then
# back in to r73 above). Profile in the box-centered (origin) frame: z_origin = z_base - T/2.
BORE, GROOVE_R, BORE_TOP = 72.0, 74.7, 73.0       # groove peak r74.7 (section-measured)
ZB = T / 2 + 1.0                                        # cutter overshoots top+bottom (clean cut)
GZL, GZP, GZU = 3.9 - T / 2, 6.2 - T / 2, 7.8 - T / 2   # groove lower / peak / upper, origin frame
# closed (r,z) profile of the bore+groove negative volume (axis -> bore -> V-groove -> top bore -> axis)
BORE_PROFILE = [(0, -ZB), (BORE, -ZB), (BORE, GZL), (GROOVE_R, GZP), (BORE_TOP, GZU),
                (BORE_TOP, ZB), (0, ZB)]
HOLE_R, CB_R, CB_DEPTH, HX, HY = 2.54, 5.14, 1.7, 66.0, 66.0
# Bayonet RECEIVING NOTCHES: 4 @ 0/90/180/270 deg, cut the bore (r72) out to r75 over the full
# thickness (measured: 4-fold bore deviations at these angles). The bezel lugs pass straight
# through these slots, then a quarter-turn seats them in the Ø149 groove channel.
NOTCH_R_IN, NOTCH_R_OUT, NOTCH_W = 70.0, 75.0, 15.0

with BuildPart() as flange:
    Box(L, W, T)                                          # centered at origin
    fillet(flange.edges().filter_by(Axis.Z), CORNER_R)   # round the 4 vertical corners (R20)
    stage(flange.part, "stage1_plate.step")                         # STAGE 1: filleted plate
    with BuildSketch(Plane.XZ):                          # bore + V-groove as a revolved inner profile
        with BuildLine():
            Polyline(*BORE_PROFILE, close=True)
        make_face()
    revolve(axis=Axis.Z, mode=Mode.SUBTRACT)             # cut the bore+groove in one shot
    stage(flange.part, "stage2_bore_groove.step")                   # STAGE 2: + bore/groove
    for sx in (-1, 1):
        for sy in (-1, 1):
            with Locations(Pos(sx * HX, sy * HY, 0)):
                Cylinder(HOLE_R, T + 2, mode=Mode.SUBTRACT)             # through hole
            with Locations(Pos(sx * HX, sy * HY, T / 2 - CB_DEPTH / 2)):
                Cylinder(CB_R, CB_DEPTH, mode=Mode.SUBTRACT)           # top counterbore
    stage(flange.part, "stage3_holes.step")                         # STAGE 3: + corner holes

part = flange.part
# 4 bayonet receiving notches at 0/90/180/270 deg (radial slots cut bore -> groove, full height)
for k in range(4):
    notch = Rotation(0, 0, k * 90) * Pos((NOTCH_R_IN + NOTCH_R_OUT) / 2, 0, 0) * \
            Box(NOTCH_R_OUT - NOTCH_R_IN, NOTCH_W, T + 2)
    part = part.cut(notch)
stage(part, "stage4_final.step")                                    # STAGE 4: + notches (final)
print(f"[flange] is_valid={part.is_valid}  volume={part.volume:.0f}  faces={len(part.faces())}")

asm = Assembly().with_part("flange", part)
result = check(asm, out="outputs_flange")
print(f"[khana] check status={result.diagnostics.status}")
# Export FIRST (the deliverable); printability is advisory and SEGFAULTS OCCT natively (can't catch
# -> kills the process exit!=0 after the exports). Opt-in via FLANGE_PRINTABILITY=1. Build exits 0.
export_stl(part, os.path.join(OUT, "flange.stl"))
export_step(part, os.path.join(OUT, "flange.step"))
print("[flange] wrote outputs_flange/flange.stl/.step")
if os.environ.get("FLANGE_PRINTABILITY") == "1":
    diag = printability_inspect(part, method=FDM(wall_min_mm=1.0), out="outputs_flange", name="flange")
    print(f"[khana] printability status={getattr(diag, 'status', diag)}")
