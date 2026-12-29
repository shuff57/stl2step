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
import hashlib
import json
import os
from pathlib import Path
import shutil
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
    if not name or name in (".", "..") or any(c in name for c in "/\\:"):
        raise ValueError("Use a single model name, without a path")
    output = Path(out_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    # FreeCAD can swallow a Python exception and exit zero. Require a report
    # from this run alone. Exclusive creation also keeps two builds of the same
    # name from mixing files. Leave an interrupted run for inspection.
    stage = output / f".{name}.building"
    stage.mkdir()
    try:
        return _build(macro_path, name, output, stage)
    finally:
        # If a filesystem error prevented rollback, retain the previous data
        # in the locked directory for manual recovery.
        if not (stage / "previous").exists():
            shutil.rmtree(stage)


def _build(macro_path, name, output, stage):
    env = dict(os.environ, PROMPTCAD_OUT=str(stage), PYTHONPATH=HERE)
    log = output / (name + ".freecad.log")
    if log.is_symlink() or (log.exists() and not log.is_file()):
        raise RuntimeError(f"unexpected log path {log}")
    staged_log = stage / log.name
    try:
        with staged_log.open("x") as lf:
            run = subprocess.run([find_freecadcmd(), macro_path], env=env,
                                 stdout=lf, stderr=subprocess.STDOUT, timeout=300)
    finally:
        if staged_log.is_file():
            staged_log.replace(log)
    if run.returncode:
        raise RuntimeError(f"FreeCAD exited {run.returncode} — see {log}")

    report = stage / (name + ".result.json")
    if not report.is_file() or report.is_symlink():
        raise RuntimeError(f"macro produced no result.json — see {log}")
    with report.open() as f:
        result = json.load(f)
    if (not isinstance(result, dict) or result.get("name") != name
            or not isinstance(result.get("PASS"), bool)):
        raise RuntimeError(f"unexpected model report — see {log}")

    result["log"] = str(log)
    if not result["PASS"]:
        # Return the geometry diagnostics. Never advertise files left by a
        # previous successful attempt as the output of a rejected model.
        return {**result, "step": None, "stl": None, "fcstd": None, "png": None}
    if (result.get("valid_solid") is not True or result.get("recompute_errors") != []
            or result.get("underconstrained_sketches") != []):
        raise RuntimeError(f"inconsistent model report — see {log}")

    exports = []
    for field, suffix in (("step", ".step"), ("stl", ".stl"), ("fcstd", ".FCStd")):
        artifact = stage / (name + suffix)
        if (not artifact.is_file() or artifact.is_symlink() or not artifact.stat().st_size
                or Path(result.get(field) or "") != artifact):
            raise RuntimeError(f"missing or unexpected {suffix} export — see {log}")
        exports.append(artifact)
        result[field] = str(output / artifact.name)

    preview = stage / (name + ".png")
    result["png"] = None
    if (render_png(str(stage / (name + ".stl")), str(preview))
            and preview.is_file() and not preview.is_symlink() and preview.stat().st_size):
        exports.append(preview)
        result["png"] = str(output / preview.name)
    result["sha256"] = {path.name: _digest(path) for path in exports}
    report.write_text(json.dumps(result, indent=2))
    _publish(output, exports, report, preview)
    return result


def _digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


def _publish(output, exports, report, preview):
    # FreeCAD users edit the published document. Replace only outputs that
    # still match the last published report, including after a skipped preview.
    old_report = output / report.name
    hashes = {}
    if old_report.is_file() and not old_report.is_symlink():
        old = json.loads(old_report.read_text())
        if not isinstance(old, dict) or not isinstance(old.get("sha256"), dict):
            raise FileExistsError(f"unrecognized report {old_report}, choose another --out")
        hashes = old["sha256"]
    retire = [preview] if preview not in exports and preview.name in hashes else []
    artifacts = [*exports, report]
    # Remove the previous report first and publish the fresh report last.
    # Restore the original set if e.g. an open CAD file prevents a rename.
    backup = artifacts[0].parent / "previous"
    backup.mkdir()
    installed = []
    saved = []
    try:
        for path in reversed(retire + artifacts):
            dest = output / path.name
            if dest.is_symlink() or (dest.exists() and not dest.is_file()):
                raise RuntimeError(f"unexpected output path {dest}")
            if dest.is_file():
                saved.append(dest.replace(backup / dest.name))
                if path != report and hashes.get(path.name) != _digest(saved[-1]):
                    raise FileExistsError(f"preserving {dest}, choose another --out")
        for path in artifacts:
            installed.append(path.replace(output / path.name))
    except BaseException:
        for dest in reversed(installed):
            dest.unlink()
        for prior in reversed(saved):
            prior.replace(output / prior.name)
        backup.rmdir()
        raise
    shutil.rmtree(backup)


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
