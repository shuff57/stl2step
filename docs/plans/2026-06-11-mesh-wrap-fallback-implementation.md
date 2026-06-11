# Mesh-Wrap Fallback Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** When reSHape's analytic reconstruction fails (bad verdict OR build exception), automatically write a faithful tessellated STEP built from the input mesh, so the user always gets a usable STEP of their actual part.

**Architecture:** A new `reshape/meshwrap.py` builds a faceted BREP solid from the input mesh via OCC sewing. `convert()` uses the existing fidelity oracle as a router: analytic `pass`/`warn` → analytic STEP; analytic `fail` or build-exception → mesh-wrap STEP. `--no-fallback` preserves strict refusal. CLI/GUI report which method produced the file.

**Tech Stack:** Python 3.11, pythonocc-core 7.8.1 (OCC), trimesh, numpy, pytest. Conda env `reshape`.

**How to run (Windows PowerShell):**
```powershell
$wt = "C:\Users\shuff\Developer\stl2step\.worktrees\fidelity-oracle"
$env:PYTHONPATH = $wt
$py = "$env:USERPROFILE\miniconda3\envs\reshape\python.exe"
& $py -m pytest "$wt\tests\test_meshwrap.py" -v
```
Do NOT set PYTHONNOUSERSITE. All `git` runs with `-C $wt`. End commit messages with:
`Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>`

**Prerequisite API facts (verified in this env):**
- `reshape/verify.py` exports `verify_fidelity(input_mesh, solid, n=SAMPLES) -> FidelityReport` (`.verdict` in "pass"/"warn"/"fail", `.summary()`), `LowFidelityError`, `apply_fail_policy(report, on_fail)`.
- `load_mesh(path)` returns a `Mesh` dataclass with `.vertices` (V×3 float) and `.faces` (F×3 int).
- OCC sewing: a single sewn face yields a FACE; **multiple faces forming a closed surface yield a SHELL** (`ShapeType()==TopAbs_SHELL`). `BRepBuilderAPI_MakeSolid(shell).Solid()` makes the solid.
- `tests/fixtures/twisted.stl` exists; the analytic pipeline **raises** `ValueError: Triangles must be (n, 3, 3)!` on it (the build-exception path).

---

### Task 1: The mesh-wrap builder

**Files:**
- Create: `reshape/meshwrap.py`
- Test: `tests/test_meshwrap.py`

**Step 1: Write the failing test**

```python
# tests/test_meshwrap.py
"""Mesh-wrap fallback: a faithful tessellated BREP solid from a mesh."""
from pathlib import Path

from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_SOLID, TopAbs_FACE
from OCC.Core.BRepCheck import BRepCheck_Analyzer

from reshape.io_mesh import load_mesh
from reshape.meshwrap import mesh_to_solid
from reshape.verify import verify_fidelity

FIX = Path(__file__).parent / "fixtures"


def _count(shape, typ):
    exp, n = TopExp_Explorer(shape, typ), 0
    while exp.More():
        n += 1
        exp.Next()
    return n


def test_mesh_to_solid_is_faithful_valid_solid():
    mesh = load_mesh(FIX / "plate.stl")
    solid = mesh_to_solid(mesh)

    assert _count(solid, TopAbs_SOLID) == 1
    # one BREP face per mesh triangle (minus any defensively-skipped degenerates)
    assert _count(solid, TopAbs_FACE) >= len(mesh.faces) - 2
    assert BRepCheck_Analyzer(solid).IsValid()

    rep = verify_fidelity(mesh, solid, n=8000)
    assert rep.verdict != "fail", rep.summary()
    assert rep.max_dev < 0.01      # it *is* the mesh -> ~zero deviation
```

**Step 2: Run, verify it fails** — `pytest tests/test_meshwrap.py -v` → FAIL (`No module named reshape.meshwrap`).

**Step 3: Implement `reshape/meshwrap.py`**

```python
"""Mesh-wrap fallback: build a faithful tessellated STEP solid from a mesh.

Used when analytic reconstruction fails. Faces are triangles (not analytic
planes/cylinders), but the geometry faithfully matches the input mesh.
"""
from __future__ import annotations

import numpy as np

from OCC.Core.gp import gp_Pnt
from OCC.Core.BRepBuilderAPI import (
    BRepBuilderAPI_MakePolygon,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_Sewing,
    BRepBuilderAPI_MakeSolid,
)
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_SHELL
from OCC.Core.TopoDS import topods


def mesh_to_solid(mesh):
    """Build a faceted BREP solid from a triangle mesh (`mesh.vertices`, `mesh.faces`)."""
    verts = np.asarray(mesh.vertices, dtype=float)
    faces = np.asarray(mesh.faces, dtype=int)

    diag = float(np.linalg.norm(verts.max(axis=0) - verts.min(axis=0))) or 1.0
    sew = BRepBuilderAPI_Sewing(max(1e-7, diag * 1e-6))

    for tri in faces:
        try:
            a, b, c = (gp_Pnt(*verts[i]) for i in tri)
            poly = BRepBuilderAPI_MakePolygon(a, b, c, True)
            if not poly.IsDone():
                continue
            mf = BRepBuilderAPI_MakeFace(poly.Wire())
            if not mf.IsDone():
                continue
            sew.Add(mf.Face())
        except Exception:
            continue   # skip degenerate triangles; keeps the rest of the shell

    sew.Perform()
    shape = sew.SewedShape()

    exp = TopExp_Explorer(shape, TopAbs_SHELL)
    if not exp.More():
        raise RuntimeError("mesh did not sew into a closed shell")
    return BRepBuilderAPI_MakeSolid(topods.Shell(exp.Current())).Solid()
```

**Step 4: Run test → PASS.** (If the plate sews non-watertight and `verify_fidelity` returns `warn`, that's still `!= "fail"` so the test holds; investigate only if it `fail`s.)

**Step 5: Commit**
```bash
git add reshape/meshwrap.py tests/test_meshwrap.py
git commit -m "feat: mesh_to_solid builds a faithful tessellated BREP from a mesh"
```

---

### Task 2: Route `convert()` to the fallback

**Files:**
- Modify: `reshape/pipeline.py`
- Test: `tests/test_pipeline.py`

**Step 1: Write the failing tests** (append to `tests/test_pipeline.py`; add `import pytest` and a fixtures path if not present)

```python
def test_fallback_engages_on_unbuildable_part(tmp_path):
    """twisted.stl makes the analytic build raise -> fallback writes a mesh STEP."""
    from reshape.pipeline import convert
    out = tmp_path / "twisted.step"
    summary = convert(Path(__file__).parent / "fixtures" / "twisted.stl", out)
    assert summary["method"] == "mesh-fallback"
    assert out.exists() and out.stat().st_size > 0
    assert summary["fidelity"].verdict != "fail"


def test_no_fallback_refuses_unbuildable_part(tmp_path):
    from reshape.pipeline import convert
    out = tmp_path / "twisted.step"
    with pytest.raises(Exception):
        convert(Path(__file__).parent / "fixtures" / "twisted.stl", out,
                fallback=False)
    assert not out.exists()


def test_inscope_part_stays_analytic(tmp_path):
    from reshape.pipeline import convert
    out = tmp_path / "plate.step"
    summary = convert(Path(__file__).parent / "fixtures" / "plate.stl", out)
    assert summary["method"] == "analytic"
```

**Step 2: Run → FAIL** (`KeyError: 'method'` / fallback not implemented).

**Step 3: Implement** — rewrite `convert()` in `reshape/pipeline.py`. Add `from .meshwrap import mesh_to_solid` and `from .verify import verify_fidelity, apply_fail_policy, LowFidelityError`. New body:

```python
def convert(
    stl_path, step_path,
    feature_angle_deg: float = 25.0,
    tol: float | None = None,
    verify: bool = True,
    on_fail: str = "warn",
    fallback: bool = True,
) -> dict:
    """Convert a mesh to a STEP solid. Returns a summary dict.

    Analytic reconstruction is attempted first; if it fails (bad fidelity OR a
    build exception) and `fallback` is True, a faithful tessellated STEP is
    written instead.  `fallback=False` restores strict refusal.
    """
    mesh = load_mesh(stl_path)

    counts = {"regions": 0, "surfaces": 0, "planes": 0, "cylinders": 0,
              "cones": 0, "spheres": 0, "tori": 0}
    analytic_report = None
    solid = None
    analytic_ok = False
    try:
        labels = segment(mesh, feature_angle_deg=feature_angle_deg)
        prims = fit_primitives(mesh, labels, tol=tol)
        merged, face_surface = consolidate(mesh, labels, prims,
                                           return_face_surface=True)
        merged = strip_engraving(mesh, merged, face_surface)
        solid = build_solid(mesh, labels, merged)
        counts = {
            "regions": int(labels.max()) + 1,
            "surfaces": len(merged),
            "planes": sum(isinstance(p, Plane) for p in merged),
            "cylinders": sum(isinstance(p, Cylinder) for p in merged),
            "cones": sum(isinstance(p, Cone) for p in merged),
            "spheres": sum(isinstance(p, Sphere) for p in merged),
            "tori": sum(isinstance(p, Torus) for p in merged),
        }
        analytic_report = verify_fidelity(mesh, solid) if verify else None
        analytic_ok = analytic_report is None or analytic_report.verdict != "fail"
    except Exception:
        analytic_ok = False

    if analytic_ok:
        method, report = "analytic", analytic_report
    elif not fallback:
        # strict: refuse, write nothing
        if analytic_report is not None:
            apply_fail_policy(analytic_report, "raise")   # raises LowFidelityError
        raise LowFidelityError(analytic_report) if analytic_report \
            else RuntimeError("analytic reconstruction failed and fallback disabled")
    else:
        solid = mesh_to_solid(mesh)
        report = verify_fidelity(mesh, solid) if verify else None
        method = "mesh-fallback"

    write_step(solid, step_path)
    return {
        **counts,
        "faces": _count_faces(solid),
        "method": method,
        "fidelity": report,
        "analytic_fidelity": analytic_report,
        "output": str(step_path),
    }
```

Note: when `method == "mesh-fallback"`, `counts` reflect the analytic *attempt* (0 if it raised before fitting) — acceptable; `method` is the source of truth.

**Step 4: Run the three new tests → PASS, then the full suite** (`pytest $wt -q`) to confirm existing pipeline/CLI tests still pass (they call `convert` without `fallback`, default True; in-scope parts stay analytic).

**Step 5: Commit**
```bash
git commit -am "feat: convert() falls back to a mesh-wrap STEP when analytic fails"
```

---

### Task 3: CLI — surface the method, add `--no-fallback`

**Files:**
- Modify: `reshape/cli.py`
- Test: `tests/test_cli.py`

**Step 1: Failing test** (append)

```python
def test_cli_reports_mesh_fallback(tmp_path, capsys):
    out = tmp_path / "twisted.step"
    code = main([str(FIX / "twisted.stl"), "-o", str(out)])
    assert code == 0
    assert out.exists()
    printed = capsys.readouterr().out.lower()
    assert "mesh-fallback" in printed or "mesh fallback" in printed


def test_cli_no_fallback_exits_nonzero_on_failure(tmp_path):
    out = tmp_path / "twisted.step"
    code = main([str(FIX / "twisted.stl"), "-o", str(out), "--no-fallback"])
    assert code == 1
    assert not out.exists()
```

**Step 2: Run → FAIL.**

**Step 3: Implement** — in `reshape/cli.py`:

Add the flag (near `--strict`):
```python
    ap.add_argument("--no-fallback", action="store_true",
                    help="do not fall back to a tessellated STEP; refuse "
                    "(exit 1) if analytic reconstruction fails")
```
Pass it through and guard the exception (covers both `LowFidelityError` and a raw build failure when `--no-fallback`):
```python
    from .verify import LowFidelityError
    on_fail = "raise" if args.strict else "warn"
    try:
        summary = convert(args.stl, out, feature_angle_deg=args.feature_angle,
                          tol=args.tol, on_fail=on_fail,
                          fallback=not args.no_fallback)
    except LowFidelityError as e:
        print(f"{args.stl}: REFUSED - low fidelity", file=sys.stderr)
        print(e.report.summary(), file=sys.stderr)
        return 1
    except Exception as e:
        print(f"{args.stl}: REFUSED - {type(e).__name__}: {e}", file=sys.stderr)
        return 1
```
After the surface-count prints, announce the method:
```python
    print(f"  method    : {summary['method']}")
    if summary["method"] == "mesh-fallback":
        print("  (analytic reconstruction failed; wrote a faithful tessellated STEP)")
```
Keep the existing `rep = summary["fidelity"]; print(rep.summary())` block.

**Step 4: Run → PASS.**

**Step 5: Commit** — `git commit -am "feat: CLI reports conversion method; --no-fallback flag"`

---

### Task 4: GUI — mesh-fallback banner state

**Files:**
- Modify: `reshape/gui.py`
- Test: `tests/test_gui_logic.py`

**Step 1: Failing test** (append)

```python
def test_method_banner_mesh_fallback():
    from reshape.gui import method_banner
    text, color = method_banner("mesh-fallback")
    assert "fallback" in text.lower()
    assert color == "#1565c0"   # blue


def test_method_banner_analytic_is_none():
    from reshape.gui import method_banner
    assert method_banner("analytic") is None
```

**Step 2: Run → FAIL** (`cannot import name 'method_banner'`).

**Step 3: Implement** — in `reshape/gui.py`:

Add the helper (top level, next to `verdict_banner`):
```python
def method_banner(method):
    """Banner for a non-analytic method, or None when analytic was used."""
    if method == "mesh-fallback":
        return ("[MESH FALLBACK] faithful tessellated STEP "
                "(analytic reconstruction failed)", "#1565c0")
    return None
```
In `_show_result`, after the `verdict_banner` block, let a mesh-fallback override the banner (it's the more important fact):
```python
        mb = method_banner(summary.get("method"))
        if mb is not None:
            text, color = mb
            status.set(text)
            status_label.config(fg=color)
            write(text)
```
(Place this after the fidelity banner so the method banner wins the status line.)

**Step 4: Run → PASS.**

**Step 5: Commit** — `git commit -am "feat(gui): blue MESH FALLBACK banner state"`

---

### Task 5: Regression net + finalize

**Files:**
- Modify: `tests/test_fidelity_regression.py`

**Step 1: Add a guard** that in-scope parts stay analytic (append)

```python
@pytest.mark.parametrize("name", ["plate", "stepped", "frustum"])
def test_inscope_parts_do_not_use_fallback(tmp_path, name):
    from reshape.pipeline import convert
    out = tmp_path / f"{name}.step"
    summary = convert(FIX / f"{name}.stl", out)
    assert summary["method"] == "analytic", summary.get("method")
```

**Step 2: Run** `pytest tests/test_fidelity_regression.py -v` → PASS.

**Step 3:** none.

**Step 4: Full suite** `pytest $wt -q` → all green.

**Step 5: Commit** — `git commit -am "test: in-scope parts stay analytic (no fallback)"`

---

## Finalize

1. Manually verify in the GUI: convert the **TwistLock 3MF** → expect a blue `[MESH FALLBACK]` banner, a written `.step`, and a side-by-side render where the output now **matches** the input (because it's the faithful mesh). Then open that `.step` in a viewer/FreeCAD to confirm it's a usable solid.
2. Update `README.md`: add a "Mesh-wrap fallback" note under the Fidelity section — analytic-first, faithful-tessellated-on-failure, `--no-fallback` to refuse instead. Commit.
3. The branch now carries both the oracle and the fallback; proceed to finish (merge/PR) via **superpowers:finishing-a-development-branch**, or continue to option 3 (analytic scope expansion).

## Findings (fill in during implementation)

- _e.g._ twisted.stl fallback fidelity = warn (not watertight after sewing) — acceptable, still usable.
- _e.g._ TwistLock fallback STEP size ≈ N MB at 30k faces — note if large.
