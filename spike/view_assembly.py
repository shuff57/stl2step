"""Push the rebuilt twistlock assembly + the source mesh to the ocp_vscode viewer.
Rebuilt bezel + flange sit coaxial at the origin (= assembled); the source twistlock
mesh is offset +200mm in X for side-by-side comparison.

Run AFTER `python -m ocp_vscode --port 3939` is up:
  PYTHONUTF8=1 python spike/view_assembly.py
"""
import os
import numpy as np
import trimesh
from ocp_vscode import show, set_port
from build123d import import_step, Pos

HERE = os.path.dirname(os.path.abspath(__file__))
set_port(3939)

bezel = import_step(os.path.join(HERE, "outputs_bezel", "assembly.step"))
flange = import_step(os.path.join(HERE, "outputs_flange", "assembly.step"))

# source mesh -> build123d-friendly: center it, shift +200 in X for side-by-side
src = trimesh.load(os.path.join(HERE, "source_twistlock.stl"))
if isinstance(src, trimesh.Scene):
    src = src.dump(concatenate=True)
src.apply_translation(-src.centroid + np.array([200.0, 0.0, 0.0]))

objs = [bezel, flange, src]
names = ["bezel_rebuild", "flange_rebuild", "source_twistlock"]
try:
    show(*objs, names=names,
         colors=["steelblue", "slategray", "orange"],
         alphas=[1.0, 1.0, 0.6])
except TypeError:
    show(*objs, names=names)          # older ocp_vscode without colors/alphas kwargs
print("pushed:", names)
