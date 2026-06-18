"""Push the two rebuilt parts (separate STEP solids) to the ocp_vscode viewer, side by side.

Run after `python -m ocp_vscode --port 3939` is up:
  PYTHONUTF8=1 python spike/view_parts.py
"""
import os
from ocp_vscode import show, set_port
from build123d import import_step, Pos

HERE = os.path.dirname(os.path.abspath(__file__))
set_port(3939)

bezel = import_step(os.path.join(HERE, "outputs_bezel", "assembly.step"))
flange = import_step(os.path.join(HERE, "outputs_flange", "assembly.step"))

# side by side: flange at origin, bezel offset +X so both parts are clearly separate
try:
    show(flange, Pos(190, 0, 0) * bezel,
         names=["flange_rebuild", "bezel_rebuild"],
         colors=["slategray", "steelblue"])
except TypeError:
    show(flange, Pos(190, 0, 0) * bezel, names=["flange_rebuild", "bezel_rebuild"])
print("pushed rebuilt parts: flange_rebuild, bezel_rebuild")
