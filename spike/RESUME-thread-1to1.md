# Resume prompt — close the bezel thread to 1:1

Continue the twistlock parametric rebuild (build123d + bd_warehouse + cad-khana). The parts are
~96% within 1mm of source and feature-complete. The ONLY remaining >1mm residual is the bezel
**upper thread (z36-53)** — a helix PHASE mismatch (crest radius already matches ~71.5). Goal:
drive that last ~4% red to green on the dashboard heatmap.

READ FIRST: `spike/HANDOFF.md`, and memory files `twistlock-1to1-scan-limited.md`,
`build123d-cadkhana-fork.md`, `parametric-only-no-freeform.md`. The key finding: the thread
crest can't be tracked from the current scan (even the clean rebuild mis-measures pitch), so
1:1 on the thread is bounded by SCAN RESOLUTION, not the model.

SETUP: worktree `.worktrees/build123d-fork` (branch `feature/build123d-cadkhana`). Env conda
`khana` (py3.13). Always prefix `PYTHONUTF8=1`. Python `C:/Users/shuff/miniconda3/envs/khana/python.exe`,
khana `C:/Users/shuff/miniconda3/envs/khana/Scripts/khana.exe`. Run from the worktree root.
- Build:  `khana build spike/bezel.py`  /  `khana build spike/flange.py`
- Gate:   `python spike/gate_bezel.py`  (bezel rms 0.567% now) ; `python spike/gate_hausdorff.py spike/source_flange.stl spike/outputs_flange/assembly.stl` (flange rms 0.146%)
- Dashboard: serve `spike/` then open `http://127.0.0.1:8765/dash/` (heatmap = source colored by
  deviation; red = uncaptured). Regenerate with `python spike/make_dashboard.py`.
  Server: `python -m http.server 8765 --directory <abs path>/spike`.
- Feature tree: `python spike/extract_features.py` -> `spec_<part>.json` (auto-found bezel's
  4 lugs @ 0/90/180/270 + thread).
- CQ-editor (desktop, no URL): env `cqedit`; launch `cqedit/python.exe cqedit/Scripts/cq-editor-script.py spike/cq_parts.py`.

ON RESUME — REOPEN THE CQ-EDITOR GUI AND SHOW THE WORK IN IT (user wants to watch in the editor):
1. Relaunch CQ-editor (background processes die on clear). Open it with the part scripts visible.
2. Make `spike/cq_parts.py` show ALL parts + the BUILD STEPS, not just the final STEP. I.e.
   `show_object()` each stage with a name so the build sequence is visible in the Objects panel:
   bezel body -> +thread -> +lugs -> final, and flange plate -> +bore/groove -> +holes -> +notches
   (wrap build123d intermediates for CQ via `cadquery.Shape(stage.wrapped)`), plus `flange_rebuild`
   offset beside `bezel_rebuild`. Keep `bezel.py`/`flange.py` open as the build scripts.
3. After every `khana build`, hit Render in CQ-editor so the user sees the part regenerate live.

MY TASK THIS SESSION — pick whichever the user has data/patience for:

**(2) Higher-res rescan.** If the user drops a finer-resolution bezel scan in
`spike/source_bezel.stl` (overwrite it): re-run `extract_features.py` + `make_dashboard.py`,
then re-measure the thread helix (rate + start-phase) cleanly off the denser mesh, set the
bezel thread's rotation/pitch to match, rebuild + gate. Target: z36-53 band < 1mm, heatmap green.

**(3) Brute-force thread start-phase search.** The real degree of freedom is the thread's angular
phase RELATIVE TO the lugs (rotating the whole part doesn't help — the gate already phase-searches).
In `spike/bezel.py` the thread is `Pos(0,0,Z0_RIB)*Thread(...)`; add `* Rotation(0,0,phase)` to
the thread placement and sweep `phase` (coarse 0..360 step ~15deg, then refine), rebuilding +
gating the thread-zone Hausdorff each time; keep the phase that minimizes it. ~30s/build so script
a loop. Bounded by the same noisy scan — may only claw back ~1mm; report honestly if so.

GOTCHAS (don't relearn): bd_warehouse `Thread` is a 4-solid compound -> fuse via `.fuse()` per
sub-solid (`+`/`Mode.ADD`/`.intersect()` drop it). Use `end_finishes=("fade","fade")` (raw
overshoots; square's 4th sub-solid won't fuse). NEVER boolean-cut on an existing face plane
(coplanar -> invalid/non-watertight solid — that bug is why the overshoot `.cut()` was deleted).
`khana out=` resolves relative to the SCRIPT dir. PARAMETRIC ONLY — no freeform/NURBS fits.
Bayonet: bezel has 4 lugs (r74.5, z3-11) at 0/90/180/270; flange has 4 receiving notches (bore
r72->75) at the same angles (currently slightly over-cut; flange rms went 0.10%->0.146%, optional
to refine). Verify with the gate + heatmap before claiming any improvement.
