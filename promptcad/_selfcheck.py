"""Self-check runner: freecadcmd _selfcheck.py  (out dir via PROMPTCAD_OUT env).
Imports pdlib exactly the way a generated macro does, builds the demo enclosure."""
import os, sys, traceback
import FreeCAD as App

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import pdlib
    out = os.environ.get("PROMPTCAD_OUT", os.path.dirname(os.path.abspath(__file__)))
    pdlib._demo(out)
except Exception:
    App.Console.PrintError("SELFCHECK EXC\n" + traceback.format_exc() + "\n")
