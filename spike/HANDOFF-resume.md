# HANDOFF — resume the reSHape duct reverse-engineering

Paste the PROMPT below into a fresh session. Everything it needs is in this file + the repo.

---

## PROMPT

You are continuing the **reSHape** reverse-engineering project (repo `C:\Users\shuff\Documents\GitHub\reSHape`,
branch `master`). `spike/reverse_engineer.py` ingests a scanned STL and emits a self-contained parametric
build123d script that rebuilds the part 1:1. It's a 3-part-type LIBRARY routed by `classify_body`:
- bezel  → turned    path → **9/9**   (`source_bezel.stl`)
- flange → prismatic path → **14/14**  (`source_flange.stl`)
- duct   → lofted    path → **11/11**  (`source_intake.stl`)  ← all recent work is here

### Current state (all committed, latest = `e93ff21`)
The intake **DUCT** is essentially solved:
- Whole-part area-sampled coverage **99.8% (src→reb) / 99.9% (reb→src)** both directions, p99 ~0.7mm,
  **max dev 2.58mm**, watertight single solid, **valid BREP/STEP**, gate **11/11**.
- The MOUTH is fully SMOOTH (no prism-stack shelves anywhere): every mouth wall is a ruled LOFT.
  - BODY = ruled loft of analytic arc/line annulus sections (z14.5+).
  - MOUTH features over their own consistent-topology z-range, fat outer-D minus inner-D:
    - TROUGH (floor U) + BASE (merged base ring) = full ruled loft, tip-anchored OPEN face arcs.
    - BIG-U (saddle+horns) = PAIRWISE ruled loft (full loft collapses on the horns); OUTER uses
      horn-LANDMARK resample (`resamp_horn`, anchors the 2 horns), INNER plain tip. Fine resolution
      (Na55/Nb95) → smooth saddle.
    - EARS (bayonet lugs) = thin fins capped at the big-U bottom (`amount=max(6.0-z,1.5)`).
  - Features weld onto the body via straight burial caps (base→z5, trough/big-U→z17); `weld()` =
    fuse-pieces-that-connect + defer/retry. ONE `OUTER.cut(INNER)`, iterative ear fuse, ShapeFix.
- Bezel 9/9, flange 14/14 unchanged.

### What was fixed recently (newest first) — read RESUME-duct.md UPDATES 19–24 for the full story
- U24 `e93ff21`: the bayonet-ear "fish-scale" shingles were **DASH WebGL z-fighting, not geometry**
  (camera near/far 0.1/8000 → bad depth precision on the thin overlapping wall faces). Fixed in
  `spike/dash/index.html`: `WebGLRenderer({logarithmicDepthBuffer:true})` + camera near 1 / far 4000.
  Geometry verified clean via VTK offscreen renders.
- U23 `420566b`: capped ear fins at the big-U bottom so they don't plow up into the saddle.
- U22 `a0a79b0`: finer big-U pair-loft (pair-loft tolerates fine resample where the full loft chokes) →
  smooth saddle/lip; body lowest annulus dropped to z14.5 to bury the body-bottom seam (was 9 open edges).
- U21 `86c057f`: front-lip mangling was the BASE cap (`MOUTH_BASE_ZTOP`) overshooting the catch region →
  set 5.0→4.0.
- U19/U20 `2095469`/`62072fc`: killed the prism-stack shelves (the original task) — trough/base loft +
  big-U pairwise loft; FULL-float-precision baking (`%.17g`) so `OUTER.cut(INNER)` doesn't degenerate;
  boundary-vertex weld (0.1mm) to close the ear↔horn knife-edge sliver.

### Known residuals (sub-0.5%, optional — the duct is dimensionally correct + valid STEP)
1. **~55 sub-0.25mm coincident face FOLDS** at the mouth feature junctions (vs source's 7), inherent to the
   discrete-feature **overlap-fuse** (every feature overlaps its neighbour to weld). They are the cause of
   the dash z-fighting (now hidden by the renderer fix) but are NOT a dimensional defect. To remove them in
   GEOMETRY you'd restructure the mouth into NON-overlapping abutting features (big change) — deferred.
2. **Big-U horn-loft coarseness**: mouth p99 ~0.85mm at the saddle horns; could push finer if the pair-loft
   stays robust.
3. **z3 base↔trough transition band**: a ~1mm band at the open↔closed topology change; small.
4. The bayonet CATCH hook is reproduced via the trough loop (not an explicit primitive); fine at current tol.

### Build / gate / env
- Env: `source ~/miniconda3/etc/profile.d/conda.sh && conda activate b123d` (build123d 0.10, trimesh,
  shapely, OCP, vtk).
- Build+gate the duct: `PYTHONUTF8=1 python -u spike/reverse_engineer.py spike/source_intake.stl`
  → classify lofted → emit `spike/reconstructed_duct.py` → build → auto-gate 11/11. ~90s. Prints
  `[reb] valid=… watertight=…` and `N/11 features within tolerance`.
- Faster mouth iteration: `PYTHONUTF8=1 python -u spike/mouth_smooth.py` (standalone spike, same method,
  writes `outputs_reb/_msm.stl`, prints both-direction coverage). Fold proven changes back into
  reverse_engineer.py's `extract_lofted` + `emit_lofted_script`.
- Bezel/flange (regression check): `… reverse_engineer.py spike/source_bezel.stl` (9/9),
  `… spike/source_flange.stl` (14/14).

### Measurement protocol (the honest gate)
Area-sample BOTH surfaces (`trimesh.sample.sample_surface`), distance BOTH directions, base-z aligned
(translate min-z→0, xy bbox-mean). cov@1mm + p99 per z-band. NEVER `to_2D`, NEVER vertex-coverage.
Mouth band = z0–14; body = z14+. For VISUAL/render artifacts use VTK offscreen (pyglet is NOT installed;
matplotlib 3D is too poor) — see the U24 VTK snippet pattern.

### Dash (visual QA — how the user reviews)
- Serve: `python -m http.server 8765` from `spike/`; open `http://127.0.0.1:8765/dash/index.html`.
- After a rebuild: `python spike/_refresh_duct_dash.py` — it now cp's `outputs_reb/reb.stl`→`duct.stl`,
  regenerates the GLBs, and patches `data.json` (auto-polled every 3s; GLBs cache-busted by `?v=version`).
- The user QAs in **Split** view (Source vs Rebuild) and zooms the bottom mouth/lip. "Edges" toggles wireframe.

### GOTCHAS (field-tested)
- All parts write the SAME `outputs_reb/reb.stl` → run the DUCT LAST before reading reb.stl / refreshing dash.
- Kill stray python between OCCT builds if one hangs (`taskkill //F //IM python.exe`) — but that also kills
  the dash http.server, so restart it. Stacked background python processes cause slow/contended builds.
- The emit MUST bake coords at full float precision (`%.17g`); 3dp → the cut returns the tool uncut (solid
  blob), 6dp → the cut HANGS.
- browser-harness tends to attach to the USER'S ACTIVE TAB (it grabbed their ZimaOS/immich terminal twice).
  Use `new_tab(...)`, verify `page_info()['url']` contains `8765` before acting, and prefer VTK offscreen for
  geometry QA. Don't reload/orbit their tabs.
- `outputs_reb/*` is gitignored; `spike/_*.stl`, `_*.log`, `_vtk_*.png` are scratch (delete freely).

### Read first
`spike/RESUME-duct.md` (UPDATES 19–24 = the full mouth-smoothing + z-fight history),
`spike/reverse_engineer.py` (`extract_lofted` + `emit_lofted_script`; the loft helpers `resamp_tip/_horn`,
`pair_loft`, `build_feature`, `weld`, `fcut`, `MOUTH_*` / `MOUTH_BASE_ZTOP` constants),
`spike/mouth_smooth.py` (the standalone spike), `spike/REBUILD-METHODOLOGY.md` (general playbook).

### If asked to push further
Pick a residual above. The highest-value visual one is #1 (geometry-level removal of the coincident folds via
a non-overlapping mouth decomposition) — but only if the user wants a perfectly fold-free STEP; the model is
already dimensionally 1:1 and the dash renders clean. Validate any change with: area coverage both dirs
≥99.5%/p99<1mm, watertight 0 open edges, 11/11, bezel 9/9 + flange 14/14 unchanged, and a VTK render of the
mouth (no scales) — then refresh the dash and commit (do NOT commit unrelated working-tree changes in
`reshape/` or `tests/`).
