"""Harness: run a generated FreeCAD macro headless, verify, render a preview.

Runs in the repo's python (has trimesh + matplotlib). The macro itself runs
in freecadcmd and must import pdlib and call pdlib.finish(...), which writes
<name>.result.json + .step + .stl + .FCStd. This harness invokes it, reads
the result, and renders <name>.png from the STL so a human can eyeball it.

    python -m promptcad.build path/to/macro.py --name mypart --out DIR

or from code:  from promptcad.build import run_macro
"""
import argparse
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def find_freecadcmd():
    env = os.environ.get("FREECADCMD")
    if env and os.path.exists(env):
        return env
    for pat in (r"C:\Program Files\FreeCAD*\bin\freecadcmd.exe",
                r"C:\Program Files\FreeCAD*\bin\FreeCADCmd.exe"):
        hits = sorted(glob.glob(pat))
        if hits:
            return hits[-1]
    raise FileNotFoundError("freecadcmd.exe not found; set FREECADCMD env var")


def render_png(stl_path, png_path):
    """Single isometric view of the mesh. Non-fatal: returns None on any failure."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from mpl_toolkits.mplot3d.art3d import Poly3DCollection
        import trimesh
        m = trimesh.load(stl_path, force="mesh")
        fig = plt.figure(figsize=(5, 5))
        ax = fig.add_subplot(111, projection="3d")
        tris = m.vertices[m.faces]
        ax.add_collection3d(Poly3DCollection(
            tris, facecolor="#9ecae1", edgecolor="#2b5f86", linewidth=0.2, alpha=1.0))
        b = m.bounds
        ax.set_xlim(b[0][0], b[1][0]); ax.set_ylim(b[0][1], b[1][1]); ax.set_zlim(b[0][2], b[1][2])
        ax.set_box_aspect(b[1] - b[0])
        ax.view_init(elev=28, azim=-52)
        ax.set_axis_off()
        fig.tight_layout(pad=0)
        fig.savefig(png_path, dpi=120)
        plt.close(fig)
        return png_path
    except Exception as e:
        print(f"[preview skipped: {e}]", file=sys.stderr)
        return None


def run_macro(macro_path, name, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    env = dict(os.environ, PROMPTCAD_OUT=out_dir, PYTHONPATH=HERE)
    log = os.path.join(out_dir, name + ".freecad.log")
    with open(log, "w") as lf:
        subprocess.run([find_freecadcmd(), macro_path], env=env,
                       stdout=lf, stderr=subprocess.STDOUT, timeout=300)

    rj = os.path.join(out_dir, name + ".result.json")
    if not os.path.exists(rj):
        raise RuntimeError(f"macro produced no result.json — see {log}")
    with open(rj) as f:
        result = json.load(f)

    if result.get("stl") and os.path.exists(result["stl"]):
        png = render_png(result["stl"], os.path.join(out_dir, name + ".png"))
        result["png"] = png
    result["log"] = log
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("macro")
    ap.add_argument("--name", required=True)
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    a = ap.parse_args()
    r = run_macro(a.macro, a.name, a.out)
    print(json.dumps({k: r[k] for k in
                      ("name", "PASS", "valid_solid", "volume", "bbox",
                       "recompute_errors", "underconstrained_sketches",
                       "step", "fcstd", "png") if k in r}, indent=2))
    sys.exit(0 if r.get("PASS") else 1)


if __name__ == "__main__":
    main()
