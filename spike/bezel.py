"""Bezel (twistlock part 1) — PARAMETRIC build123d, run through the cad-khana flow.
Body = primitive stack (rim cone + thread wall + lip), bore subtracted. Thread = bd_warehouse
helical Thread (a 4-solid compound). KEY: fuse via the .fuse() METHOD (the `+` operator / in-
context Mode.ADD silently drops a multi-solid compound), then .intersect() a clip cylinder to
trim the thread overshoot to z0..56.9.

Measured (source_bezel.stl): flared rim r71.5->73.5 z0..17, thin thread wall (valley r65.5)
z17..53, lip to z56.9, bore r64. Thread crest r71.5 root r65.5 pitch 11.8 LEFT-hand z19..53.
"""
from build123d import (
    Align, BuildPart, Box, Cone, Cylinder, Locations, Pos, Mode, Rotation,
    export_step, export_stl,
)
from bd_warehouse.thread import Thread
from cad_khana.mechanism.assembly import Assembly
from cad_khana.mechanism.check import check
from cad_khana.printability.inspect import inspect as printability_inspect
from cad_khana.printability.methods import FDM
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs_bezel")  # abs: khana cwd != script dir
os.makedirs(OUT, exist_ok=True)
def stage(p, fname): export_step(p, os.path.join(OUT, fname))

MIN = (Align.CENTER, Align.CENTER, Align.MIN)
BORE, ROOT, CREST, PITCH = 64.0, 65.5, 71.5, 11.8
H, RIM_Z, WALL_Z1 = 56.9, 17.0, 53.0
# Thread full-crest span. Source thread runs full crest ~z18..51 then runs out to the lip; the
# bd_warehouse fade eats ~0.7 pitch at each end, so to keep full crest over z18..51 we extend the
# rib span beyond it and let the fades fall in the buried rim (bottom) / runout (top). Env-tunable.
Z0_RIB = float(os.environ.get("BEZEL_Z0_RIB", "14.0"))      # extended span: fades fall in the buried
Z1_RIB = float(os.environ.get("BEZEL_Z1_RIB", "58.0"))      # rim (bottom) + lip runout (top) so full
#                                                             crest covers the source's z18..51 run.
END_FIN = os.environ.get("BEZEL_END_FIN", "fade")          # fade|raw|square (per end, comma-split ok)
# Bayonet twist-lock LUGS: 4 @ 0/90/180/270 deg, protrude from the wall to r74.5 over z3..11
# (measured from source_bezel.stl: 4-fold outer bumps reaching r~74.5 around z6-8). They pass
# through the flange bore notches and seat in the flange groove after a quarter turn.
LUG_R_IN, LUG_R_OUT, LUG_Z0, LUG_Z1, LUG_W = 68.0, 74.5, 3.0, 11.0, 15.0
# Thread start-phase RELATIVE TO the lugs. The lugs are fixed at 0/90/180/270; the helix start
# angle is the one DOF the rigid parity gate can't recover (rotating the whole part moves both
# lugs and thread together). Override per-build with env BEZEL_THREAD_PHASE to sweep it.
THREAD_PHASE = float(os.environ.get("BEZEL_THREAD_PHASE", "0"))
# Bore lead-in: the source bore is not a straight r64 hole — it tapers OPEN toward the bottom
# (inner wall r~67 at z0 -> r64 by z~16), a draft/lead-in. Without it the rim's inner wall is
# ~2-4mm too thick (the whole z0-17 residual). Modeled as a cone subtraction over z0..BORE_TAPER_Z.
BORE_BOT_R = float(os.environ.get("BEZEL_BORE_BOT_R", "68.0"))    # fit to source inner wall
BORE_TAPER_Z = float(os.environ.get("BEZEL_BORE_TAPER_Z", "17.0"))

with BuildPart() as bodyB:
    Cone(bottom_radius=71.5, top_radius=74.5, height=RIM_Z, align=MIN)        # flared rim z0..17 (max r74.5)
    with Locations(Pos(0, 0, RIM_Z)):
        Cylinder(ROOT, WALL_Z1 - RIM_Z, align=MIN)                           # thread wall z17..53
    with Locations(Pos(0, 0, WALL_Z1)):
        Cylinder(66.0, H - WALL_Z1, align=MIN)                               # lip z53..56.9
    Cylinder(BORE, H + 4, align=MIN, mode=Mode.SUBTRACT)                     # bore through (r64)
    Cone(bottom_radius=BORE_BOT_R, top_radius=BORE, height=BORE_TAPER_Z,     # tapered bore lead-in
         align=MIN, mode=Mode.SUBTRACT)                                      # opens to r67 at z0
body = bodyB.part
stage(body, "stage1_body.step")                                               # STAGE 1: body only

_fins = END_FIN.split(",") if "," in END_FIN else (END_FIN, END_FIN)
thread = Pos(0, 0, Z0_RIB) * Rotation(0, 0, THREAD_PHASE) * \
         Thread(apex_radius=CREST, apex_width=2.0, root_radius=ROOT,
                root_width=6.0, pitch=PITCH, length=Z1_RIB - Z0_RIB,
                hand="left", end_finishes=tuple(_fins))
part = body
for s in thread.solids():                                                     # fuse each thread sub-solid
    part = part.fuse(s)                                                       # (.fuse METHOD; `+`/intersect drop compounds)
stage(part, "stage2_thread.step")                                             # STAGE 2: body + thread

# 4 bayonet lugs at 0/90/180/270 deg (radial bosses, fused like the thread sub-solids)
for k in range(4):
    lug = Rotation(0, 0, k * 90) * Pos((LUG_R_IN + LUG_R_OUT) / 2, 0, (LUG_Z0 + LUG_Z1) / 2) * \
          Box(LUG_R_OUT - LUG_R_IN, LUG_W, LUG_Z1 - LUG_Z0)
    part = part.fuse(lug)
stage(part, "stage3_final.step")                                              # STAGE 3: + lugs (final)
# end_finishes="fade" keeps the rib inside z19..53 (height fades to root over 1/4 pitch), so
# there is NO overshoot to trim. The old `part.cut(Cylinder @ z=56.9)` is removed: its cut
# plane was COPLANAR with the lip top face, which made the boolean produce an invalid,
# non-watertight solid. Dropping it fixes validity AND adds the source's thread runout.
# ("square" was rejected: its 4th thread sub-solid fails to fuse -> disjoint ShapeList.)

bb = part.bounding_box()
print(f"[bezel] valid={part.is_valid} vol={part.volume:.0f} solids={len(part.solids())} "
      f"faces={len(part.faces())} rmax={bb.max.X:.1f} zmax={bb.max.Z:.1f}")

asm = Assembly().with_part("bezel", part)
result = check(asm, out="outputs_bezel")
print(f"[khana] check status={result.diagnostics.status}")
diag = printability_inspect(part, method=FDM(wall_min_mm=0.4), out="outputs_bezel", name="bezel")
print(f"[khana] printability status={getattr(diag, 'status', diag)}")
export_stl(part, os.path.join(OUT, "bezel.stl"))
export_step(part, os.path.join(OUT, "bezel.step"))
print("[bezel] wrote outputs_bezel/bezel.stl/.step")
