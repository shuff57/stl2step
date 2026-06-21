# Handoff — lofted DUCT: SMOOTH mouth, watertight, 11/11; mouth 99.8/99.9%, max dev 2.6mm

## ★ UPDATE 24 (2026-06-21) — the ear "scales" were DASH Z-FIGHTING, not geometry; fixed the renderer
User still saw stacked "scales" on the bayonet ear after UPDATE 23. Diagnosis: the GEOMETRY is correct
(VTK offscreen renders of reb.stl are clean; whole-part 99.8/99.9%, watertight, valid STEP) — the scales are
WebGL Z-FIGHTING in the dash three.js viewer. The dash camera was `PerspectiveCamera(40,1,0.1,8000)` — an
80000:1 near/far range -> terrible depth precision -> the duct's thin (2mm) overlapping wall faces at the
feature junctions flicker as shingles. The mesh has ~55 near-coincident parallel face pairs in the ear (vs
src 7) from the discrete-feature overlap-fuse (every feature overlaps its neighbour to weld), but they're
sub-0.25mm folds the renderer can't separate, NOT a real defect. FIX (spike/dash/index.html): WebGLRenderer
`logarithmicDepthBuffer:true` + camera near 0.1->1, far 8000->4000. The ears now render as smooth bands
matching the source (confirmed in the dash split view). Geometry/pipeline UNCHANGED (reverse_engineer.py not
touched this round). NOTE for future: the ~55 coincident folds are inherent to overlap-fuse; to remove them
in geometry (not just rendering) would need non-overlapping abutting features (a mouth restructure) — deferred
since the model is dimensionally correct and the STEP is valid.

## ★ UPDATE 23 (2026-06-21) — EAR "fish-scale" overlap fixed: cap the ear fins at the big-U bottom
User (close-up dash image) flagged stacked overlapping "scales" on the bayonet EAR. Cause: the ear fins
(full tall side-wall loop x70-96, extruded +2.25mm -> top z~7.3) PLOWED UP into the big-U saddle (z5.5+,
which already models the ear bulge to x94), and the ear bulge (x95.6) protrudes past big-U (x94.4) -> the
overlapping ear-prism + big-U surfaces show as roof-shingle scales. FIX: cap the ear extrude at the big-U
bottom -> `amount = max(6.0 - z, 1.5)` (top ~z6, only ~0.5mm weld overlap into big-U) so the ears own just
the z3-6 region they're needed for and the big-U owns the smooth saddle above. Ear overlap-zone (x>68,z4.5-9)
reb->src 100% cov / max 0.60mm (was the scale phantom); x-z ear-wall sections now match the source cleanly
(diag_earwall.png). Whole-part 99.8/99.9%, max dev 2.58mm, watertight valid 11/11. NOTE: ears CAN'T be removed
(reb->src mouth drops to 92.5% — they're load-bearing z3-5.5 where big-U doesn't reach). bezel/flange untouched.

## ★★ UPDATE 22 (2026-06-21) — FINER big-U pair-loft -> smooth saddle/lip; mouth 99.8/99.9%, max dev 3.6->2.6mm
User (reviewing the dash split view) flagged the bottom lip still imperfect — it was the BIG-U saddle wall
faceted from the COARSE horn-loft (Na15-22). KEY: big-U is now PAIR-loft (UPDATE 19), and pairwise lofts are
robust even at FINE resampling (Na50/Nb90 passed) — the coarse setting was only ever needed for the FULL loft.
So bump HORN to ((55,95),(45,80),(35,60),(22,38)) -> the saddle/lip is smooth and big-U OUTER vol 123656 ->
127639 (closer to true ~127k). The finer profile reopened the z15 body<->mouth seam (9 T-junction edges at
x±82); fixed by dropping the body's lowest annulus to z14.5 (body_z=[14.5,15.0]+...) so the mouth caps (->z17)
fully bury the body bottom rim. RESULT: MOUTH z0-14 cov@1mm 99.8%(src->reb)/99.9%(reb->src) p99 0.85 (was
99.5/99.3); whole-part 99.8/99.9%; dash cover 99.84%, MAX DEV 3.62->2.64mm; watertight valid BREP 11/11. The
trough floor lip itself was already ~100%/<1mm (the defect was the saddle, not the floor). bezel/flange untouched.

## UPDATE 21 (2026-06-20) — FRONT-LIP MANGLING FIXED: it was the BASE CAP overshooting the catch region

## ★★ UPDATE 21 (2026-06-20) — FRONT-LIP MANGLING FIXED: it was the BASE CAP overshooting the catch region
The front-lip mangling (UPDATE 20) was NOT the catch hook being hard to model — it was the BASE feature's
burial cap overshooting. The base (merged ring z0.5-2.5) capped straight up to z5 (`MOUTH_BASE_ZTOP`), so the
z2.5 base profile was extruded through z3-5 — right across the bayonet-catch region — where the real shape is
the trough+hook. That stale base profile cut a spurious diagonal panel across the catch (diag_catchhook.png).
FIX (one constant): MOUTH_BASE_ZTOP 5.0 -> 4.0 — the base now bridges JUST to the trough (z3.5, +0.5 overlap
to weld) instead of plowing through the catch. z4/5/6 catch now match the source exactly (diag_catch_fixed.png);
only a faint z3 residual remains (the base<->trough open<->closed transition, a 1mm band, inherent).
RESULT: MOUTH z0-14 cov@1mm 99.5%(src->reb)/99.3%(reb->src) p99 0.86/0.88 (was 98.8/98.3, p99 1.1/1.4);
whole-part 99.8% both, p99 0.73/0.79; watertight valid BREP (vol 175751); 11/11. The corner-preserving trough
resample (`resamp_corner`) + trough pair-loft were also TRIED and REGRESSED (dropped the lower trough segments)
-> reverted; the base-cap was the real cause. NEXT (sub-0.5% residuals): z3 transition band; the horn-loft
coarseness (mouth p99 ~0.9mm at the bigU horns).

## ★ UPDATE 20 (2026-06-20) — front-lip/bayonet-catch mangling = the last ~0.7%; approaches logged
After UPDATE 19 (all mouth walls lofted, no shelves), the user flagged the FRONT OF THE LIP still looks
mangled. Diagnosis (diag_lipwrinkle.png = reb vs src trough sections z0.5-13 overlaid; diag_lipfront.png):
- The trough U floor is clean and the trough chord TIPS are STABLE (x±61.7,y-45 across z — NOT jittering).
- The mangling is at x±62-70, y-45..-55, z3-6 = the BAYONET CATCH NOTCH region, where the EAR lug prisms +
  trough tip + big-U overlap messily. Source has a clean STEPPED notch there; reb approximates it.
- The EARS are the ONLY remaining prism feature (extruded fins, frozen ~z3.5 cross-section +2.25mm). The real
  lug is a z-varying contoured bump with the catch hook -> a frozen prism reads blocky/mangled at the front.
- Metric: FRONT band (y<-45,z<14) src->reb cov@1mm 99.0%, p99 1.0, max 1.5mm; whole-part 99.7%. So the last
  ~0.3-0.7% + the visual mangling both live in this bayonet-catch corner. NO separate sealing-lip ring exists
  in the source (1 loop with cy<-40 per z) — the trough IS the lip; don't add a lip feature.

APPROACHES for the last 0.7% (in priority order; the catch is the documented frontier from UPDATE 14):
1. LOFT THE EARS (kill the last prism): the ears exist as distinct non-straddle loops only z~2.5-4.5 (above
   that they merge into big-U). Loft the 2-3 ear levels (rotation-min correspondence; the right ear lofted
   before, left needs rotation-min not a fixed anchor) instead of extruding a frozen profile -> the lug
   contour follows z. Short z-range, so few sections.
2. EXPLICIT CATCH-HOOK NOTCH: model the bayonet catch at (±60,-45,z4-6, chorded ~2-3mm) as an analytic
   wedge/box primitive cut (or added) AFTER the trough/ear build, so it's crisp instead of emergent from
   overlapping fat solids. Half-model x>=0 + mirror (part is x-symmetric, symmetry median 0.10mm).
3. DENSER EAR/TRANSITION SECTIONS: the trough-tip<->ear<->big-U triple junction at z4-6 is under-sectioned;
   add z4.5/5.0 levels through the transition so the loft/weld has more to follow.
4. TROUGH-TIP CLIP: clip the trough loft tips inboard to a clean x (e.g. ±55) and let a lofted ear own the
   x55-78 bayonet zone, so the trough doesn't fight the ear in the messy corner.
Validate each vs the FRONT band metric above + diag_lipwrinkle.png (no splay at the tips) + crisp catch.

---

# Handoff — lofted DUCT: SMOOTH mouth (ALL walls lofted, no prism shelves), watertight, 11/11, p99<1mm

## ★★★ UPDATE 19 (2026-06-20) — MOUTH FULLY SMOOTH: every mouth wall LOFTED (no prism shelves anywhere); watertight
The mouth walls were stacked extrude-prisms (one ~1mm slab per z) -> visible horizontal SHELVES. Now EVERY
mouth feature is a ruled LOFT over its own consistent-topology z-range, folded into reverse_engineer.py
(`extract_lofted` + `emit_lofted_script`) and spiked in `spike/mouth_smooth.py`:
- TROUGH (floor U, opens up) + BASE (merged base ring) = one full ruled loft of their fat outer-D/inner-D
  OPEN face arcs. Each arc is split at the wall TIPS (extreme-y per x-side: `_tips`, +1 trough / -1 bigU) NOT
  curvature (`_wall_caps` grabbed a horn on bigU), kept OPEN + tip-anchored (right tip at index 0) so
  `poly_face(close=True)`'s chord lands on the SAME 2 vertices every level -> consistent correspondence, no
  twist. arc_face forces CCW (outer/inner are opposite ribbon halves -> opposite winding -> one lofts
  negative); reverse a negative-volume solid.
- BIG-U (upper saddle + horns) = PAIRWISE ruled loft (`pair_loft`): the full multi-section loft collapses on
  the sharp horns ("command not done" / half-volume). Lofting each CONSECUTIVE PAIR and fusing gives the SAME
  stepless piecewise-ruled surface but robust (each pair = 2 sections). KEY: OUTER uses HORN-LANDMARK resample
  (`resamp_horn`: anchor the 2 horns = max-y per x-side at fixed indices -> the ruled loft can't drift/cut the
  sharp corner); INNER has no sharp horns so plain TIP resample. A bad pair falls back to a 1mm prism for THAT
  pair only. This is what makes the visible side walls smooth (was the user's "stair-stepping is a strict no").
- Each feature gets a straight burial CAP up to its `ztop` (base->5 bridges the trough; trough/bigU->17 bury
  in the body annulus z15+) so the WELD connects. weld() = fuse-pieces-that-connect, defer+retry (NOT
  keep-largest, which silently dropped bigU). OUTER/INNER each weld to ONE solid; ONE OUTER.cut(INNER).
- EARS = solid fins fused on, RAW loop -> buffer(0) at build (resampling shifts the lug corners -> invalid
  BREP face), +2.25mm overlap into bigU (clean interpenetration weld; less -> sliver, more -> smears the lug).
- WATERTIGHT crux #1: bake coords at FULL float precision (`%.17g`). 3dp nudged OUTER/INNER faces into a
  boolean degeneracy (cut returns the tool uncut -> solid blob, 2/11); 6dp made the cut HANG. Full prec == the
  spike -> clean cut. #2: a degenerate knife-edge sliver where the ear meets the lofted big-U horn (3 coincident
  but unmerged verts) -> weld ONLY the boundary (open-edge) verts within 0.1mm (a global merge over-welds the
  fine curved-wall tessellation -> shreds it; mesh nondegenerate+fill_holes can't close it).
RESULT (area-sampled both dirs, base-z aligned): whole part cov@1mm 99.7% both, p99 0.77/0.82mm; MOUTH z0-14
cov@1mm 98.8/98.3%, p99 1.1/1.4mm (slightly softer than the prism's 99.1% — the cost of the coarse horn-loft,
worth it for stepless walls); watertight single component 0 boundary edges; VALID closed BREP/STEP (vol
175912). Gate 11/11. No shelves anywhere (diag_final_steps.png: smooth side-wall ramp; diag_shelfcheck.png:
smooth trough + crisp bayonet). bezel 9/9, flange 14/14 unchanged. `_refresh_duct_dash.py` now cp's reb->duct.stl
(it read a stale duct.stl before -> dash looked unchanged). Diags: spike/mouth_smooth.py, diag_steps2.png,
diag_final_steps.png.

---

## ★★★ UPDATE 18 (2026-06-20) — DUCT passes the 1:1 surface gate (p99<1mm); general playbook written
Whole part both directions: cov@1mm 99.66%, cov@0.5mm 96.9%, p99 0.79mm, max 3.40mm, watertight, 11/11.
Dash "1:1 gate" (p99<1mm) flipped FAIL->PASS. Three fixes this round (all in reverse_engineer.py):
1. CURVATURE wall-caps (`_wall_caps`) replace farthest-pair in `_split_caps`: the merged base loop split
   at eartip->floor (collapsed an ear) and big-U at the extremes (mis-split) -> z0-3 was 78% cov@2mm/9mm;
   now 100%/0.95mm. The single biggest lower-band fix. (User's "<33mm needs rebuild" was THIS.)
2. DUCT_LEVELS_FRAC 8->17 levels (dense through the saddle morph z14-63) + body uniform_arcs K 32->48
   (resolve the horn-tip corners @+-80,80): saddle shoulders ~4mm -> <1mm.
3. MOUTH_ZTOP 17->18.5: bury the top mouth-prism caps inside the (now K48) body annulus -> watertight.
Remaining residual is sharp feature-edge corners only (bayonet/horns, ~2-3mm, ~1% of surface) + the
unmodelled cosmetic top rim sub-mm. PLAYBOOK: spike/REBUILD-METHODOLOGY.md (the general "rebuild any part
to ~100%" doc: measure both-dir/per-band/raw-3D, segment-not-skin, topology-transition recipe, boolean
robustness, loft density + K, iterate-to-100% loop). flange 14/14, bezel 9/9 untouched.

---

# (prior) Handoff — lofted DUCT: BODY 1:1 + MOUTH SOLVED 1:1, FOLDED INTO reverse_engineer.py (11/11)

## ★★★ UPDATE 16 (2026-06-19) — folded into reverse_engineer.py; `reverse_engineer.py source_intake.stl` -> 11/11
The discrete-feature mouth (UPDATE 15) is now the lofted path's emit. `extract_lofted` extracts BODY arc
annulus sections (z>=15) + MOUTH discrete data: straddling walls (trough/bigU/base) as split_caps outer/inner
polylines + the 2 ear ribbons; `emit_lofted_script` emits a SELF-CONTAINED build (body O/I loft, fat
outer-D minus inner-D prisms, ear fins, ShapeFix) with all geometry baked. Run: `PYTHONUTF8=1 python -u
spike/reverse_engineer.py spike/source_intake.stl` -> classify lofted -> emit reconstructed_duct.py -> build
(valid solid vol 172307) -> **gate 11/11** (Bbox X delta -0.000, Bbox Y -0.019, wall/port/all body widths OK).
flange 14/14 untouched (re-confirmed). bezel turned-path extraction intact (classify->turned, pitch 11.746,
4 tabs, crest 71.41); its gate crashes on a PRE-EXISTING parity_features.py module-level read of
outputs_bezel/assembly.stl (a khana artifact) — NOT from this change. GOTCHA (documented): all parts write
the SAME outputs_reb/reb.stl, so run the duct LAST before using reb.stl (a flange/bezel run clobbers it).
KEY FIX vs the spike: the ear `fuse(*ears)` MULTI-fuse can blow the body to a tiny solid (OCCT multi-boolean
fragility) -> fuse ears ITERATIVELY keeping the largest real solid (applied in both emit + mouth_feat2.py).
SEAM now WATERTIGHT (UPDATE 17): the mesh is a single watertight manifold (boundary_edges=0, nonmanifold=0)
after (a) adding a z=15 body-loft level (lowest clean annulus) so the body extends deeper and (b) ZTOP=17 so
the mouth prisms bury deep into the body -> the seam fully welds (was 83->5->0 open edges). Worst points are
just sharp feature-edge corners (bayonet step @z2, ear tip @z9; p99 ~2mm, >3mm only 0.14-0.22% of surface).
Also fixed (UPDATE 17): parity_features.py crashed on `import` (module-level read of outputs_bezel/assembly.stl)
-> wrapped in gate(src,reb)+__main__ guard; main_turned now prints the bezel 9/9 gate. bezel 9/9, flange 14/14,
duct 11/11 all confirmed end-to-end.

---

# (prior) Handoff — lofted DUCT: BODY 1:1 + MOUTH SOLVED 1:1 (spike/mouth_feat2.py); transition cracked

## ★★★ UPDATE 15 (2026-06-19) — MOUTH SOLVED 1:1. The open<->closed transition is CRACKED. spike/mouth_feat2.py
The cardinal fix: **don't loft/skin across the open<->closed topology change — model the mouth as DISCRETE
features and FUSE.** Whole part is now 1:1 BOTH directions: src->reb & reb->src whole p95 0.60-0.73mm,
cov@2mm 99.0-99.5%; MOUTH z0-14 p95 2.72/1.10mm, cov 93.3/97.8% (was 3.5-5.3 / 80-86%); body unchanged
(0.06mm, 99.8%). Single VALID closed BREP solid (`final: valid=True`) -> valid STEP (`outputs_reb/_m6.step`).
Bayonet step + clean ear tips reproduced 1:1 at z=3 (`diag_m6_sec.png`). bezel(9/9)/flange(14/14) untouched
(reverse_engineer.py NOT modified; turned/prismatic paths don't use this).

HOW (the recipe that worked, after many that didn't):
- The mouth section TOPOLOGY (probe_feat.py): z0-2 ONE merged ribbon (trough+ears joined at base) ->
  z3-4 THREE loops (floor TROUGH + 2 EAR fins w/ bayonet step) -> z6-12 TWO (TROUGH + big-U upper saddle)
  -> z13+ closed ANNULUS (the body). EVERY prior loft/skin smeared across these = the cardinal RE error.
- Each thin section-ribbon IS a wall cross-section. Build per (z, loop), EXTRUDE (robust where loft
  'command not done's), fuse. NO loft ever spans the open<->closed change — the boolean union does the merge.
- Watertight needs FAT solids, not thin shells: for x=0-straddling loops (trough/bigU/base) build
  fat OUTER-D (outer face + chord) and INNER-D prisms; OUTER = body_outer_loft + all outer-D; INNER =
  body_inner_loft + all inner-D; duct = OUTER.cut(INNER) (ONE subtract of two clean fat solids). The 2 EARS
  are free-standing fins (their inner cavity is isolated -> cutting them breaks watertight), so build each
  EAR as a DIRECT thin-ribbon solid (+1.5mm z to bridge base & bigU) and FUSE onto the cut duct.
- split_caps: split a ribbon at its 2 mutually-FARTHEST points (the real wall-end caps); OUTER = the side
  whose chord-closed polygon has the LARGER AREA (guarantees outer-D contains inner-D -> never a hole).
- clean_face: shapely buffer(0) repairs the chord-closed inner curve ('command not done' otherwise).
- thin_loops filter (area < 8*perimeter): excludes the FAT body-annulus loops at z>=13 (filling those = a
  solid disk = interior phantom, the 30mm reb->src ghost). z-OVL 0.6 so adjacent prisms interpenetrate->weld.
- Final repair: ShapeUpgrade_UnifySameDomain + BRepBuilderAPI_Sewing(0.05) + ShapeFix_Shape + ShapeFix_Solid
  -> valid closed solid.

KNOWN RESIDUAL (cosmetic): the STL tessellation has ~80 open edges at the mouth<->body seam z15.7-17 (the
saddle-profile mouth prisms overshoot into the annulus body with a slightly mismatched profile). The BREP/STEP
is a VALID closed solid (watertight in CAD terms); only the triangulation slivers there. CLEAN FIX if a
perfect mesh is needed: replace the mouth-prism overshoot with a fat-closed-loop LOFT from the topmost mouth
outer-D/inner-D (z~12) to the body bottom annulus loop (z15.7) — fat closed-loop lofts are robust (the body
lofts fine); that gives a matching transition surface instead of an overlap-mismatch. NEXT: fold mouth_feat2.py
into reverse_engineer.py's lofted emit (replace the mouth_plug path), then re-gate 11/11. Diags: mouth_feat2.py
(the build), probe_feat.py (topology map), diag_m6.py (z-overlay + residual). Superseded: mouth_build5.py,
mouth_plug/MOUTH_LEVELS in reverse_engineer.py.

---

# (prior) Handoff — lofted DUCT: BODY 1:1 @0.23mm + MOUTH folded in (ears+open-top, 11/11); residual = mangled ears/notches

## ★ UPDATE 14 (2026-06-19) — mouth ears/notches MANGLED (filled-plug smears them); CORRECT method validated, OCCT generation is the blocker
User feedback: "general shape is good, but the base and tabbed ear features are mangled." Correct — the
`mouth_plug` filled-envelope (angular max-radius) SMEARS the discrete mouth features: ear tips come out
HOOKED and the bayonet clip NOTCHES (Z-steps in the thin ear wall, at x~±70-83, y~-28/-50, z0-6) are gone.
This is the cardinal reverse-engineering error (research, now in the mesh-to-step-rebuild SKILL): skinning/
lofting ACROSS feature boundaries instead of modeling discrete features + boolean.

RESEARCH DONE this session (folded into the skill, commit in analytic-reconstruction worktree 8065e29):
Point2CAD (arXiv:2312.04962), Efficient RANSAC (Schnabel 2007), AFR surveys, design-intent/constraints.
Pipeline = SEGMENT -> fit SIMPLEST primitive per region -> reconstruct topology by intersect+trim.

CORRECT METHOD VALIDATED (`spike/mouth_seg.py` -> `mouth_seg.png`): split each mouth section's thin
saddle-wall ribbon at the 2 ear tips into its REAL outer + inner FACE curves. This PRESERVES the bayonet
step AND the clean ear tip (no hook, no smear) — proven in the overlay. So the segmentation is solved.

BLOCKER (the real frontier = open-problem #2, OCCT ThruSections fragility): turning the real faces into a
solid fails. Lofting the open mouth-faces (outer arc + closing chord) -> `BRep_API: command not done`
(the INNER face loft fails — open-arc inner faces have inconsistent structure across z); mixing mouth faces
with the closed body rings in one loft also fails; high-res real-face booleans run unusably slow. Hit from
4 angles (mouth_build3 ribbon-loft, mouth_build4 split-face loft mouth-only + unified, dense/sparse).

NEXT (robust path, avoids ThruSections): model each discrete mouth feature with ROBUST primitives, NOT a
global loft — each EAR as an `extrude`/`sweep` of its real wall profile (bayonet step in the profile) + a
box-cut for the catch; the trough as a clamped wall; FUSE onto the body. extrude/sweep don't hit the loft-
correspondence wall. Gate each feature vs source (per-feature, not global RMS). Stable artifact today =
the good-general-shape 11/11 duct (body 1:1; mouth ears/notches approximate). Validated method: mouth_seg.py.

### EXTRUDE-STACK attempt (mouth_build5.py) — de-mangles the ears LOCALLY but does NOT complete cleanly
Built the mouth as a per-z-slab EXTRUDE stack (extrude real split outer face - inner face, union slabs,
fuse to body). RESULT: the LOWER ear slabs (z0-7) come out as a CLEAN 2mm saddle wall WITH the bayonet step
and clean ear tips (proof: `diag_v5sec.png` z=3 — clearly de-mangled vs the filled-plug smear). BUT it does
NOT complete into a clean full duct: (a) the z8-12 transition slabs FAIL the boolean (`BRep_API: command not
done`) where the open mouth closes -> a gap; (b) the thin-ear inner via shapely buffer(-2) PINCHES to a
MultiPolygon (wall ~vanishes); (c) the open-top box cut + lip interact badly. Net both-direction surface:
reb->src z0-157 p95 30mm / cov@2mm 67% -- WORSE than the committed filled-plug duct (0.9mm / 98.5%). So the
extrude-stack proves the ears CAN be de-mangled with real faces, but robust COMPLETION (the z7-14 open->closed
transition + thin-wall inner) is unsolved. NOT shipped (would regress the good duct). The committed 11/11
duct stands. Remaining: a robust z7-14 transition (the open-trough -> closed-tube rim) is the true crux."

---

## ★★ UPDATE 12 (2026-06-19) — MOUTH folded into reverse_engineer.py: ears + open top, gate 11/11, surface-validated
The duct now reverse-engineers end to end with the mouth. Run `reverse_engineer.py source_intake.stl` ->
11/11 (was 9/11). NOT just gate — surface-measured both directions (`measure_mouth.py` + reb->src):
  body z14-157: med 0.02mm, cov@2mm 99.7%  (1:1, unchanged)
  mouth z0-14 : med ~0.8mm, p95 ~3.5-5.2mm, cov@2mm ~80-86%   (was a 45mm phantom cap)
  whole part  : med 0.03mm, cov@2mm 97-98% BOTH directions
HOW (all in `reverse_engineer.py` lofted path): the mouth is NOT a closed double-wall (duct_loops_at only
gets fragments below z~14), so MOUTH_LEVELS=[0,3.5,7,10.5] use `mouth_plug()` = angular max-radius envelope
from a low center (cy=-60) -> bridges the clip-notch gaps + caps the open top into ONE loftable closed
saddle; inner = that env buffered -2mm (uniform wall). These prepend the real body levels into ONE outer
loft + ONE inner loft, subtract -> 2mm flared duct with the ears. Then an analytic open-top Box cut
(Pos(0,122.5,6.75)*Box(156,155,13.5) = x[-78,78] y[45,200] z[0,13.5]) removes the filled cap (spares
flanges |x|>78 + floor y<45). KEY: the loft MUST be `ruled=True` — smooth BSpline (a) self-intersects
through the saddle->circle transition (vol=0/invalid) AND (b) overshoots the thin flange spikes to bbox
206x202; ruled (linear) is valid AND lands bbox 191.1x178.5 exactly. RESIDUAL (next, ~3-5mm in the mouth):
the open-top cut is a STRAIGHT box vs the curved saddle dip (over/under-cuts the edge); + clip notches
(rectangular cuts at |x|~70) + sealing lip (inner ring z5-13.5) not yet modeled. bezel 9/9, flange 14/14
untouched. Diags: mouth_proto.py (filled-plug viz), mouth_build.py (standalone), diag_mouth3d.py, measure_mouth.py.

## ★ UPDATE 13 (2026-06-19) — sealing LIP folded in; notch + curved-cut assessed and DROPPED (no measurable gain)
Pushed the last three mouth features (`iterate_mouth.py` = fast load-step/cut/fuse/measure harness):
- SEALING LIP: `lip_band(m,z)` extracts the lowest-centroid thin closed loop (the inner ring at the trough
  floor, z5-13.5, x+-63, y-45..-71) -> baked into the emit, extruded LIP_Z0..LIP_Z1, fused. Helps the
  MISSING side: src->reb mouth p95 5.21->4.87, +cov. KEPT (real feature, no regression). vol 175973->176513.
- CLIP NOTCH: tried box cuts at the flange (x68-88, y-50..-24, z0-8). Barely moved the phantom (reb->src
  p95 3.5->3.3) and over-cutting raised the MISSING side. The mouth phantom is NOT a discrete notch — it's
  the filled-plug's broad few-mm approximation of the flange outline (angular max-radius smooths detail).
  So a notch box is the wrong tool; DROPPED (honest: no measurable net gain). Fixing it needs better flange
  section extraction, not a cut.
- CURVED open-top cut: the residual map (`diag_residual.png`) shows the worst points are at the flange
  corners + lip, NOT the cut edge, so curving the straight box cut wouldn't move the needle. DROPPED.
FINAL honest surface (60k NN both ways): body z14-157 med 0.02mm / 99.7% cov@2mm; mouth z0-14 med ~0.8mm /
p95 3.5-5.3mm / 80-86%; WHOLE PART med 0.03mm / 97-98% cov@2mm both directions. Gate 11/11. The residual
(~3-5mm, mouth flange/notch detail) is at the filled-plug approximation limit — NEXT lever is a better mouth
section extractor (true flange outline incl. notch), not more boolean features. New diags: diag_mouthcut.py,
diag_residual.png, diag_notch.png, diag_lip.png, iterate_mouth.py.

---
# (prior) Handoff — lofted DUCT, folded into reverse_engineer.py (BODY NOW 1:1 @0.23mm; only the mouth remains)

## ★ BREAKTHROUGH (2026-06-19, UPDATE 11) — body is 1:1; the whole "concave can't loft" saga was a measurement bug
Everything below CORRECTION/CORRECTION 2 (the to_2D-polluted diagnostics, the "OCCT can't loft concave
saddle", the feature-locked-correspondence plan) is **VOID**. Root cause found and FIXED:

- `duct_loops_at` extracted each section via `trimesh Path.to_2D()`, which reprojects into a PER-SECTION
  best-fit-plane local frame whose origin shifts with the section shape. That silently TRANSLATED each
  baked section by a different amount and FLATTENED the duct's real y-centerline sweep (source section
  centroid sweeps y +13 -> -14.25 up the height; the reb came out ~straight). Shapes were always right
  (~0.3mm); only their POSITION was lost.
- ALSO every diagnostic (diag_variants, diag_probe, measure_v3) compared two `to_2D` frames -> a phantom
  ~24mm "saddle gap" that never existed. And `loop3d`-by-point-count picks a partial split arc on saddle
  sections. THREE separate measurement bugs stacked up to fake the "concave lofting" wall.
- FIX (one place): `duct_loops_at` now reads RAW 3D section xy (`sec.vertices[e.points][:,:2]`), largest
  CLOSED loop by area. NEVER use `to_2D` for cross-mesh section comparison; align by the source bbox-mean
  frame the reb is built in (NOT port-center / reb-bbox — the mouth-less reb biases those).
- RESULT: `spike/measure_raw3d.py` BODY (z>=16) raw median **0.23mm**, shape **0.30mm**; `spike/diag_centerline.py`
  dy ~0 at every level (was -19..+13). Parity gate: Bbox Y -18.5 -> **+0.77 (PASS)**. Still 9/11 only
  because (a) Body height @40% +1.09 (0.09 over a 1.0 tol, marginal loft-interp between levels) and
  (b) Bbox X -10.4 = the genuinely-unmodeled MOUTH clip-ears (x->96). The BODY IS DONE.
- Reusable correct diags: `spike/diag_overlay1.py` (raw-3D vs to_2D proof), `measure_raw3d.py`,
  `diag_centerline.py`. Disposable probes from the hunt: diag_{extrude,arcdev,radarc,nk,3pt,featurelock}.py.
- NEXT: the open MOUTH (z<~14): saddle-horn flare (y->89), 2 side clip-ears (x->96), sealing lip. Then 11/11.
- bezel(9/9)/flange(14/14) untouched (turned/prismatic paths don't use duct_loops_at).

## MOUTH plan (the remaining residual — the goal's "compound/residual" open problem #3)
`spike/diag_mouthouter.py` shows the mouth is NOT loftable as closed double-wall sections — the cross-
section topology CHANGES through z (nloops 1@z0.5 -> 3@z4 [floor + 2 detached flanges] -> 2@z6-12 -> clean
double-wall @z16). Below z~14 the shell is OPEN at the top-center (the saddle dip is the mouth opening) and
the walls read as thin RIBBONS, not area loops. So a closed-section loft is the wrong tool here (this is
precisely why it's the unsolved residual). Features to build (catalog §6 + cat_mouth_*.png), half-model
x>=0 then mirror about x=0 (symmetry median 0.10mm, CATALOG §2):
  1. EARS/FLANGES: two tall side flanges, outer |x|->96.4 & y->118.7 at z0-4, tapering into the saddle
     shoulders by z~14. Drives bbox X (-10.4) and the low-z bbox Y. Model as a swept/lofted wall on each
     side, or as a solid lobe shelled 2mm.
  2. CLIP NOTCH: a rectangular bayonet pocket on each flange at |x|~70, radial depth ~12-13mm, y~-25..0,
     mouth band only. A box CUT.
  3. SEALING LIP: inner ring at the trough floor, z~5-13.5, ~2.5mm wall, ~128mm wide, follows the floor arc.
  4. OPEN TROUGH wall: the 2mm U-wall between floor and flanges; top-center stays OPEN.
Likely cleanest recipe: loft a CLOSED outer envelope z0->14 (chord across the open top) into the existing
body outer loft; same for an inner (outer offset 2mm); subtract -> shell; then CUT the open top region and
the clip notches; add the lip as a separate revolve/loft. Validate with measure_raw3d (raw-3D, NOT to_2D).

### MOUTH build attempts (2026-06-19) — extractor works; OCCT BOOLEAN is the blocker (open-problem #2)
Prototyped in `spike/mouth_proto.py` (viz) + `spike/mouth_build.py` (build) + `spike/diag_mouth3d.py` (3D).
RESEARCH (thefabricator.com "square-to-round transition", Onshape/SOLIDWORKS lofted-bend): the design-
intent recipe is ONE lofted bend (ruled panels + cone corners) saddle->round, with mounting FLANGES as a
SEPARATE feature, clip notches as CUTS (fold/unfold), multibody boolean for assembly. So the ears are
mostly the saddle's tall sides flaring toward the mouth -> extending the loft down SHOULD capture them.
Findings:
- `filled_plug(z)` (angular max-radius envelope from a low center cy=-60, symmetric) cleanly bridges the
  notch gaps + caps the open top -> a loftable closed saddle at EVERY mouth level (mouth_proto.png). GOOD
  section extractor. BUT it OVER-FLARES: grabs the thin tall flange SPIKES (y->119) so bbox comes out
  206x202 vs source 191x178 (+16/+24). FIX: median/clip the per-angle radius (drop the top ~2% spikes) or
  cap |y|<=92, |x|<=96 from the catalog.
- The flared OUTER loft (mouth filled-plugs + body real saddle) and the INNER loft are BOTH VALID solids
  (outer vol 2.98M, inner 2.77M). It is the SUBTRACT outer-inner that fails: valid=False vol=0 faces=330.
  So the blocker is the OCCT boolean (BOP) robustness, NOT loft twist. NEXT TRIES (in order): (1) fuzzy-
  tolerance cut: `O.cut(I, tol=0.1)` / OCCT BOPAlgo fuzzy value; (2) build the mouth as a SEPARATE collar
  solid and FUSE to the proven body (fuse is more robust than the shell subtract); (3) `ruled=True` loft
  (ruled was mid-test). bezel/flange untouched; body reb.stl restored to the clean 9/11 build.
- THEN: clip the over-flare, CUT the open top + notches, ADD the lip; re-gate (target Bbox X within 2mm)
  and measure_raw3d.

---
# (historical) Handoff — lofted DUCT, folded into reverse_engineer.py (body 1:1, 9/11; mouth deferred)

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

## CORRECTION (2026-06-19) — "body 1:1" was FEATURE-GATE ONLY, not surface-true
Surface measurement (`spike/measure_v3.py`, top-port-aligned, 60k samples, nearest-neighbour) tells a
different story than the per-feature gate:
- folded path `duct.stl`:  body cover@3mm = **47%**, median **3.4mm**
- v3 symmetry `duct_v3.stl`: body cover@3mm = 44%, median 4.4mm  (WORSE — the symmetry detour lost)
- v2 full-morph loft: `valid=False`, vol 2.87M (self-intersect blow-up) — dead end
The 9/11 gate passes because it only checks a handful of bbox widths/heights AT the loft levels; the
section SHAPE between levels drifts. Overlay `spike/diag_bodygap.png` (source vs reb outer sections):
the saddle dip is under-modeled and the trough floor runs progressively too low — **14mm** off at z=-100.
So the body is ~3-5mm accurate, NOT 1:1. The mouth (~12mm) is still entirely unmodeled.

## CORRECTION 2 (2026-06-19) — root cause is CONCAVE-SECTION LOFTING, not level density
The "densify levels through the saddle" plan above is DISPROVEN. New per-level decomposition isolated
where the body error enters (tools: `diag_decomp.py`, `diag_probe.py`, `diag_variants.py`):

- **Arc fit is excellent**: source loop vs its own `uniform_arcs` reconstruction = ~0.3mm median at
  EVERY level, saddle dip included (`diag_decomp.py` FIT column; overlay `diag_decomp.png` green==black).
  So the section capture and the parametric-only arc/line decomposition are NOT the problem.
- **The loft does not honor its own concave sections.** A RULED loft must equal its wire at the wire's
  plane, yet sectioning the built loft at z=50.24 returns a curve ~18mm BELOW OSEC[2] with the dip
  flattened (`diag_probe.png` — decisive: green=OSEC[2] wire, red=loft's actual section there).
- **Trustworthy variant sweep (`diag_variants.py`, point-to-EDGE metric).** Per-level median at-plane gap:
    arc/smooth/8L (current): [5.3 7.8 8.0 2.9 1.2 3.7 0.9]   lower saddle 5-8mm, upper convex <1.3
    arc/ruled/8L           : [11.2 14.0 11.8 4.9 2.1 1.0 1.5] ruled worse on saddle, great on convex
    arc/ruled/15L (dense)  : lower saddle STILL 10-13mm; upper convex 0.4-0.8mm
  => Dense+ruled drives the UPPER (convex) sections to <1mm but the LOWER (concave saddle) sections stay
  ~10-13mm regardless of level count / ruled-vs-smooth / arc-vs-line. The error transition (10mm -> <2mm)
  lands exactly where the section goes concave->convex (~frac 0.5-0.6).
  CONCLUSION: **OCCT ThruSections cannot reproduce the concave saddle sections.** The concave top "dip"
  is the killer; level density is a red herring (it only ever fixed the convex half).
- Caveat on metrics: an earlier `cKDTree` point-to-VERTEX gap inflated coarse-section numbers ~7mm
  (half an edge length). Trust `diag_variants.py` (resamples reb to 480 pts) + the overlay PNGs.
- `measure_v3.py` has a ~1.57mm Z-misregistration: it sets each mesh's TOP rim to z=0, but reb's top is
  155.43 (top 1.6mm deferred) vs source 157 -> reb shifts +1.57mm in z, smearing the saddle. Align by
  base-z (absolute z from the base) for a clean body number; the per-section diags already do.

## What the loft distortion really tracks (sharpened) + UPDATE: convex hull is NOT enough
Refined with `diag_convex.py`: replacing each section by its CONVEX HULL (dip filled to the horn chord),
dense+ruled, did NOT collapse the gap — lower sections stayed 4-14mm, non-monotonic. So the trigger is
NOT concavity per se; it's strong NON-CIRCULARITY of the lower sections combined with INCONSISTENT wire
STRUCTURE across levels: `uniform_arcs` emits a different line/arc pattern (and the hull a different
vertex count) per section, so ThruSections has no 1:1 edge correspondence and falls back to a smoothed
approx that distorts the elongated/saddle sections. Near-circular upper sections survive because their
perimeter-fraction points correspond well level-to-level; elongated lower ones don't. Confirmed invariant
across smooth/ruled, 8/15 levels, arc/line, and convex-hull — none fix the lower band.

## NEXT — feature-LOCKED correspondence is the real lever (build it first)
The loft needs IDENTICAL wire structure with vertices at CORRESPONDING FEATURES on every section. All
sections are symmetric about x=0 and share the SAME cardinal landmarks (floor-center=min-y, two side
max-|x|, two horns, dip-center=top). Plan:
1. Per section, detect the cardinal landmarks (robust via the x=0 symmetry: min-y, max-x, the +y horn/dip).
2. Resample EQUAL point counts BETWEEN each pair of corresponding landmarks (e.g. K pts floor->side,
   K side->horn, ...). Now vertex i is the SAME feature on every level -> twist-free, consistent structure.
3. Fit arc/line per inter-landmark span (stays analytic) — same edge count/type pattern every section.
4. Dense levels + ruled loft outer & inner -> subtract. Re-run diag_variants; target <1mm at-plane.
THEN, if the top dip is still a concave-skin problem, model it as a SUBTRACTED scoop (symmetric, half+
mirror) on a convex body. THEN the open mouth (z0-14): saddle flare + 2 clip-ears + sealing lip.
Caveat: the convex-loft + dip-cut idea is still viable but ONLY on top of consistent feature-locked
sections — convexity alone (diag_convex) was disproven.
Tools this session (all in spike/, reusable): measure_v3.py, diag_bodygap.py, diag_decomp.py,
diag_probe.py, diag_variants.py, diag_arcsign.py, diag_angular.py, diag_alllines.py.
