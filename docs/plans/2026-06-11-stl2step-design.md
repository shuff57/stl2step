# STL → STEP Converter (Tier 3) — Design

**Date:** 2026-06-11
**Status:** Approved, ready for implementation
**Scope (v1):** Mechanical / prismatic parts. Fit **planes + cylinders only**.

## Goal

Convert STL triangle meshes of mechanical parts into STEP BREP solids with
*real* analytic geometry (planes, cylinders) — not faceted triangles wrapped as
faces. This is Tier 3: surface reconstruction / feature recognition, scoped to
the tractable prismatic case.

**v1 success criterion:** `plate.stl` (rectangular plate, two through-holes) →
`plate.step` produces a watertight solid with **6 planar + 2 cylindrical faces**,
hole radii correct within tolerance — verified by assertion, not by eye.

## Non-goals (v1, YAGNI)

- Cones, spheres, tori (added incrementally after base pipeline works).
- Fillet / chamfer / blend recognition (own research problem — deferred).
- Organic / freeform NURBS surfacing (out of scope entirely).

## Stack

All open-source, in conda env `stl2step` (env build verified):
- `pythonocc-core` 7.8.1 — OpenCASCADE kernel + STEP writer (stages 4–6).
- `trimesh` + `numpy` — STL load, vertex merge, adjacency, normals (stage 1).
- `scipy` — least-squares primitive refinement.
- Custom numpy RANSAC for plane + cylinder (no CGAL/Open3D dependency).
- `pytest` — test pyramid.

## Pipeline

```
STL mesh
  -> 1. Preprocess   merge coincident verts, per-face normals, build adjacency
  -> 2. Segment      region-grow triangles into single-surface regions
  -> 3. Fit          RANSAC plane / cylinder per region + scipy refine
  -> 4. Intersect    surface-surface intersection -> exact BREP edges
  -> 5. Build BREP   trimmed faces -> sew shell -> solid
  -> 6. Export STEP  write BREP solid
```

## Package layout

```
stl2step/
  io_mesh.py      # load STL -> internal mesh (verts, tris, normals, adjacency)
  segment.py      # cluster triangles into surface regions
  fit.py          # RANSAC fit plane/cylinder to each region
  build.py        # OCC: trimmed faces -> sew -> solid
  export.py       # OCC: solid -> STEP
  pipeline.py     # orchestrates the stages
  cli.py          # stl2step part.stl -o part.step
tests/
  fixtures/       # generated known-truth parts (STL + expected primitive list)
  test_*.py       # one test file per stage
```

## Stage detail

### Stage 2 — Segmentation
- Per-triangle normals.
- Region-grow across shared edges under a surface hypothesis:
  - Plane: adjacent normals stay near-parallel.
  - Cylinder: normals fan about a common axis, perpendicular to it.
- Each triangle tagged with a region id. Small/ragged regions merged or flagged.
- Known risk: fillet/chamfer transition bands have no clean fit in v1 — logged,
  not fatal.

### Stage 3 — Fitting (RANSAC per region)
- Plane: 3-point candidate -> inlier count within tol -> best -> scipy refine.
- Cylinder: sample points + normals -> axis from normal cross-products -> radius
  -> inliers -> refine.
- Emits typed primitive (`Plane(point, normal)` / `Cylinder(axis_point, axis_dir,
  radius)`) plus the member mesh vertices (needed to trim in stage 4).
- One tolerance knob `--tol`, default ~1% of mesh bbox diagonal.

### Stages 4-5 — Build BREP (make-or-break)
- **Strategy A (primary):** use segmentation adjacency to compute exact
  surface-surface intersections (`GeomAPI_IntSS`) as BREP edges, order edges into
  closed wires, build trimmed faces (`BRepBuilderAPI_MakeFace`), sew
  (`BRepBuilderAPI_Sewing`), close (`MakeSolid`). Produces clean CAD edges.
- **Strategy B (fallback):** project each region boundary onto its surface, sew
  with generous tolerance. Simpler, less precise; used per-face on degenerate
  intersections (parallel planes, tangency).
- Validation gate: `BRepCheck_Analyzer` + closed-shell check. Hard pass/fail.
  Pipeline records which strategy each face used, for diagnosability.

### Stage 6 — Export
- `STEPControl_Writer`, AP214/AP203 schema, solid as the transferred shape.

## Testing (TDD, one file per stage)

Generated ground-truth part: box minus two cylinders -> `plate.stl`, with the
original `plate_truth.step` kept for diffing. Known answer: 6 planes + 2
cylinders = 8 faces, 1 closed solid.

- `test_io` — 12 tris/box face region, unit normals, manifold (every edge shared
  by exactly 2 tris).
- `test_segment` — exactly 8 regions, triangle counts match known faces.
- `test_fit` — 6 Plane + 2 Cylinder; fitted radius == known radius within tol.
- `test_build` — sewn shell closed (`BRepCheck_Analyzer`), face count == 8.
- `test_export` — STEP round-trip: re-read, 8 faces + solid survive.
- `test_pipeline` — end-to-end watertight, 8 faces.

Stretch fixtures once base passes: stepped block, external boss, thin slot.
