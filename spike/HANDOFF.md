# Handoff — twistlock parametric rebuild (build123d + cad-khana)

## Task
Continue pushing the twistlock rebuild toward **1:1 parity**. Every feature must be
**parametric** — NO freeform / point-cloud / NURBS-fit surfaces (that rule is why we left
the opencascade.js stack; its freeform patch "melted" the thread). Source is mechanical CAD.

## Where things are
- **Worktree:** `C:/Users/shuff/Documents/GitHub/reSHape/.worktrees/build123d-fork`
  (branch `feature/build123d-cadkhana`). Do ALL work here. Run commands from this dir.
- **Env:** conda env `khana` (Python 3.13 — cad-khana requires >=3.13).
  - Python: `C:/Users/shuff/miniconda3/envs/khana/python.exe`
  - khana CLI: `C:/Users/shuff/miniconda3/envs/khana/Scripts/khana.exe`
  - Installed: build123d 0.10.0, bd_warehouse, cad-khana (editable from `_cad-khana/`),
    trimesh[easy], shapely, matplotlib.
  - Always prefix runs with `PYTHONUTF8=1` (Windows cp1252 chokes on °/Δ).
- **cad-khana repo:** cloned at `_cad-khana/` (its SKILL.md describes the flow).

## Files (all under `spike/`)
- `bezel.py` — part 1 (round threaded ring) as a khana script. `khana build spike/bezel.py`.
- `flange.py` — part 3 (square mounting plate) as a khana script.
- Sources: `source_bezel.stl`, `source_flange.stl`, `source_twistlock.stl` (full 2-body).
- Parity gates (OURS — khana does NOT compare to a source mesh):
  - `gate_hausdorff.py <src> <reb>` — bidirectional Hausdorff, for origin-aligned parts (flange).
  - `gate_bezel.py` — centers + phase-searches rotation, then Hausdorff (bezel).
- Visuals: `compare_all.py` (2x2 source vs rebuild), `heatmap.py` (bezel dev colormap).
- Exports land in `spike/outputs_bezel/` and `spike/outputs_flange/` (`assembly.stl/.step`,
  `mechanism.json`, `<name>-printability.json`, `views/*.png` from `khana draw`).

## Current parity (baseline before the 1:1 push)
- **Flange: rms 0.101% / p95 0.242%, bbox exact (158.98x158.99x8.68).** ~1:1 already.
  max 1.4% is the bore groove/notch detail (approximated).
- **Bezel: rms 0.563% / p95 1.484%, bbox matched (148.97 vs 149.07).** Feature parity PASSES.
  NOW **valid + watertight** (was invalid). FIX (2026-06-17): the thread `Thread(...)` uses
  `end_finishes=("fade","fade")` and the old `part.cut(Cylinder @ z=56.9)` overshoot trim is
  DELETED. Root cause of the old invalid solid: that cut plane was COPLANAR with the lip top
  face -> OCCT boolean made a non-watertight solid (cutting at any non-coincident z was fine).
  fade keeps the rib inside z19..53 (no overshoot to trim) AND adds the source thread runout,
  so validity + parity both improved. ("square" rejected: its 4th thread sub-solid won't fuse.)

## Measured source params (don't re-measure unless verifying)
- **Bezel (part 1):** ring, bbox 149.07 x 149.07 x 56.94, axis Z, source center xy
  (169.96, 240.49). Flared RIM r71.5->74.5 over z0..17; sharp step to thin THREAD WALL
  (valley r65.5) z17..53; LIP to z56.9; BORE r64. Helical thread: crest r71.5, root r65.5,
  pitch 11.8, LEFT-hand, rib z19..53 (rate -30.7 deg/mm). Has embossed "alarm.com" text +
  a small bottom tab (both UNMODELED).
- **Flange (part 3):** square plate 158.98 x 158.99 x 8.68, R20 corner fillets, central bore
  r72 with a groove to r74.5 in the upper half, 4x r2.54 corner through-holes at (+-66,+-66)
  with r5.14 top counterbore. Bore also has 4 vertical notches (UNMODELED) + the groove is
  approximated.

## CRITICAL build123d/bd_warehouse gotchas (these cost ~10 iterations — do not relearn)
1. **bd_warehouse `Thread` is a MULTI-SOLID compound (4 solids).** `+` operator, in-context
   `Mode.ADD`, and `.intersect()` ALL silently DROP it (return thread-only or empty). You MUST
   fuse via the **`.fuse()` METHOD**, per sub-solid:
   `part = body; for s in thread.solids(): part = part.fuse(s)` -> single solid.
2. The thread's geometry **overshoots its `length`** by ~1.5*pitch (both ends). Clip with
   `.cut()` (a tall cylinder above the top) — NOT `.intersect()`.
3. `khana` `out=` resolves **relative to the SCRIPT dir** -> use `out="outputs_bezel"`, not
   `out="spike/outputs_bezel"`. `CheckResult` has `.diagnostics`(.status/.exports), not `.status`.
4. numpy 2.x removed `ndarray.ptp()` -> use `np.ptp(arr)`.
5. `khana draw spike/X.py --view iso_ne,front --format png` -> `outputs_X/views/*.png`.

## Next steps (1:1 push, by payoff — heatmap shows where error lives)
The bezel deviation heatmap (`spike/heatmap.png`): body wall is blue (<0.5mm); the RED (2-3mm)
is the **rim top/bottom edges** (my linear cone flare vs the source's curved rim) = biggest
win. Then GREEN (~1mm) thread flanks = **thread runout** (bd_warehouse `end_finishes="fade"`)
+ asymmetric tooth. Then the **embossed text** + **bottom tab** (localized). For the flange:
the **bore groove profile** + **4 bore notches**.
Order: (1) bezel rim profile, (2) thread runout/fade, (3) tab, (4) embossed text,
(5) flange bore notches+groove. Re-gate after each; aim rms < ~0.3%.

## Engineering drawing set (target spec) — added 2026-06-17
Full multi-page, fully-dimensioned drawing SET in title-block style (matches the user's
`image.png`): ortho multi-views + section/detail views + dims/callouts + thread spec + BOM +
parity table + shaded isometrics. Geometry is the measured PARAMS (the target); isometrics
are shaded renders of the rebuild STLs. Generated by `spike/sketch_render.py` (pure
matplotlib + trimesh, no new deps):
- `spike/twistlock_drawings.pdf` — 5-page set, PLUS one PNG per page:
  1. `sheet1_assembly.png` — assembled + exploded ISO, BOM, parity-vs-source table, notes.
  2. `sheet2_bezel_views.png` — TOP / FRONT(LH thread) / SECTION A-A / ISO, datum A, dims.
  3. `sheet3_bezel_detail.png` — DETAIL B thread form (4:1) + DETAIL C rim (2:1) +
     thread-spec table + body-param table.
  4. `sheet4_flange_views.png` — TOP / SECTION D-D / RIGHT-SIDE / ISO, datum B, dims.
  5. `sheet5_flange_detail.png` — DETAIL E hole/c'bore (3:1) + F bore-groove (3:1) +
     G corner fillet (2:1) + flange-param table.
Regenerate: `PYTHONUTF8=1 .../python.exe spike/sketch_render.py`.
View rebuild+source together: start `python -m ocp_vscode --port 3939`, then
`python spike/view_assembly.py` (bezel+flange coaxial at origin; source mesh offset +200 X).

### Drawing views depict the SOURCE SCAN (done 2026-06-17)
Per user: the drawings must show the SOURCE part, not the rebuild. So every view in
`spike/sketch_render.py` is built from the source meshes (`source_bezel.stl` /
`source_flange.stl`), centred (XY centre -> origin, base -> z=0) to match the dimension frame:
- ORTHO views (top/front/side): `mesh_lines()` = silhouette + sharp-crease edge projection
  (trimesh `face_adjacency`), drawn via matplotlib `LineCollection`. Shows the REAL thread,
  embossed "alarm.com" text, bottom tab, true rim curve, bore notches.
- SECTIONS A-A / D-D: `mesh_section()` = real `trimesh.section(plane y=0)` cut profile, hatched.
- ISOMETRICS: shaded `render_meshes()` of the source mesh (two-sided lighting — scan normals
  are inconsistent, so `0.55 + 0.45*|n.L|` avoids black back-faces).
- Dimensions/datums/title block stay matplotlib, from measured nominals (the source spec).
Output: `spike/twistlock_drawings.pdf` (or `.v2.pdf` if the canonical is open in a viewer) +
`spike/sheet{1..5}_*.png`. Reviewed by a subagent for collisions/legibility; renders were too
dark and table fonts too small -> both fixed. (The earlier build123d HLR-of-rebuild approach
was removed because it depicted the rebuild, not the source.)

## How to build + gate (verify before claiming anything)
```
cd C:/Users/shuff/Documents/GitHub/reSHape/.worktrees/build123d-fork
PYTHONUTF8=1 C:/Users/shuff/miniconda3/envs/khana/Scripts/khana.exe build spike/bezel.py
PYTHONUTF8=1 C:/Users/shuff/miniconda3/envs/khana/python.exe spike/gate_bezel.py
PYTHONUTF8=1 C:/Users/shuff/miniconda3/envs/khana/python.exe spike/gate_hausdorff.py spike/source_flange.stl spike/outputs_flange/assembly.stl
```
Memory file `build123d-cadkhana-fork.md` has the same facts. The abandoned occt branch
(`feature/occt-jscad-fork`) is left intact/recoverable — do not delete it.
