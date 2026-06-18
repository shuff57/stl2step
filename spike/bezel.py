"""Bezel (twistlock part 1) — PARAMETRIC build123d, run through the cad-khana flow.
Body = primitive stack (rim cone + thread wall + lip), bore subtracted. Thread = bd_warehouse
helical Thread (a 4-solid compound). KEY: fuse via the .fuse() METHOD (the `+` operator / in-
context Mode.ADD silently drops a multi-solid compound), then .intersect() a clip cylinder to
trim the thread overshoot to z0..56.9.

Measured (source_bezel.stl): flared rim r71.5->73.5 z0..17, thin thread wall (valley r65.5)
z17..53, lip to z56.9, bore r64. Thread crest r71.5 root r65.5 pitch 11.8 LEFT-hand z19..53.
"""
from build123d import (
    Axis, BuildLine, BuildPart, BuildSketch, Helix, Keep, Mode, Plane, Polyline, Pos,
    Rotation, extrude, fillet, loft, make_face, revolve, split, export_step, export_stl,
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

BORE, ROOT, CREST = 64.0, 65.5, 71.3       # crest 71.3 = source measured (was 71.5, ran +0.25 high)
PITCH = float(os.environ.get("BEZEL_PITCH", "11.75"))     # source crest spacing 11.746 (was 11.8 -> drift)
H = 56.9
# --- BODY MERIDIAN, revolved 360deg about Z (the body is a TURNED part, not a primitive stack) ---
# Measured from source_bezel.stl (outer p90 / wall root / bore p50 per z): rim cone r71.5@z0 ->
# r73.6@z12.5 (slope .168), then a FLAT shoulder r73.6 to z16, step in to the thread wall (root
# r65.5), wall straight to the top z56.9 (NO separate lip — the r66 'lip' was a phantom; the source
# wall runs to the top and the r66 at z53-56 is just thread runout). Bore r64, opening (lead-in) to
# r67 at the base. Thread + tabs are added on top of this body.
RIM_R0, RIM_R1, RIM_Z1, SHLD_Z = 71.5, 73.5, 12.0, 17.0   # off-lug: cone 71.5->73.5 z0-12, flat to z17
WALL_R, STEP_Z = ROOT, 17.5                                # step to thread wall
BORE_LEADIN_R, BORE_LEADIN_Z = 68.0, 17.0                  # bore lead-in r68@z0 -> r64@z17 (tuned)
MERIDIAN = [(RIM_R0, 0.0), (RIM_R1, RIM_Z1), (RIM_R1, SHLD_Z), (WALL_R, STEP_Z),
            (WALL_R, H), (BORE, H), (BORE, BORE_LEADIN_Z), (BORE_LEADIN_R, 0.0)]
# Thread full-crest span. Source thread runs full crest ~z18..51 then runs out to the lip; the
# bd_warehouse fade eats ~0.7 pitch at each end, so to keep full crest over z18..51 we extend the
# rib span beyond it and let the fades fall in the buried rim (bottom) / runout (top). Env-tunable.
# NB on the thread-bottom residual (~2mm @ z18): it's the SHOULDER->WALL transition, not the fade —
# "raw" bottom fills z18 but exposes a worse 3mm miss at the z16.8 transition (coverage 99.8->98.3).
# And do NOT lower Z0_RIB to chase it: translating the thread rotates the helix (~92deg/3mm) and
# breaks the thread-vs-tab clocking. The fix lives in MERIDIAN (the shoulder/wall step), not here.
Z0_RIB = float(os.environ.get("BEZEL_Z0_RIB", "14.0"))      # extended span: fades fall in the buried
Z1_RIB = float(os.environ.get("BEZEL_Z1_RIB", "58.0"))      # rim (bottom) + lip runout (top) so full
#                                                             crest covers the source's z18..51 run.
END_FIN = os.environ.get("BEZEL_END_FIN", "fade")          # fade|raw|square (per end, comma-split ok)
# Bayonet twist-lock TABS: 4 @ 0/90/180/270 deg. Measured from source_bezel.stl (bore-axis
# centered): each tab is a TRIANGULAR RAMP (not a rounded bump) — the radial protrusion ramps up
# from z~3.5 (rim) to a peak r~74.6 at z~6, then back down to z~8, and is flat-topped ~8deg wide
# tangentially. Modeled as a TRIANGULAR PRISM: a triangle in the (radial, z) plane (inner edge
# buried, apex at the peak) extruded tangentially. Apex z is asymmetric (gentle rise, steeper fall).
TAB_PEAK_R = float(os.environ.get("BEZEL_TAB_PEAK_R", "74.7"))   # apex (SHARP, no fillet inset); ~74.7 slice
#   (source 0/90 tabs read 74.8, 180/270 read 74.2 -> eccentric; OD=149.07 is the AVERAGE diameter, so a
#    uniform tab can't match both the tall-tab apex AND OD. 74.8 = highest apex that keeps OD within 0.4.)
TAB_Z0     = float(os.environ.get("BEZEL_TAB_Z0",     "3.3"))    # ramp start (kink lands ~z3.5 after embed)
TAB_ZAPEX  = float(os.environ.get("BEZEL_TAB_ZAPEX",  "6.0"))    # apex z
TAB_Z1     = float(os.environ.get("BEZEL_TAB_Z1",     "8.0"))    # ramp end z (tab rejoins rim here)
TAB_EMBED  = float(os.environ.get("BEZEL_TAB_EMBED",  "0.15"))   # base corners just INSIDE rim (sharp kink)
# Thread start-phase RELATIVE TO the tabs. The tabs are fixed at 0/90/180/270; the helix start
# angle is a real measured DOF the rigid parity gate can't recover (rotating the whole part moves
# both tabs and thread together). MEASURED ~26deg: the source thread starts 26deg off the tabs, so
# with this set, tabs AND thread align at the SAME orientation (gate phase -> ~0, tabs were 21deg
# off at THREAD_PHASE=0). Override with env BEZEL_THREAD_PHASE.
THREAD_PHASE = float(os.environ.get("BEZEL_THREAD_PHASE", "26"))

with BuildPart() as bodyB:
    with BuildSketch(Plane.XZ):                 # meridian in the (X=r, Z=z) plane, revolved about Z
        with BuildLine():
            Polyline(*MERIDIAN, close=True)
        make_face()
    revolve(axis=Axis.Z)
body = bodyB.part.solids()[0]        # single Solid (so .fuse returns a Shape, not a ShapeList)
stage(body, "stage1_body.step")                                               # STAGE 1: body only

# THREAD — tooth MEASURED from the unwrapped source (measure_tooth.py): near-symmetric trapezoid,
# root width ~8.0 (valley ~3.8), crest flat ~1.5. Root embedded 0.5mm inside the wall (r65.0) so the
# visible valley is the wall (r65.5) with NO coincident cylindrical face (memory: never boolean on a
# coincident face). Two builders via BEZEL_CUSTOM_THREAD (default 1):
#   1 = CUSTOM helix-swept thread: loft 11 profile sections/turn along a left-hand Helix, fuse turns,
#       clip the top overhang. Gives a SQUARE START -> full crest immediately at z17.5 where the wall
#       step exposes it, matching the source (the bd_warehouse fade left the crest ~69.5 at z18 = the
#       lone ~2mm residual). This is also Phase-2's reusable helix-sweep primitive.
#   0 = bd_warehouse Thread (fade ends) — the prior baseline, kept for A/B.
APEX_W = float(os.environ.get("BEZEL_APEX_W", "1.5"))      # crest (outer) tooth width, axial
ROOT_W = float(os.environ.get("BEZEL_ROOT_W", "8.0"))      # root (inner) tooth width, axial
T_ROOT = ROOT - 0.5                                        # thread root radius (embed 0.5 in wall)
T_HEIGHT = CREST - T_ROOT                                  # radial tooth height
T_Z0 = float(os.environ.get("BEZEL_THREAD_Z0", "17.5"))   # full crest from here (wall step exposes it)
T_Z1 = float(os.environ.get("BEZEL_THREAD_Z1", "53.0"))   # helix top (source runs out ~z53)
T_CLIP = float(os.environ.get("BEZEL_THREAD_CLIP", "54.0"))  # clip the profile overhang above the runout

if os.environ.get("BEZEL_CUSTOM_THREAD", "0") == "1":
    # DERISKED Phase-2 primitive (default OFF — bd_warehouse baseline is the better COMPLETE part:
    # 99.8% cover / max 3.67mm vs this custom thread's 98.9% / 6.14mm). It DOES fix the bottom (full
    # crest from z17.5, no fade-in) but the top FADE tail still spikes ~6mm and needs more shaping;
    # the z16.84 shoulder transition is a separate body-meridian detail. Both belong in Phase 2.
    # NB: the custom helix needs THREAD_PHASE=116 (not bd_warehouse's 26) to clock to the tabs.
    # Per-TURN loft (each a full 360deg loop -> all connect at angle 0, no gaps; a single multi-turn
    # loft self-intersects). Square BOTTOM = full crest from z17.5 immediately (fixes the fade's ~2mm
    # bottom residual). The TOP fade lives in the TAIL of the LAST turn: height tapers 1->~0 over its
    # final (1-FADE_U) fraction, matching the source's gradual runout while keeping the loop a full turn.
    FADE_U = float(os.environ.get("BEZEL_THREAD_FADEU", "0.82"))   # full crest until this u of last turn
    def _turn(z_lo, taper=False):                          # one full 360deg turn: 13 sections -> loft
        path = Helix(pitch=PITCH, height=PITCH, radius=T_ROOT, lefthand=True)
        with BuildPart() as tp:
            for i in range(13):
                u = i / 12
                h = T_HEIGHT if not (taper and u > FADE_U) else \
                    T_HEIGHT * max(0.04, 1 - (u - FADE_U) / (1 - FADE_U))
                with BuildSketch(Plane(path @ u, x_dir=(0, 0, 1), z_dir=path % u)):
                    with BuildLine():                     # -h: extend radially OUTWARD (lefthand)
                        Polyline((ROOT_W/2, 0), (APEX_W/2, -h), (-APEX_W/2, -h),
                                 (-ROOT_W/2, 0), close=True)
                    make_face()
            loft()
        return tp.part.solids()[0].translate((0, 0, z_lo))
    nturns = max(1, round((T_Z1 - T_Z0) / PITCH))
    thr = None; z = T_Z0
    for k in range(nturns):
        s = _turn(z, taper=(k == nturns - 1)); thr = s if thr is None else thr.fuse(s); z += PITCH
    part = body.fuse(Rotation(0, 0, THREAD_PHASE) * thr)
else:
    _fins = END_FIN.split(",") if "," in END_FIN else (END_FIN, END_FIN)
    thread = Pos(0, 0, Z0_RIB) * Rotation(0, 0, THREAD_PHASE) * \
             Thread(apex_radius=CREST, apex_width=APEX_W, root_radius=T_ROOT,
                    root_width=ROOT_W, pitch=PITCH, length=Z1_RIB - Z0_RIB,
                    hand="left", end_finishes=tuple(_fins))
    part = body
    for s in thread.solids():
        part = part.fuse(s)
stage(part, "stage2_thread.step")                                             # STAGE 2: body + thread

# 4 bayonet tabs @ 0/90/180/270 deg. The source tab (measure: overlay_tab.py) is a TRIANGULAR
# RAMP in z: it LEAVES the rim cone at z3.5, spikes to a peak r74.7 @ z6, then REJOINS the rim at
# z8 — so the protrusion spans the full z3.5..8. CRITICAL: the triangle's base corners must sit ON
# the rim cone (embedded TAB_EMBED inside) at z0/z1, NOT at a deep fixed radius — a buried base
# pinches the protrusion to z4.7..6.9 (too narrow, the old bug). Revolve through a small arc for the
# cylinder-following mesa (kills the flat-chord "fin"). Edges are SHARP (source tab edges are crisp,
# not rounded) -> TAB_FILLET=0 skips the fillet entirely; set >0 only if a molded edge-break is wanted.
TAB_ARC    = float(os.environ.get("BEZEL_TAB_ARC",    "7.0"))   # tangential mesa width (deg), source ~7
TAB_FILLET = float(os.environ.get("BEZEL_TAB_FILLET", "0.0"))   # 0 = SHARP edges (source tabs are crisp)
rim_r = lambda zz: RIM_R0 + (RIM_R1 - RIM_R0) / RIM_Z1 * zz     # rim cone radius at height zz
with BuildSketch(Plane.XZ) as tabsk:
    with BuildLine():
        Polyline((rim_r(TAB_Z0) - TAB_EMBED, TAB_Z0), (TAB_PEAK_R, TAB_ZAPEX),
                 (rim_r(TAB_Z1) - TAB_EMBED, TAB_Z1), close=True)
    make_face()
tabwedge = revolve(tabsk.sketch, axis=Axis.Z, revolution_arc=TAB_ARC)
if TAB_FILLET > 0:
    tabwedge = fillet(tabwedge.edges(), radius=TAB_FILLET)      # light break only
tabwedge = Rotation(0, 0, -TAB_ARC / 2) * tabwedge
for k in range(4):
    part = part.fuse(Rotation(0, 0, k * 90) * tabwedge)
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
# Export FIRST (these are the deliverable) so an advisory-step failure can't eat them.
export_stl(part, os.path.join(OUT, "bezel.stl"))
export_step(part, os.path.join(OUT, "bezel.step"))
print("[bezel] wrote outputs_bezel/bezel.stl/.step")
# Printability is ADVISORY and currently CRASHES OCCT natively on this geometry (a C++ segfault,
# not a Python exception -> try/except can't catch it, the process dies exit!=0 AFTER the exports).
# So it's opt-in: set BEZEL_PRINTABILITY=1 to run it. Default off keeps `khana build` exit 0.
if os.environ.get("BEZEL_PRINTABILITY") == "1":
    diag = printability_inspect(part, method=FDM(wall_min_mm=0.4), out="outputs_bezel", name="bezel")
    print(f"[khana] printability status={getattr(diag, 'status', diag)}")
