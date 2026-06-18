"""SPIKE: build the twistlock bezel helical rib as a PARAMETRIC trapezoidal thread in
build123d (bd_warehouse.Thread), then measure FEATURE PARITY against the source mesh.

This is the build123d-stack answer to the opencascade.js M4 freeform patch (which lost the
thread: crest 69.1 vs source 71.3). Here crest/valley/pitch/hand are PARAMETERS, set to the
measured values, so parity is by construction — not something a smoother can erode.

Measured bezel thread (NOTES + _scratch/rib_clean.npy): crest r71.6, valley/root r65,
pitch 11.8, left-handed, rib zone z19..54 (height 35). Bore r64.
"""
import math
import numpy as np
import trimesh
from build123d import *
from bd_warehouse.thread import Thread

PITCH, CREST, ROOT, BORE = 11.8, 71.6, 65.0, 64.0
ZRIB = 35.0
APEX_W, ROOT_W = 2.0, 6.0   # crest land / tooth-base axial widths (the trapezoid)

# --- build the parametric body: thin wall core + helical thread, as a fused solid -------
with BuildPart() as bezel:
    # wall core (the cylinder the thread stands on); bore hollowed so it's a real cup wall
    Cylinder(radius=ROOT, height=ZRIB, align=(Align.CENTER, Align.CENTER, Align.MIN))
    Cylinder(radius=BORE, height=ZRIB, align=(Align.CENTER, Align.CENTER, Align.MIN),
             mode=Mode.SUBTRACT)
    # the helical rib — PARAMETRIC trapezoid, fused (Mode.ADD is default)
    Thread(apex_radius=CREST, apex_width=APEX_W, root_radius=ROOT, root_width=ROOT_W,
           pitch=PITCH, length=ZRIB, hand="left")

solid = bezel.part
print(f"[b123d] is_valid={solid.is_valid}  volume={solid.volume:.0f}  "
      f"faces={len(solid.faces())}")

export_step(solid, "spike/bezel_thread.step")
export_stl(solid, "spike/bezel_thread.stl")
print("[b123d] wrote bezel_thread.step / .stl")

# --- FEATURE PARITY: measure crest/valley radius + helix rate on the built mesh ----------
reb = trimesh.load("spike/bezel_thread.stl", force="mesh")


def crest_valley_rate(m, zlo, zhi, cu=0.0, cv=0.0):
    p, fidx = trimesh.sample.sample_surface(m, 200000)
    z = p[:, 2]
    r = np.hypot(p[:, 0] - cu, p[:, 1] - cv)
    th = np.arctan2(p[:, 1] - cv, p[:, 0] - cu)
    rhat = np.c_[p[:, 0] - cu, p[:, 1] - cv] / np.maximum(r, 1e-9)[:, None]
    n = m.face_normals[fidx]
    outer = (n[:, 0] * rhat[:, 0] + n[:, 1] * rhat[:, 1]) > 0.2
    rows = []
    zs = np.linspace(zlo, zhi, 12)
    for zz in zs:
        sel = outer & (np.abs(z - zz) < 0.6)
        if sel.sum() < 50:
            continue
        rr, tt = r[sel], th[sel]
        # crest azimuth = circular mean of the top-decile (plateau) points (robust; argmax
        # of a single sample jumps — the handoff's warning)
        top = rr > np.percentile(rr, 90)
        caz = math.atan2(np.sin(tt[top]).mean(), np.cos(tt[top]).mean()) * 180 / math.pi
        rows.append((zz, np.percentile(rr, 95), np.percentile(rr, 10), caz))
    arr = np.array(rows)
    az = np.unwrap(arr[:, 3] * math.pi / 180) * 180 / math.pi
    rate = np.polyfit(arr[:, 0], az, 1)[0]
    return arr[:, 1].mean(), arr[:, 2].mean(), rate


crest, valley, rate = crest_valley_rate(reb, 5, ZRIB - 5)
print("\n=== FEATURE PARITY (build123d rib vs source) ===")
print(f"  crest radius : {crest:6.2f}  (source 71.3, M4-occt 69.1)  Δ={crest-71.3:+.2f}")
print(f"  valley radius: {valley:6.2f}  (source 65.4, M4-occt 63.97) Δ={valley-65.4:+.2f}")
print(f"  helix rate   : {rate:6.1f} deg/mm  (source -30.7, M4-occt smeared)")
ok = abs(crest - 71.3) < 0.6 and abs(rate) > 20
print(f"\n  PARITY {'PASS' if ok else 'FAIL'}: parametric crest within 0.6mm AND helical")
