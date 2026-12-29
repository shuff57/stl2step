"""EXAMPLE generated macro (the shape of what Claude emits per prompt).

Prompt: "wall-mount enclosure that holds a 60x40mm board inside, M3 wall screws"
Resolved dims -> Params below. Run via the harness:
    python -m promptcad.build promptcad/example_mount.py --name pi_mount --out <dir>
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pdlib import (new_part, add_body, rect, circle, pad, pocket, fillet_all_vertical_edges,
                   top_face, measure_features, finish)

# ---- resolved dimensions (board 60x40, +wall clearance) -------------------
doc, P = new_part(
    "pi_mount",
    out_w=68, out_d=48, out_h=24,   # outer envelope
    wall=2.4, cav_h=20,             # shell wall + inner cavity depth
    fillet=3, screw_r=1.7)          # corner radius, M3 clearance ~3.4mm dia

body = add_body(doc)

# outer shell + rounded corners
outer = pad(body, rect(body, P, "out_w", "out_d"), P, "out_h")
fl = fillet_all_vertical_edges(outer, P, "fillet")

# cavity for the board (inset by one wall on each side)
cav = rect(body, P, "out_w", "out_d", name="Cavity", support=(fl, top_face(fl)))
cav.setExpression("Constraints.Cavity_w", f"{P.e('out_w')} - 2*{P.e('wall')}")
cav.setExpression("Constraints.Cavity_d", f"{P.e('out_d')} - 2*{P.e('wall')}")
doc.recompute()
pocket(body, cav, P, "cav_h")

# two wall-mount screw holes, through, at +-(out_w/2 - 8) along X
for i, sgn in enumerate((-1, 1)):
    cx = sgn * (P.v("out_w") / 2 - 8)
    hsk = circle(body, P, "screw_r", cx=cx, cy=0,
                 name=f"Screw{i}", support=(fl, top_face(fl)))
    hsk.setExpression(f"Constraints.Screw{i}_x", f"{sgn} * ({P.e('out_w')}/2 - 8)")
    doc.recompute()
    pocket(body, hsk, P, "cav_h", name=f"ScrewHole{i}", through=True)

# Check the hole pattern before writing any success report.
offset = P.v("out_w") / 2 - 8
holes = [(h["x"], h["y"]) for h in measure_features(body.Tip)
         if h["r"] == P.v("screw_r")]
if holes != [(-offset, 0), (offset, 0)]:
    raise RuntimeError(f"unexpected screw holes: {holes}")
finish(doc, "pi_mount", os.environ.get("PROMPTCAD_OUT", "."))
