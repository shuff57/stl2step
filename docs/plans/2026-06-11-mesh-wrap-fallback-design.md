# Mesh-Wrap Fallback Design

**Date:** 2026-06-11
**Status:** Designed, ready for implementation
**Builds on:** the fidelity oracle (`reshape/verify.py`, `docs/plans/2026-06-11-reshape-fidelity-design.md`)

## Motivation

reSHape's analytic reconstruction cannot handle non-prismatic parts (e.g. the
`TwistLock` adapter's threaded collar). The fidelity oracle now *detects* this and
refuses to silently emit garbage — but the user is still left without a usable
STEP of their part.

This feature adds a fallback: when the analytic attempt fails, write a **faithful
tessellated STEP** built directly from the input mesh. Not analytic (faces are
triangles, not planes/cylinders), but geometrically correct — a usable STEP of the
actual part instead of a wrong "clean" one.

## Flow — the oracle as router

```
build analytic solid → verify_fidelity →
    verdict pass/warn → write analytic STEP            method = "analytic"
    verdict fail       → build mesh-wrap solid
                       → verify it → write it           method = "mesh-fallback"
    build raised        → build mesh-wrap solid          method = "mesh-fallback"
```

Clean prismatic parts are unaffected — they get the analytic BREP as before. Only
when the analytic path fails does the fallback engage.

**Two failure modes, both caught.** The analytic pipeline fails either by
(1) building a solid the oracle scores `fail` (TwistLock), or (2) raising an
exception mid-build (`twisted.stl` throws `Triangles must be (n,3,3)`). `convert()`
wraps the analytic attempt in try/except; *either* a raise *or* `verdict == "fail"`
triggers the fallback.

**Controls.**
- Default = auto-fallback on failure.
- `--no-fallback` (CLI) forces analytic-only: on failure it raises and writes
  nothing — today's `--strict` behavior.
- The summary dict gains `method` (`"analytic"` | `"mesh-fallback"`) and carries
  both the analytic and fallback fidelity reports.
- GUI banner shows a distinct blue `[MESH FALLBACK]` state so the user always knows
  which kind of STEP they got.

## The builder — `reshape/meshwrap.py`

`mesh_to_solid(mesh) -> TopoDS_Shape`:
1. For each triangle, build an OCC face: `BRepBuilderAPI_MakePolygon(p1, p2, p3,
   Close=True)` → `BRepBuilderAPI_MakeFace(wire)`.
2. Sew all faces: `BRepBuilderAPI_Sewing(tol)` with `tol ≈ 1e-6 × bbox_diagonal`
   so coincident vertices weld. The input mesh is already vertex-merged by trimesh,
   so the shell closes.
3. `BRepBuilderAPI_MakeSolid(shell)` → solid.

Faithful 1:1, no decimation (YAGNI — the STEP is larger but correct). A 30k-triangle
part yields ~30k faces; slower to write, but valid and accurate.

## Wiring `convert()`

```python
def convert(stl_path, step_path, ..., verify=True, on_fail="warn", fallback=True):
    mesh = load_mesh(stl_path)
    method = "analytic"
    analytic_report = None
    try:
        labels = segment(mesh, ...)
        ... merged = strip_engraving(...)
        solid = build_solid(mesh, labels, merged)
        analytic_report = verify_fidelity(mesh, solid) if verify else None
        analytic_ok = analytic_report is None or analytic_report.verdict != "fail"
    except Exception:
        solid, analytic_ok = None, False

    if analytic_ok:
        report = analytic_report
    elif not fallback:
        # behave like --strict: refuse, no file
        if analytic_report is not None:
            apply_fail_policy(analytic_report, "raise")
        raise LowFidelityError(analytic_report) if analytic_report else <re-raise>
    else:
        solid = mesh_to_solid(mesh)
        report = verify_fidelity(mesh, solid) if verify else None
        method = "mesh-fallback"

    write_step(solid, step_path)
    return {..., "method": method, "fidelity": report,
            "analytic_fidelity": analytic_report, "output": str(step_path)}
```

(Exact surface-count fields stay; when `method == "mesh-fallback"` they reflect the
analytic attempt or are zeroed — decided in the plan.)

## CLI / GUI

- **CLI:** print `method` and the report. `--no-fallback` maps to `fallback=False`
  (exit 1 + no file on failure). `--report` includes `method`.
- **GUI:** `verdict_banner` extended (or a sibling) to show a blue
  `[MESH FALLBACK] faithful tessellated STEP — analytic reconstruction failed`
  state. The side-by-side render then shows input vs. the (matching) fallback.

## Testing

- **Builder unit** (`tests/test_meshwrap.py`): `mesh_to_solid` on the plate mesh →
  valid solid (`BRepCheck_Analyzer`), face count ≈ triangle count, and
  `verify_fidelity(mesh, solid)` → `pass` (it *is* the mesh).
- **Integration via committed `twisted.stl`**: `convert(twisted.stl)` (default
  fallback) → `summary["method"] == "mesh-fallback"`, file written, fallback
  fidelity `pass`. Exercises the build-exception path with a repo fixture.
- **`--no-fallback` on twisted** → raises, no file written.
- **Regression net unchanged**: in-scope parts still `method == "analytic"`,
  verdict `!= fail`.

## Out of scope (this feature)

- Mesh decimation / STEP size reduction.
- Analytic scope expansion (threaded/curved collars) — that is the separately
  chosen "option 3" / Phase 5 work, to follow this.
