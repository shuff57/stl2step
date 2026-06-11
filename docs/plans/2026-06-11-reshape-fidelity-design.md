# reSHape Fidelity & Improvement Design

**Date:** 2026-06-11
**Status:** Designed, ready for implementation

## Motivation

reSHape converted a real part (`TwistLock_without_Support_PETG_H2D.3mf`) and
silently produced a STEP that bore no resemblance to the input:

| Metric        | Input (3MF)      | Output (STEP)   | Verdict |
|---------------|------------------|-----------------|---------|
| Bbox (mm)     | 159 × 310 × 57   | 206 × 198 × 8   | wrong shape; collar collapsed |
| Volume (mm³)  | 181,747          | 72,459          | −60% |
| Surface area  | 112,146          | 66,379          | −41% |
| Watertight    | yes              | **no**          | not a valid solid |
| BREP faces    | (29,888 tris)    | 10 faces        | over-simplified |

The part has a threaded/twist cylindrical collar — non-prismatic, out of reSHape's
documented scope. The failure itself is acceptable (out of scope); **silently
emitting a 60%-wrong solid with no warning is not.**

The user asked for four improvements: (1) fail loudly, (2) expand scope, (3) harden
the prismatic case, (4) better diagnostics/UX. All four reduce to one missing
capability.

## Keystone: a fidelity oracle

reSHape cannot currently tell whether its output resembles its input. Build that
once (`reshape/verify.py`) and every other ask becomes a thin layer:

| Ask                | How it uses the oracle |
|--------------------|------------------------|
| Fail loudly        | `convert()` runs the oracle; on `fail` it raises/warns instead of silently writing |
| Diagnostics / UX   | CLI prints the report; GUI shows report + side-by-side render |
| Harden prismatic   | oracle is the regression detector — objective "did my fix help" across fixtures |
| Expand scope       | oracle honestly scores whether a hard part actually reconstructed |

**Build order:** oracle first → fail-loud + CLI/GUI surfacing (trivial once the
oracle exists) → use the oracle as a regression harness to drive hardening and
scope work.

## The oracle (`reshape/verify.py`)

Core metric is **surface deviation**, not volume — two shapes can share a volume yet
look nothing alike, but if every surface point of one is close to the other they
genuinely match. trimesh provides this via `ProximityQuery.on_surface(points)`.

**Algorithm**
1. Tessellate the STEP solid (promote `step_to_mesh` from the throwaway
   `compare_io.py` into `verify.py`).
2. Sample ~50k points on the STEP surface; measure each point's distance to the
   input mesh. Then sample the input mesh; measure distance to the STEP. **Both
   directions** — a one-way distance misses removed chunks (the collapsed collar).
3. Normalize all distances by the input's **bounding-box diagonal** so the score is
   scale-independent.

**`FidelityReport`** dataclass:
`volume_ratio`, `bbox_dev` (per-axis), `area_ratio`, `mean_dev`, `max_dev`
(≈ symmetric Hausdorff, normalized), `watertight`, `score` (0–1), `verdict`
(`pass` | `warn` | `fail`), `messages` (human-readable reasons).

**Verdict rules** (tunable defaults, in one constants block):
- `max_dev > 5%` of bbox-diag **OR** `volume_ratio` outside `0.85–1.15` → **fail**
- `mean_dev > 1%` **OR** not watertight → **warn**
- else → **pass**

TwistLock → **fail** (max_dev ~40%, vol ratio 0.40, not watertight). Bundled plate
→ **pass**.

**YAGNI:** no pre-check predictor for "is this prismatic?" — the post-check oracle
catches every failure mode for free.

## Wiring

**`convert()`** gains the oracle as its final step plus an `on_fail` policy:

```python
report = verify_fidelity(mesh, solid)
summary["fidelity"] = report
if report.verdict == "fail":
    if on_fail == "raise": raise LowFidelityError(report)
    if on_fail == "warn":  warnings.warn(...)   # still writes STEP
    # on_fail == "ignore": legacy silent behavior
write_step(...)   # skipped when raising
```

Default `on_fail="warn"`: still writes the STEP (user may want to inspect it) but
the report is impossible to miss. The summary dict carries the full report, so every
caller gets it for free.

**CLI (`cli.py`):** after conversion print a compact report — verdict (colored),
key ratios, one-line reason. Add `--strict` (→ `on_fail="raise"`, non-zero exit) for
automated gating, and `--report` to dump full JSON.

**GUI (`gui.py`):** after conversion show a verdict banner (green/amber/red), the key
numbers, and the **side-by-side render** (matplotlib figure embedded in the Tk
window). The hand-diagnosis becomes automatic visible feedback on every conversion.

**Env note:** GUI render needs matplotlib; the conda env had a broken user-site
install. Pin `python-dateutil` + `networkx` into the `reshape` env for
reproducibility.

## Testing

**Oracle units (`tests/test_verify.py`)**
- *Identity:* oracle of a meshed solid against that same solid → `score ≈ 1.0`, `pass`.
- *Mismatch:* `plate.stl` vs `frustum_truth.step` → `fail`.
- *Threshold boundary:* scale a copy 10% → lands in `warn`, locking the constants.

**Pipeline regression net (`tests/test_fidelity_regression.py`)**
Run full `convert()` on every in-scope fixture (plate, stepped, frustum,
engraved_block, ball, torus) and assert `verdict == pass`. This is the safety net
for hardening and scope work — any regression turns it red.

**Canonical fail fixture:** add one small synthetic non-prismatic part committed to
the repo, asserting the oracle catches it `fail`. The TwistLock stays out of the repo
(1 MB external file) but is documented as the motivating real-world case.

## Phasing

1. **Oracle** — `verify.py` + `FidelityReport` + unit tests. (keystone)
2. **Fail-loud + surfacing** — `convert()` policy, CLI report/`--strict`, GUI banner+render.
3. **Regression net** — fixture sweep asserting in-scope parts pass.
4. **Harden prismatic** — deep one-sided pocket mis-cell, per-region face bounding;
   each change validated by the regression net.
5. **Expand scope** — non-prismatic features (threaded/curved collars, fillets);
   oracle scores honest progress. Largest lift, lowest certainty — last.
