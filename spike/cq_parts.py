"""CQ-editor script: show the FULL build sequence of both twistlock parts, live.

The cqedit conda env has cadquery but NOT build123d, so this loads the per-stage STEP files
that bezel.py / flange.py export on every `khana build` (outputs_*/stageN_*.step). Each stage
appears as its own entry in CQ-editor's Objects panel, so the build sequence is visible:
  bezel:  body -> +thread -> +lugs (final)
  flange: plate -> +bore/groove -> +holes -> +notches (final)
flange stages are offset +190 X so they sit beside the bezel stages.

Open in CQ-editor and press Render (F5). Re-press after each `khana build` to regenerate live.
"""
import os
from cadquery import importers

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(part_dir, fname):
    p = os.path.join(HERE, part_dir, fname)
    return importers.importStep(p) if os.path.exists(p) else None


# (filename, label, color RGB, x-offset) — bezel column at x=0, flange column at x=+190
BEZEL_STAGES = [
    ("stage1_body.step",   "bezel_1_body",   (120, 130, 145)),
    ("stage2_thread.step", "bezel_2_thread", (90, 150, 210)),
    ("stage3_final.step",  "bezel_3_final",  (70, 180, 120)),
]
FLANGE_STAGES = [
    ("stage1_plate.step",       "flange_1_plate",       (120, 130, 145)),
    ("stage2_bore_groove.step", "flange_2_bore_groove", (150, 160, 175)),
    ("stage3_holes.step",       "flange_3_holes",       (90, 150, 210)),
    ("stage4_final.step",       "flange_4_final",       (70, 180, 120)),
]

for fname, label, color in BEZEL_STAGES:
    shp = _load("outputs_bezel", fname)
    if shp is not None:
        show_object(shp, name=label, options={"color": color, "alpha": 0.0})

for fname, label, color in FLANGE_STAGES:
    shp = _load("outputs_flange", fname)
    if shp is not None:
        show_object(shp.translate((190, 0, 0)), name=label,
                    options={"color": color, "alpha": 0.0})
