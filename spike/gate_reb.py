"""Per-feature gate for the AUTO-EMITTED reconstruction (outputs_reb/reb.stl) vs source_bezel.stl,
reusing parity_features' extractors. Proves the generalized pipeline emits a 1:1 part, not just a
valid one. Run: PYTHONUTF8=1 python -u spike/gate_reb.py"""
import os, sys, numpy as np
from parity_features import load_centered, feats, ROWS

HERE = os.path.dirname(os.path.abspath(__file__))
ref = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "source_bezel.stl")
src = feats(load_centered(ref))
reb = feats(load_centered(os.path.join(HERE, "outputs_reb", "reb.stl")))
print(f"reference: {os.path.basename(ref)}")
print(f"{'FEATURE':22} {'SOURCE':>9} {'REBUILD':>9} {'Δ':>8}  TOL   PASS")
npass = 0
for label, k, tol, u in ROWS:
    sv, rv = src[k], reb[k]; d = rv - sv; ok = abs(d) <= tol; npass += int(ok)
    print(f"{label:22} {sv:9.3f} {rv:9.3f} {d:+8.3f}  {tol:<4} {'OK' if ok else 'XX'}")
print(f"\n{npass}/{len(ROWS)} features within tolerance (AUTO-EMITTED reconstruction)")
