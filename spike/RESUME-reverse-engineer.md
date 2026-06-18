# Resume — generalize the twistlock parametric rebuild into a reusable engine

## Where things stand (committed `98deebc` on `feature/build123d-cadkhana`)
The **bezel is a validated 1:1 reference**: it passes a **per-feature parity gate 9/9**
(`spike/parity_features.py`) and the dashboard heatmap is green. The breakthrough this
session: the body is now a **REVOLVE of the measured meridian cross-section**, not a stack of
guessed primitives — this fixed the long-standing "curved rim" complaint (the rim is a cone
r71.5→73.5 over z0–12 then a FLAT shoulder to z17, NOT a straight cone to 74.5) and removed a
phantom r66 "lip" (the wall runs to the top at root radius; the r66 at z53–56 is just thread runout).

**The user's standing goal (their words): "as long as I can give you any part and you can
replicate the process, I'm OK with it."** They chose: finish the bezel as the reference (DONE),
THEN generalize. So the reference is done — **the task now is to GENERALIZE.**

## THE TASK — build `spike/reverse_engineer.py`
One script that ingests ANY turned+threaded mesh and EMITS a build123d script (parametric feature
tree), gated by the per-feature parity table. A **classical pipeline** (no ML dependency). This
was corroborated by research + a verification teammate: **no off-the-shelf tool (CADFit,
CAD-Recode, Point2CAD) does helical threads** — the helix must be a custom fit regardless, and we
already have it. Pipeline:
1. **Axis** — least-squares circle fit on a clean cylindrical band (code in `parity_features.py`
   `load_centered()` and the dash aligner). Transform points to cylindrical (θ, r, z).
2. **Body → revolve** — extract the OFF-LUG meridian (median over angle-bin maxes per z rejects
   the 4 tab/lug sectors; thread zone → use the root/low percentile). Segment the (r,z) profile
   into LINE+ARC pieces by reading breakpoints (NOT a spline-through-points — that drifts toward
   the banned freeform fit and bakes scan noise). Emit `BuildSketch(Plane.XZ)`+`revolve(Axis.Z)`.
3. **Thread → sweep** — isolate the thread band, unwrap θ, linear-fit `z=(lead/2π)θ+phase` for
   pitch + hand + start-phase (code: the helix-rate fit in `parity_features.py` / `dbg_thread_overlay.py`).
   Emit a `Helix` + swept tooth profile. (Currently the bezel uses bd_warehouse `Thread`; see polish.)
4. **Tabs → extrude** — angular peak/cluster finder at the tab z-band (code: `dbg_tabs.py`),
   cluster into N groups by θ, emit extruded/swept features.
5. **Gate** — run `parity_features.py`-style per-feature checks on the emitted model; report
   green/red per feature. THIS is "1:1", not global RMS (global RMS passed while the part looked wrong).

Reuse the existing extractor logic (it's all proven on the bezel) — it's currently scattered
across `parity_features.py`, `dbg_thread_overlay.py`, `dbg_tabs.py`, `bezel.py`. Consolidate.

## Optional bezel polish (sub-tolerance, VISUAL only — overlay still shows these)
The per-feature gate is 9/9, but the overlay still shows small deviations from:
- **Thread tooth**: bd_warehouse symmetric trapezoid vs the source's ASYMMETRIC tooth (gentle
  rise / steep fall, flat root r65.5, narrow crest r71.3). Fix = sweep a measured 5-point tooth
  sketch along a left-hand `Helix` (replace bd_warehouse). Clip non-coplanar at z57.0 (NOT 56.9).
- **Tabs**: sharp triangular prisms vs the source's blended bumps. Fix = sweep the tab profile
  along a short ARC (follows the cylinder) + `fillet` the base edges (analytic, parametric).
- **Embossed "alarm.com" text** + bottom tab: cosmetic, unmodeled, deliberately out of scope.

## Setup
- Worktree `C:/Users/shuff/Documents/GitHub/reSHape/.worktrees/build123d-fork`, branch
  `feature/build123d-cadkhana`. Run from worktree root. Conda env `khana` (py3.13). Prefix `PYTHONUTF8=1`.
- Python `C:/Users/shuff/miniconda3/envs/khana/python.exe`, khana `…/khana/Scripts/khana.exe`.
- **Build:** `khana build spike/bezel.py` (and `spike/flange.py`).
- **Per-feature gate (PRIMARY):** `python spike/parity_features.py` → table + `dash/parity.json` (9/9).
- **Global Hausdorff (secondary):** `python spike/gate_bezel.py` (bezel) ; `gate_hausdorff.py <src> <reb>` (flange).
- **Dashboard:** serve spike/ then `http://127.0.0.1:8765/dash/` (Heatmap / Overlay / Split,
  Edges toggle, ⬇STEP, click drawing to enlarge, Feature-parity 9/9 panel). Regen:
  `python spike/make_dashboard.py`. Server: `python -m http.server 8765 --directory <abs>/spike`.
  Hard-refresh (Ctrl+Shift+R) after HTML edits — it caches. Browser scripting hook: `window.dash`.

## Bezel model (`spike/bezel.py`) — env-tunable knobs
`MERIDIAN` breakpoints (rim/shoulder/wall/bore-leadin); `BEZEL_PITCH=11.8` (source ~11.75);
`BEZEL_Z0_RIB=14/Z1_RIB=58/END_FIN=fade` (thread span: full crest z18-51, fades buried);
`BEZEL_THREAD_PHASE=26` (thread start rel. tabs — aligns tabs+thread together);
`BEZEL_TAB_IN_R/PEAK_R/Z0/ZAPEX/Z1/LEN` (triangular tabs); thread root embedded ROOT-0.5 (avoid
coincident-face boolean). Tabs 4× @ 0/90/180/270; flange has 4 matching receiving notches.

## Gotchas (don't relearn)
- bd_warehouse `Thread` = multi-solid compound → fuse via `.fuse()` per `.solids()` (not `+`/Mode.ADD).
- A `revolve` BuildPart `.part` is a Compound whose `.fuse` returns a ShapeList → use
  `bodyB.part.solids()[0]` (a single Solid) so the fuse chain works.
- NEVER boolean on a coincident face (coplanar/cocylindrical → invalid/empty solid). Embed
  features slightly, or clip at a non-coincident z (e.g. 57.0 not 56.9).
- khana `out=` resolves relative to the SCRIPT dir, but `export_step` is relative to CWD →
  anchor exports to `os.path.dirname(__file__)` (see `OUT`/`stage()` in bezel.py).
- trimesh `closest_point` is slow + python buffers stdout → run measurement scripts with `python -u`,
  few samples; long sweeps in background + Monitor.
- PARAMETRIC ONLY: lines/arcs/parametric-splines revolved/swept OK; frozen NURBS/point-cloud
  surface fits and tessellated-triangle approximations BANNED.

## Tool research verdict (for the engine)
Classical pipeline (pyRANSAC-3D for cone/cylinder/axis + custom scipy helix fit + scipy line/arc
on the meridian) is the path. CADFit (arXiv 2605.01171, github.com/ghadinehme/CADFit) does editable
revolve+extrude/cut (body+tabs) but NO helix — optional cross-check only. CAD-Recode weak revolve.
Point2CAD = frozen surfaces (skip). The helix-fit we already have is the irreplaceable custom piece.

## First steps on resume
1. `python spike/parity_features.py` — confirm 9/9 still green (sanity).
2. Scaffold `spike/reverse_engineer.py`: load mesh → axis → off-lug meridian → emit a revolve body
   script; verify it reproduces the bezel body. Then add thread + tabs. Gate with parity_features.
3. Decide the emitted-script format (a build123d .py like bezel.py, parameterized).
