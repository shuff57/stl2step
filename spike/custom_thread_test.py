"""Derisk a CUSTOM helix-swept thread (Phase-2 core primitive) before touching bezel.py.
Mimics bd_warehouse's robust loft-per-turn (Helix path + 11 profile sections/turn -> loft -> fuse
turns) BUT with a controlled SQUARE start (full crest from z0, no fade) so the thread bottom matches
the source where the wall step exposes it. Verifies OCCT validity + bbox. Run:
PYTHONUTF8=1 python -u spike/custom_thread_test.py"""
import math
from build123d import (BuildPart, BuildSketch, BuildLine, Plane, Polyline, Helix,
                       make_face, loft, add, Axis)

PITCH = 11.765
ROOT_EMBED = 65.0          # thread root radius (wall 65.5, embed 0.5)
CREST = 71.3
ROOT_W, CREST_W = 8.0, 1.5
HEIGHT = CREST - ROOT_EMBED                       # radial tooth height
Z0, Z1 = 17.5, 53.5                                # visible thread span (square ends here)


def thread_turn(z_lo, frac):
    """One (partial) turn lofted from 11 profile sections along a helix segment."""
    path = Helix(pitch=PITCH, height=frac * PITCH, radius=ROOT_EMBED, lefthand=True)
    with BuildPart() as tp:
        for i in range(11):
            u = i / 10
            with BuildSketch(Plane(path @ u, x_dir=(0, 0, 1), z_dir=path % u)):
                with BuildLine():            # -HEIGHT: profile extends radially OUTWARD for lefthand helix
                    Polyline((ROOT_W / 2, 0), (CREST_W / 2, -HEIGHT),
                             (-CREST_W / 2, -HEIGHT), (-ROOT_W / 2, 0), close=True)
                make_face()
        loft()
    s = tp.part.solids()[0]
    return s.translate((0, 0, z_lo))


span = Z1 - Z0
nturns_full = int(span // PITCH)
rem = span - nturns_full * PITCH
thread = None
z = Z0
for k in range(nturns_full):
    s = thread_turn(z, 1.0); thread = s if thread is None else thread.fuse(s); z += PITCH
if rem > 1e-6:
    s = thread_turn(z, rem / PITCH); thread = thread.fuse(s)

print(f"custom thread: valid={thread.is_valid} solids={len(thread.solids())} "
      f"faces={len(thread.faces())}")
bb = thread.bounding_box()
print(f"  bbox r~{max(abs(bb.min.X), abs(bb.max.X)):.2f}  Z[{bb.min.Z:.2f},{bb.max.Z:.2f}]"
      f"  vol={thread.volume:.0f}")
from build123d import export_step
import os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs_bezel")
export_step(thread, os.path.join(OUT, "custom_thread_test.step"))
print("wrote outputs_bezel/custom_thread_test.step")
