# Handoff — lofted DUCT, folded into reverse_engineer.py (body 1:1, 9/11; mouth deferred)

## Status (commit d95a9ea + json fix)
The 3rd part — `spike/source_intake.stl` (portable-AC intake adapter, 191x178x157, a thin-walled
transition duct: saddle+clip-ears+lip mouth -> circular port R75 top) — is now a **registered part type
in `reverse_engineer.py`**. The part-type LIBRARY routes all three:

    reverse_engineer.py <stl> -> classify_body -> {turned | prismatic | lofted}
      bezel  -> turned    -> 9/9
      flange -> prismatic -> 14/14
      duct   -> lofted    -> 9/11   (body 1:1; 2 fails = the bottom mouth/clip-ears)

`classify_body` discriminates by the outer-outline max/min radius RATIO VARIATION up the part:
lofted morphs (var~1.66) vs prismatic ~const 1.44 vs turned ~const 1.19.

## The lofted path (in reverse_engineer.py)
- `extract_lofted(m)`: 8 clean double-wall section levels (10%..99% of height); each cross-section ->
  `uniform_arcs` (K=32 fixed-fraction segments, arc if a circle fits within 0.7mm else line — analytic,
  no spline skin -> rule-clean); + top circle port R, wall thickness, bbox.
- `emit_lofted_script(P)`: bakes the section arc data, writes `reconstructed_duct.py` = loft(outer
  sections) - loft(inner sections) = a hollow duct (a straight skirt extends the lowest section to the
  base). Self-contained parametric build123d.
- `parity_duct.py`: per-feature gate (port R, wall, 6 body widths/heights up the loft, height, bbox X/Y).
- GATE 9/11: all 8 BODY features within ~0.5mm (port R 74.96 vs 74.99, wall, every body width/height) +
  overall height. The body duct IS 1:1.

## The 2 failing rows = the bottom MOUTH (the documented residual, like the bezel "alarm.com" text)
`Bbox X` (179 vs 191) and `Bbox Y` (163 vs 178) lag because the bottom mouth (z<~14) is NOT modeled —
a straight skirt stands in for it. Why it's hard (a SEPARATE sub-problem, not a tweak):
- Below z~14 the cross-section **OPENS** — the saddle's concave top dip becomes the mouth opening, so it
  stops being a closed double-wall (sections go 1/3/2 fragmented loops). The outer/inner loft can't
  represent an open profile.
- In that region live: the **saddle-horn flare** (shoulders rise to y=89 over z0-16), two **side
  clip-ears** (x->96 over z0-9), and a **sealing lip** (a separate inner ring at z5-12).
- These need an explicit open-mouth construction (open saddle walls + 2 ear extrudes + a lip
  revolve/loft), modeled like the bezel tabs / flange notches but on a lofted base.

## OCCT loft gotchas (field-tested)
- ThruSections needs CONSISTENT section structure: same edge count + consistent start/winding. Hence
  `uniform_arcs` (fixed K) + `_anchor` (rightmost point + CCW). Curvature-adaptive arcs (varying counts)
  WON'T loft.
- It's fragile: adding the z=14 section or going dense (18 levels) -> `BRep_API: command not done` or a
  self-intersecting blow-up (vol 2.8M). The stable set is the 8 levels in `DUCT_LEVELS_FRAC`.
- All parts write the SAME `outputs_reb/reb.stl`, so a later run overwrites it — run `parity_duct.py`
  standalone only right after a duct run, or trust the in-process gate.

## Run
- `PYTHONUTF8=1 python -u spike/reverse_engineer.py spike/source_intake.stl` -> classify -> emit
  `reconstructed_duct.py` -> build -> 9/11 gate. (Same entry point as bezel/flange.)
- Diagnostics: `intake_{views,sections,bottom,arcfit,3d}.png`, `duct_overlay.png`, `duct_proto.py`
  (standalone spike, superseded by the folded-in path).

## NEXT (to push 9/11 -> 11/11)
Model the open mouth: extract the open saddle mouth walls (z0-14) + the 2 clip-ears + the sealing lip
as explicit features unioned onto the lofted body. That closes bbox X/Y. The body is done.
