# Handoff — lofted DUCT reverse-engineer (intake adapter) — PROTOTYPE, not yet 1:1

## What this is
The 3rd part: `spike/source_intake.stl` (copied from the Nextcloud portable-AC adapters folder,
`obj_1_Cut Intake Adapter.stl`). A **thin-walled lofted transition duct**, 191 x 178 x 157mm:
bottom = a **saddle/crescent** mouth with two **clip-ears** + a **sealing lip** (clamps onto the AC
vent); transitions up to a **circle R=74.99 @ (0,-14.2)** at the top (the hose port). Wall ~3mm shell.
A 3rd topology: NOT turned, NOT prismatic. The user chose the **analytic-arc loft** approach (the
no-freeform rule bans skinning a loft through scanned section curves — `[[parametric-only-no-freeform]]`).

## What's PROVEN / WORKS (this session)
- **Model identified** (sections at z=2/25/50/75/98%: `spike/intake_sections.py`-style renders →
  `intake_views.png`, `intake_sections.png`, `intake_bottom.png`).
- **Arc decomposition is feasible & rule-clean**: the saddle outer profile fits **8–9 tangent arcs at
  ≤0.6mm** (curvature-adaptive greedy), breakpoints land on the real corners (`intake_arcfit.png`).
- **Analytic arc-wire faces BUILD in build123d** (RadiusArc+Line chained at breakpoints) and match a
  source section area to **0.08%**.
- **A valid hollow duct lofts**: `spike/duct_proto.py` lofts outer & inner arc/line sections (8 z-levels
  z16→154 + a straight skirt to z=2) and subtracts → **valid single solid**, arcs+lines only (no
  splines → rule-compliant).

## What's NOT done / the HARD problems (why it's not 1:1 yet)
- **Fidelity is rough (~2–7mm, bbox 179x161 vs src 191x178)**, not a passing gate. Two causes:
  1. **OCCT loft accuracy/stability.** 8 sparse sections → the loft smooths/insets between planes
     (~2-3mm). BUT going dense (18 sections) + finer K **blows up** (vol 2.8M vs 176k — self-intersecting
     ThruSections tangle). There's a narrow stable band; it's not converging by param-tuning.
  2. **Section correspondence.** OCCT lofts wires vertex-to-vertex, so every section must have the SAME
     edge count → `uniform_arcs(K=32)` (fixed perimeter-fraction breakpoints, arc if it fits else line,
     anchored at the rightmost point + CCW). Fixed fractions don't land on the true corners, so the
     shoulders get **line-chorded** (cuts ~5mm/side). Curvature-adaptive arcs (clean) have VARYING
     counts → won't loft. This is the core tension to solve.
- **Bottom mouth deferred**: the z<16 region (saddle mouth + 2 clip-ears + sealing lip) is replaced by a
  straight skirt. It's the duct's analogue of the bezel text / flange residual — but here it's
  FUNCTIONAL (how it clips on), so it eventually needs modeling, not just deferring.
- **classify_body NOT extended**: `reverse_engineer.py` still misroutes this to `prismatic` (the
  saddle's mid-height max/min radius > 1.2). The 'lofted' class + `extract_lofted` + `emit_lofted_script`
  + `parity_duct.py` are NOT written. `duct_proto.py` is a standalone spike, not folded in.

## The path forward (recommended)
1. **Solve correspondence cleanly**: detect the saddle's ~6-8 CONSISTENT corner landmarks (curvature
   peaks) in every section, fit arcs BETWEEN corresponding landmarks → same arc count, corners not
   chorded, loftable. The near-circular top has no corners → distribute K landmarks evenly there.
2. Re-loft with the corner-consistent arc sections; tune section density in the stable band.
3. Model the bottom mouth: the saddle mouth profile + 2 clip-ear features (local extrudes) + the
   sealing lip (a second thin revolve/loft). Mirror the bezel/flange "body first, then local features".
4. Add `classify_body → 'lofted'` (cross-section changes with z + thin double-wall), `extract_lofted`,
   `emit_lofted_script`, and `parity_duct.py` (port R, wall t, bbox, height, clip-ear positions, saddle
   bottom-arc R + top-concave R). Fold `duct_proto.py` in.

## Setup / run
- `PYTHONUTF8=1 python -u spike/duct_proto.py` → writes `outputs_reb/reb.{stl,step}` (valid duct).
- Diagnostics: `intake_views.png` (3 ortho), `intake_sections.png` (loft profiles vs z),
  `intake_bottom.png` (mouth+ears+lip), `intake_arcfit.png` (arc breakpoints), `duct_overlay.png`
  (src vs reb sections — reb tracks src but insets ~2-3mm).
- Bezel/flange paths in `reverse_engineer.py` are UNAFFECTED (still 9/9 and 14/14).

## Honest status
The analytic-arc loft is the right approach and is PROVEN viable (arcs fit, faces build, a valid duct
lofts). But a tight 1:1 needs the corner-consistent correspondence fix + the mouth/ears/lip — a real
multi-step effort, not a param tweak. Do NOT report the duct as 1:1; it's a working rough prototype.
