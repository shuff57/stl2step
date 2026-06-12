# Genuine Analytic Reconstruction for Most Parts — Design

**Date:** 2026-06-12
**Status:** Approved, ready for implementation planning
**Goal:** Make reSHape's analytic pipeline produce true, editable BREP solids
(real planes/cylinders/cones/tori with analytic edges) for *most* mechanical
parts — not just the bundled plate — so the mesh-wrap fallback becomes the rare
exception, not the norm.

The mesh-wrap fallback (`meshwrap.py`) stays as the final safety net throughout.
Every increment below ships independently and never regresses existing passing
fixtures.

---

## Motivating evidence (measured)

Diagnostic run on the two-body twistlock
(`TwistLock_without_Support_PETG_H2D.3mf`, split into `twistlock_body0/1.stl`):

| Body | Faces | Regions (fa=25°) | Merged surfaces | Build result |
|------|-------|------------------|-----------------|--------------|
| body0 (base flange) | 14,774 | 79 | **28 planes + 2 cyl** | watertight but **vol = 5% of input, max-dev 65% → FAIL**, build took **88 s** |
| body1 (twist collar) | 15,114 | 118 | 17 planes + 1 torus + 1 cyl | falls back |

Analytic reconstruction **runs to completion** and emits a watertight solid that
is geometrically wrong (5% of the true volume); the fidelity gate correctly
rejects it and the mesh fallback fires.

### Root causes (the chain)

Misclassified curved regions → polluted surface set → wrong boolean partition.

1. **`fit_primitives` never rejects a region.** When nothing fits within
   tolerance it force-fits the min-residual primitive anyway (`fit.py:243`).
   Fillets, chamfers, draft, and bayonet ramps get silently mislabeled as
   **planes**. A flange plate should be ~10–15 planes; 28 means curved bands are
   masquerading as planes. The pipeline always *thinks* it succeeded.
2. **No fillet/chamfer/blend handling** (deferred in the original design). Each
   blend shatters into sliver regions that get dropped or force-fit, and the two
   faces it bridged no longer meet at a clean edge.
3. **The build is slow and fragile.** `build.py` feeds *all N infinite surfaces*
   into `BOPAlgo_MakerVolume`, which intersects every pair (O(N²) → 88 s) and
   partitions all of space into cells, then guesses material cells by interior
   sampling. One misfit plane slices the volume wrong → 5% result. The original
   design's adjacency-driven "Strategy A" was never built.

---

## Section 1 — Make fitting honest (foundation)

Introduce a fit-acceptance gate and a richer region model. Each region resolves
to exactly one of:

- `Analytic(prim, residual)` — plane/cyl/cone/sphere/torus within tolerance.
- `Blend(kind, radius, neighbors)` — constant-radius fillet or planar chamfer
  band (Section 2).
- `Freeform` — nothing fits within tolerance. **Explicitly rejected**, never
  force-fit.

Delete the force-fit branch (`fit.py:243-246`). `fit_primitives` returns
`(prim | None, residual, kind)` per region.

**Tolerance.** Replace the flat 1%-of-bbox gate (2.2 mm on a 220 mm part — too
loose) with a residual relative to **local feature size** (median edge length ×
k), so a 3 mm fillet is not absorbed into an adjacent plane.

**Diagnostic.** Add `--report-regions` dumping the classification table
(`body0 = 24 analytic + 4 blend + 2 freeform`). This is the feedback loop for
"most cases": run it across the parts library, see what is still `Freeform`,
prioritize the next recognizer.

**Data flow:** `segment → classify(fit) → resolve-blends → build-from-accepted`.
`merge`/`engraving`/`strip` stay but operate only on accepted analytic surfaces.

---

## Section 2 — Fillet & chamfer recognition

**Detection.** After classification, scan regions that are (a) elongated/thin
(high perimeter-to-area), (b) border **exactly two** accepted primary surfaces,
and (c) whose vertex normals sweep monotonically from surface-A's normal to
surface-B's. Constant per-vertex curvature → fillet (that constant is the
radius). Narrow planar band at an intermediate angle → chamfer.

**Resolution — sharpen first:**

- **Sharpen-and-extend (primary, default).** Drop the blend; let the two
  neighbor surfaces extend to their natural analytic intersection (line/circle).
  The adjacency build already oversizes and trims surfaces, so a removed fillet
  costs nothing and yields a crisp editable edge — the model a designer would
  draw, then fillet themselves. Reduces surface count and removes fragile
  slivers.
- **Model-as-surface (`--keep-fillets`).** Emit an actual `Cylinder`/`Torus` for
  the blend (cylinder along a straight edge, torus around a curved/corner edge)
  when the fillet is functional, not cosmetic.

**Guard.** Only sharpen when the neighbors' extended intersection lies within the
blend's footprint (a real edge). Otherwise leave the region `Freeform` and let
fidelity/fallback handle it — never invent an edge across a gap.

---

## Section 3 — Adjacency-driven build (replace global MakerVolume)

Kills the 88 s explosion and the wrong-cell selection.

1. **Surface-adjacency graph.** From `face_surface`, two surfaces are neighbors
   iff their mesh faces share an edge (already computed in `engraving.py`;
   promote to a shared structure).
2. **Edges between neighbors only.** For each adjacent surface pair,
   `GeomAPI_IntSS` gives the exact analytic intersection (line/circle/ellipse) —
   the part's true edges, no phantom intersections between non-touching faces.
3. **Trim each surface to its wire.** Order the bounding intersection curves into
   closed wires (using the mesh region's boundary loop to disambiguate
   branch/segment), build trimmed faces with `BRepBuilderAPI_MakeFace(surf,
   wire)`.
4. **Sew → solid.** `BRepBuilderAPI_Sewing` at a feature-size tolerance, then
   `MakeSolid`, then `ShapeUpgrade_UnifySameDomain`.

**Robustness ladder.** Validate with `BRepCheck_Analyzer`. If the shell is open
(missing/ambiguous edge), fall back **per-body** to MakerVolume on just that
body's accepted surfaces (scoped → tractable). If that fails, the mesh fallback
remains the final net. Nothing regresses.

**Payoff:** linear in adjacencies (not O(N²)), edges from real touching faces (no
5%-volume mispartition), genuinely editable faces with correct bounds.

---

## Section 4 — Validation, rollout & testing

**Increments** (each ships independently; mesh fallback always intact):

1. **Honest fit gate + region report** (§1). Pure diagnostic value first —
   reveals exactly what blocks each part.
2. **Chamfer sharpening** (§2 planar case). Simplest blend, immediate
   plane-count reduction.
3. **Adjacency-driven build** (§3). The correctness + speed win.
4. **Fillet recognition** (§2 curved case). Sharpen default, `--keep-fillets`
   opt-in.

Order: 1 gives visibility, 3 is the correctness lever, 2/4 feed 3 clean inputs.
Re-run the twistlock + fixture suite after each.

**Testing (TDD, one file per stage, matching existing layout):**

- **Unit per recognizer:** synthetic known-truth fixtures — plane-pair with a
  known-radius fillet (assert detected radius), chamfered edge (assert sharpened
  edge length), two non-touching faces (assert *no* phantom edge).
- **Build:** assert the adjacency build reproduces the 8-face plate, watertight,
  in <1 s not 88 s (perf assertion guards the explosion regression).
- **Regression net:** twistlock bodies become fixtures with a target verdict
  ladder — increment 1 keeps `fail` but reports clean classification; by
  increment 3, body0 (flange) should reach `pass`; body1 (collar) tracked as a
  stretch. Add both to `test_fidelity_regression.py` for quantitative tracking.

**Success metric for "most cases":** a small parts library (the portable-AC-
adapter set + existing fixtures); track the **analytic pass-rate** across it.
Increment 3 should move flange-class parts from fallback to analytic pass.

---

## Non-goals (unchanged)

- Organic / freeform NURBS surfacing — out of scope; these legitimately fall back.
- Helical thread / true swept-profile recognition — the twistlock collar's
  bayonet ramp may need this; tracked as a stretch beyond increment 4.
