# Resume — generalize the twistlock parametric rebuild into a reusable engine

## Where things stand (committed `98deebc` on `feature/build123d-cadkhana`)
The **bezel is a validated 1:1 reference**: it passes a **per-feature parity gate 9/9**
(`spike/parity_features.py`) and the dashboard heatmap is green. The breakthrough this
session: the body is now a **REVOLVE of the measured meridian cross-section**, not a stack of
guessed primitives — this fixed the long-standing "curved rim" complaint (the rim is a cone
r71.5→73.5 over z0–12 then a FLAT shoulder to z17, NOT a straight cone to 74.5) and removed a
phantom r66 "lip" (the wall runs to the top at root radius; the r66 at z53–56 is just thread runout).

**The user's standing goal (their words): "as long as I can give you any part and you can
replicate the process, I'm OK with it."** They chose: finish the bezel as the reference, THEN
generalize. The body+phases are 1:1 (9/9 gate), BUT the user explicitly wants the **thread tooth
and tabs** fixed too — the overlay still shows them off (sharp prism tabs, symmetric vs asymmetric
tooth). So: **PHASE 1 = finish tooth + tabs (required), PHASE 2 = generalize.** Only the embossed
text is deferred.

## PHASE 1 (REQUIRED — do this FIRST) — finish the thread tooth + tabs to visual 1:1
The per-feature gate is 9/9, BUT the overlay still shows real deviations the user wants fixed
before generalizing. The tooth and tabs are NOT optional. Only the embossed text is deferred.
- **Thread tooth (required):** replace the bd_warehouse symmetric trapezoid `Thread` with a swept
  MEASURED asymmetric tooth. Source tooth (unwrapped, median over turns): flat root r65.5 (~3mm)
  → gentle rising flank to crest r71.3 (~3.5mm) → narrow crest flat (~0.7mm) → steeper falling
  flank (~2.5mm) back to root; one pitch = 11.8 (source helix rate ~11.75, LEFT-hand). Build a
  closed 5–6 point sketch in the (radial,z) plane (optional ≥0.3mm crest/root fillets = analytic),
  sweep along a left-hand `Helix(pitch=11.8, height=Z1-Z0, radius=wall)`. Embed the root slightly
  inside the wall (no coincident-face boolean). Clip overshoot non-coplanar at z57.0 (NOT 56.9).
  Keep `THREAD_PHASE=26`. Re-measure the unwrapped tooth (see `dbg_thread_overlay.py`) until the
  source/rebuild flanks overlay within ~0.2mm and the z18-22 + z47-52 bands drop <1mm.
  FALLBACK (if the asymmetric sweep is fiddly/invalid in OCCT): a SYMMETRIC custom sweep with the
  correct crest/root widths still beats bd_warehouse because you control the end condition (no fade).
- **Tabs (required):** the triangular prisms read as sharp fins; the source tabs are blended bumps.
  Sweep the tab profile along a short ARC (so it follows the cylinder tangentially, not a flat
  chord) and `fillet` the edges where the tab meets the body (~0.5–1mm, analytic/parametric) so it
  reads as a rounded bump. Keep 4× @ 0/90/180/270, peak r~74.6, z4–8, asymmetric apex (rise z3.5→6,
  fall 6→8). Verify: tab-zone overlay shows rounded shoulders, no sharp prism faces.
- **Embossed "alarm.com" text + bottom tab:** DEFERRED (cosmetic, unmodeled — OK to leave).
After Phase 1, re-run `parity_features.py` (stay 9/9) AND visually confirm the Overlay/Split panes.

## PHASE 2 — GENERALIZE: build `spike/reverse_engineer.py`  (do AFTER Phase 1)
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

## Setup
- Worktree `C:/Users/shuff/Documents/GitHub/reSHape/.worktrees/build123d-fork`, branch
  `feature/build123d-cadkhana`. Run from worktree root. Conda env `khana` (py3.13). Prefix `PYTHONUTF8=1`.
- Python `C:/Users/shuff/miniconda3/envs/khana/python.exe`, khana `…/khana/Scripts/khana.exe`.
- **Build:** `khana build spike/bezel.py` (and `spike/flange.py`).
- **Per-feature gate (PRIMARY):** `python spike/parity_features.py` → table + `dash/parity.json` (9/9).
- **Global Hausdorff (secondary):** `python spike/gate_bezel.py` (bezel) ; `gate_hausdorff.py <src> <reb>` (flange).
- **Dashboard:** serve spike/ then `http://127.0.0.1:8765/dash/` (5 view modes — Heatmap / Overlay /
  Split / Blink / Slice — Edges toggle, ⬇STEP, click drawing to enlarge, Feature-parity 9/9 panel).
  Regen: `python spike/make_dashboard.py`. Server: `python -m http.server 8765 --directory <abs>/spike`.
  Hard-refresh (Ctrl+Shift+R) after HTML edits — it caches. Browser scripting hook: `window.dash`.

## Feedback analysis — catching & fixing errors (the dashboard loop)
The build→gate→LOOK→fix loop lives in the dashboard. The gate (`parity_features.py`) says PASS/FAIL
per feature; the dashboard says WHERE and WHAT so you can fix it. Five view modes, in order of how
they're used to hunt a deviation down:
- **Heatmap + Pins** — the source mesh colored by deviation (green = captured, red = miss) is the
  completeness gate, made visual. **Pins**: red markers with mm labels sit on the worst-deviation
  spots (top-6, spatially spread so they land on 6 *different* misses, not 6 corners of one patch),
  drawn `depthTest:false` so they show THROUGH the mesh — no orbiting to hunt for red. Hotspot coords
  come from the `d_src` (source→rebuild) distances `make_dashboard.py` already computes; they emit to
  `dash/data.json` and the viewer pins them in the centered-source frame. First glance: "is anything
  red, and where."
- **Blink** — flips source↔rebuild at ONE fixed camera every 650 ms; a center badge names the current
  frame. The eye catches any shift automatically (the Pluto-discovery "blink comparator" trick) —
  best for spotting a small uniform offset (a phase/clock/scale error) that Split hides because your
  eye can't register the two side-by-side parts at sub-mm.
- **Slice** — a clipping-plane cutter (Height-Z / X / Y axis buttons + a slider) that shows the
  source-vs-rebuild CROSS-SECTION profile at any cut, with a live "cut at … mm" readout. This is the
  decisive tool for a feature whose error is in its *profile* (it's what pinned the tab fix: the
  buried-base pinch and the z3.5 kink were only obvious in section — see `capture_tab_section.py`,
  the headless twin of Slice). When a feature "looks almost right," slice through it.
- **Overlay** (rebuild solid + source orange feature-edges) and **Split** (side-by-side, synced
  camera) — for confirming a fix and reading overall agreement once the heatmap is green.
Headless analogues (for measuring, not just looking): `analyze_tab.py` (heightfield), `overlay_tab.py`
+ `capture_tab_section.py` (section overlays), `measure_tooth.py` (unwrapped thread tooth),
`dbg_thread_overlay.py` (crest alignment). Rule that held all session: **the gate can pass while a
feature still looks wrong — always LOOK (heatmap→pins→blink→slice) before declaring 1:1.**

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
2. **PHASE 1 first:** swept asymmetric thread tooth (replace bd_warehouse), then arc-swept +
   filleted tabs. Rebuild + re-gate (`parity_features.py` stays 9/9) AND verify the dashboard
   Overlay/Split show the tooth flanks + blended tabs matching (the user checks the overlay).
3. **PHASE 2 (only after Phase 1 looks right):** scaffold `spike/reverse_engineer.py` — load mesh
   → axis → off-lug meridian → emit a revolve body; verify it reproduces the bezel body; then add
   thread + tabs; gate with parity_features. Emitted format = a parameterized build123d .py like bezel.py.
