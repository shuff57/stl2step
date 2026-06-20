# HANDOFF — smooth the duct bottom-lip / mouth (kill the stacked-prism shelves)

Paste the "PROMPT" section below into a fresh session. Everything it needs is in this file + the repo.

---

## PROMPT

You are continuing the reSHape reverse-engineering project (repo: `C:\Users\shuff\Documents\GitHub\reSHape`,
branch `master`). `reverse_engineer.py` ingests a scanned STL and emits a parametric build123d script that
rebuilds the part 1:1. Three parts are solved: bezel (turned, 9/9), flange (prismatic, 14/14), intake DUCT
(lofted + open mouth, 11/11). The duct currently passes: area-sampled coverage 99.66% both directions,
watertight, 1:1 gate PASS.

**YOUR TASK: rebuild the duct's BOTTOM-LIP / MOUTH region SMOOTHLY. It currently violates the protocol —
the mouth walls (trough floor, sealing lip, bayonet base) are built as STACKED EXTRUDE PRISMS (one ~1 mm
slab per z-level), so the surface has visible horizontal SHELVES / staircase steps. The protocol is
parametric-and-smooth: no staircasing (chamfers are cones, surfaces are continuous). Make the mouth walls
smooth in z while keeping watertight, the discrete bayonet features crisp, and the gate green.**

### Where the shelves come from (read the code first)
`spike/reverse_engineer.py`:
- `extract_lofted(m)` — emits BODY annulus arc-sections (loft, smooth) + MOUTH data:
  - `strad` = per-z (z, dz, outer-D, inner-D) for the x=0-straddling walls (trough / big-U / merged base),
    split at the 2 curvature wall-caps (`_wall_caps` / `_split_caps`).
  - `ears_*` = the 2 bayonet ear lugs.
- `emit_lofted_script(P, out)` — writes the self-contained `spike/reconstructed_duct.py` which:
  - lofts `body_outer` / `body_inner` (SMOOTH), then EXTRUDES each `strad` outer-D/inner-D as a fat prism
    slab, fuses them all, `OUTER.cut(INNER)`, fuses the ear prisms, ShapeFix. **The per-slab EXTRUDES are
    the shelves** — each slab is prismatic over its dz, so the profile change between slabs shows as a step.

So the body is smooth (it's a loft); the MOUTH is a prism stack. Convert the mouth from extrude-stack to a
SMOOTH construction.

### The hard walls (already proven — do NOT just retry these)
- A single LOFT across the whole mouth FAILS (`BRep_API: command not done`): the section TOPOLOGY changes up
  z — merged-1-loop (z0–2) → trough + 2 ears (z3–4) → trough + big-U (z6–12) → closed annulus (z13+). You
  cannot loft 1↔3↔2 loops. (Map it with `spike/probe_feat.py`.)
- The OUTER/INNER multi-fuse `a.fuse(b,c,…)` blows up past ~25 prisms (collapses to a ~2.7k-vol fragment);
  batched/sequential compound-fuse only CONCATENATES (doesn't weld). So you can't just add many thin slabs.
- Thin-ribbon lofts and dense (0.5 mm) prism stacks were tried and are dead ends (see RESUME-duct.md).

### The most promising direction (per-feature SMOOTH loft)
Each FEATURE has CONSISTENT topology over its OWN z-range, so loft per feature (few booleans, smooth):
- trough outer-D loft (z0→13) − trough inner-D loft  → smooth trough wall
- big-U outer-D loft (z6→14) − big-U inner-D loft     → smooth upper saddle
- each ear: loft its z-ribbons (z3→5) + small extrude weld-caps to bridge base & big-U
- merged base (z0–2): one short feature
- fuse the few feature-solids onto the body (ITERATIVE fuse, keep the largest real solid — multi-fuse blows up)
The fat outer-D / inner-D are single closed loops per z → they loft (the body lofts; thin ribbons don't).
CRITICAL for loft: consistent vertex COUNT + ROTATION-MINIMIZING correspondence between levels (roll each
level to best-match the previous; a fixed extreme-point anchor JUMPS on the mirrored/saddle loops → twist →
"command not done"). The right ear lofted fine; the left failed on a fixed max-y anchor — rotation-min fixes it.
The sealing LIP (inner ring at the trough floor) may need to be its own swept ring.

You have latitude to find a better approach (you build with scripts — your decomposition can differ from a
human's). Other ideas if loft resists: BRepOffsetAPI_ThruSections with explicit correspondence;
BRepOffsetAPI_MakePipeShell (sweep along a spine + guide curves); BRepOffsetAPI_MakeThickSolid on a sewn
mid-surface. Research the OCCT call before using it.

### Validate (all must hold)
- No visible shelves on the mouth walls (check the dash heatmap + a vertical section, `spike/diag_catch.py`,
  `spike/diag_ear3d.py`).
- AREA-sampled coverage (NOT vertex) both directions ≥ 99.5% @1mm; p99 < 1 mm; watertight (single component,
  0 boundary edges); feature gate 11/11.
- Bayonet ears + the catch hook stay crisp (don't smear them — that's the cardinal RE error).
- Lint bezel (9/9) and flange (14/14) unchanged (shared-extractor edits can regress them).
- The KNOWN residual to also improve: the bayonet CATCH hook at (±60,−45, z4–6) is chorded ~2–3 mm (a sharp
  molded tab). Consider modeling it as an explicit analytic notch/wedge primitive fused on, rather than
  hoping the resampled wall captures it.

### Run / env / gotchas
- Env: `source ~/miniconda3/etc/profile.d/conda.sh && conda activate b123d` (has build123d 0.10, trimesh, shapely, OCP).
- Build+gate: `PYTHONUTF8=1 python -u spike/reverse_engineer.py spike/source_intake.stl` → classify lofted →
  emit `reconstructed_duct.py` → build → auto-gate 11/11. ~90 s; if it times out >250 s the boolean blew up.
- Measure (the honest gate): sample BOTH surfaces by AREA (`trimesh.sample.sample_surface`), distance both
  directions, base-z aligned (translate min-z→0, xy bbox-mean), cov@1mm + p99 per z-band. NEVER `to_2D`,
  NEVER vertex-coverage (biased by the scan's dense tessellation at sharp edges — it read ~1% low).
- Dash: `python -m http.server 8765` from `spike/`, open `http://127.0.0.1:8765/dash/index.html`; refresh the
  duct tile with `python spike/_refresh_duct_dash.py` after a rebuild (it cp's reb→duct.stl + re-measures).
- GOTCHAS: all parts write the SAME `outputs_reb/reb.stl` → run the duct LAST before reading reb.stl.
  Kill stray python between OCCT builds (`taskkill //F //IM python.exe`) — BUT that also kills the dash
  server, so restart `python -m http.server 8765` after. `outputs_reb/*` is gitignored.

### Read these first
`spike/RESUME-duct.md` (UPDATE 15–18: full mouth history + every failed approach and why),
`spike/REBUILD-METHODOLOGY.md` (the general playbook — measure both-dir/area/raw-3D, segment-don't-skin,
boolean robustness, loft density + K, the area-vs-vertex metric lesson),
`spike/reverse_engineer.py` (extract_lofted + emit_lofted_script + MOUTH_Z/_split_caps/_wall_caps),
`spike/mouth_feat2.py` (standalone mouth spike — same method, faster to iterate than the full pipeline),
diagnostics: `probe_feat.py` (topology map), `diag_lower.py`, `diag_catch.py`, `diag_ear3d.py`, `diag_m6.py`.

When done: update RESUME-duct.md (new UPDATE), refresh the dash, commit (do NOT commit unrelated working-tree
changes in reshape/ or tests/), and report area-coverage both directions + watertight + 11/11 + bezel/flange lint.
