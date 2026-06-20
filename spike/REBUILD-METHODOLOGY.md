# Rebuilding any scanned part to ~100% (1:1) — methodology

Distilled from three parts driven to 1:1 in `reverse_engineer.py`: bezel (turned, 9/9), flange
(prismatic, 14/14), intake duct (lofted + open mouth, 11/11, whole-part cov@1mm 99.7% both directions,
watertight, 1:1 gate PASS). This is the playbook — the order, the rules, and the field-tested gotchas.

The mindset: **you reverse-engineer with scripts, so your decomposition can differ from a human CAD modeller's.**
A human eyeballs features and sketches them. You extract sections, fit analytic primitives per region, and
gate every feature against the scan in both directions. Lean into that: measure relentlessly, segment by
real topology, and let booleans do the merging that a human would do by hand.

---

## 0. The one rule that prevents 90% of the pain

**Never skin / loft a single surface ACROSS a feature boundary.** Skinning a max-radius envelope or one loft
through scanned sections that span distinct features (a wall + an adjacent lug, an open trough + a closed
tube) SMEARS them — ears hook, steps vanish, the open mouth fills. This is the cardinal RE error. Instead:
segment into discrete features, fit the simplest analytic primitive to each, and FUSE. The boolean union is
what merges them — not a skin.

Corollary for topology changes (open↔closed, e.g. an open U-trough that becomes a closed tube): do **not**
loft across the change. Model each region as its own solid with *consistent topology over its own z-range*,
overlap them, and fuse. The union spans the change; no single face has to.

---

## 1. Classify → route

`classify_body` splits by the outer-outline max/min radius RATIO VARIATION up the part:
turned (~const ~1.19) / prismatic (~const ~1.44) / lofted (morphs, var ~1.66). Each routes to its own
extract+emit+gate. Add a class when a genuinely new topology shows up; don't force-fit.

## 2. Measure honestly — both directions, per band, raw-3D (do this FIRST and CONTINUOUSLY)

A global RMS or a one-direction distance LIES (it passed while parts looked wrong). The gate is:
- **Both directions**: src→reb (catches MISSING surface) AND reb→src (catches PHANTOM/extra surface).
- **Per z-band** (e.g. every 3–7 mm): a whole-part number hides a localized 9 mm miss in a 0.3 mm sea.
- **cov@1mm and p99 per band**; the "1:1 gate" we target is **p99 < 1 mm** over the whole part both ways.
- **Coverage must be AREA-sampled, not vertex-sampled.** Measure distance from points sampled UNIFORMLY by
  area (`sample_surface`), not from the source mesh VERTICES. A scan mesh is densely tessellated at sharp
  feature edges (a bayonet catch, a horn tip), so vertex-coverage over-weights those tiny-area features and
  reads ~1% low — it said 98.9% while the true area-coverage was 99.7%. Vertex distance is fine for COLORING
  a heatmap (per-vertex), but the pass/fail number must be area-sampled both directions.
- **RAW 3D section xy** (`sec.vertices[e.points][:,:2]`), NEVER `trimesh Path.to_2D()` — to_2D reprojects
  each section into a per-section best-fit-plane frame whose origin shifts with shape, silently translating
  every section and flattening any centerline lean. This faked a 24 mm "saddle gap" that never existed.
- **Align by absolute base-z** (translate so min-z = 0), NOT bbox-center (a missing mouth skews the centroid)
  and NOT top-port (biases the mouthless body). For radii/spans, they're translation-invariant — no align.
- Loops: largest by **AREA** for closed walls (annulus), by **PERIMETER** for thin ribbons (~0 area).

Tooling: `diag_lower.py` (per-band both dirs + hotspot clustering + section overlays). The dash
(`make_dashboard.py` → `dash/`) renders the source heatmapped by deviation — the completeness gate made
visual; iterate against it.

## 3. Segment into features; fit the simplest primitive

- **Turned**: axis circle-fit → off-lug median meridian → revolve. Thread = helix-rate fit → sweep (the one
  irreplaceable custom piece; no off-the-shelf tool does helical threads). Tabs = angular peak clusters → extrude.
- **Prismatic**: plate L/W/T + corner R; bore/groove key-points; notches as FLAT-walled box cuts (not arcs);
  hole+counterbore arrays.
- **Lofted**: clean double-wall annulus sections → `uniform_arcs` (K fixed-fraction arc-or-line segments) →
  ruled loft of outer − inner. The OPEN mouth below the annulus is NOT a closed double-wall → discrete features.
- Chamfers/drafts = analytic CONE faces, never staircased or cylinder-fit. Everything parametric; no
  point-cloud / NURBS-patch fits even if they'd pass the gate.

## 4. The open-mouth / topology-transition recipe (the hard case, fully solved)

Map the section topology up z first (`probe_feat`-style): e.g. the duct went one merged ribbon (z0–2) →
trough + 2 ear fins (z3–4) → trough + big-U (z6–12) → closed annulus (z13+). Then:
- **Each thin section-ribbon IS a wall cross-section** (outer face out, inner back, closed). Build per (z, loop).
- **EXTRUDE, don't loft** these profiles — loft `BRep_API: command not done`s on them; extrude is robust.
- **Fat solids, not thin shells**: for x=0-straddling walls build a fat OUTER-D (outer face + chord across
  its 2 caps) and INNER-D prism; `duct = (body_outer ∪ outerD).cut(body_inner ∪ innerD)` — ONE subtract of
  two clean fat solids. Thin-wall booleans leave cap slivers; fat unions weld clean.
- **Free-standing fins** (the bayonet ears, whose inner cavity is isolated) = build as DIRECT thin-ribbon
  solids and fuse on; don't try to outer/inner-cut them (cutting an isolated cavity → non-manifold).
- **Cap detection is critical**: split a thin ribbon into outer/inner at its **2 curvature caps** (the
  sharpest U-turns = the real wall ends). Farthest-pair FAILS: on a merged loop eartip→floor > eartip→eartip
  (collapses an ear); on big-U the caps are at the bottom not the extremes (mis-split). Curvature is
  feature-independent and was the single fix that took z0–3 from 78% → 100% cov@2mm.
- `clean_face`: shapely `buffer(0)` repairs the chord-closed inner curve (else make_face `command not done`).
- **Thin-loop filter** (area < ~8·perimeter) excludes the fat annulus loops that appear as the mouth closes —
  filling one as a face makes a solid disk = interior phantom (a 30 mm reb→src ghost).

## 5. Boolean & watertight robustness (OCCT/build123d)

- **Iterative fuse, never multi-fuse**: `a.fuse(b, c, d)` can blow a 170k-vol solid down to a 2.7k fragment.
  Fuse one at a time, keep the largest real solid each step.
- **Overlap, don't abut**: extrude prisms with a z-overlap (~0.6 mm) so neighbours interpenetrate. Abutting
  solids that merely share a plane don't weld → gaps.
- **Bury caps to get a watertight mesh**: a prism whose top cap sits *on* the body surface tessellates with a
  hole. Extend it deep INTO the body (raise ZTOP) so the union absorbs the cap. Also extend the body loft
  DOWN to its lowest clean section so it overlaps the mouth band (1 mm of weld, not 0.3).
- **Repair chain**: `ShapeUpgrade_UnifySameDomain` → `BRepBuilderAPI_Sewing(0.05)` → `ShapeFix_Shape` →
  `ShapeFix_Solid.SolidFromShell`. A valid closed BREP (`is_valid`) is watertight in CAD terms even if a
  naive tessellation shows slivers — but for a clean STL, do the burial above so the mesh closes too.
- Keep the largest real solid (`vol > 1`) after booleans; `solid()` max-pick silently DROPS disjoint pieces,
  so only collapse to one solid when you've confirmed it IS one.

## 6. Loft level density & corner resolution (driving the body to <1 mm)

- A **ruled** loft is linear between levels → it under-resolves a fast-morphing region. Dense levels THROUGH
  the morph (the duct saddle z14–63 went 8 → 17 levels, ~4 mm → <1 mm at the shoulders). The historical
  "dense levels blow up" was the FULL loft incl. mouth; the **clean annulus alone takes many levels fine**.
- Ruled loft is REQUIRED for non-circular sections: a smooth BSpline self-intersects through a saddle→circle
  transition (vol 0) and overshoots spikes.
- **Raise K** (arc segments per section) to resolve tight corners: the saddle horn tips (±80, 80) were chorded
  ~4 mm at K=32; K=48 fixed them. K must be constant across levels (loft needs 1:1 edge correspondence) and
  sections anchored consistently (`_anchor`: roll to a landmark + fixed winding).
- Model the true top/bottom: extend levels to the real extremes (e.g. frac 0.998 for the port rim) so the
  height and end faces are right — a missing top 1.6 mm reads as a red rim and fails the gate locally.

## 7. The iterate-to-100% loop

1. Build → measure both directions per band (§2) → render the dash heatmap.
2. Find the worst band; classify the cause from its signature:
   - missing surface at a tall/edge feature → wrong cap split or a feature not built (§4).
   - smooth ~few-mm error across a morphing band → loft levels too sparse (§6: densify).
   - few-mm error at a tight corner only → K too low (§6: raise K).
   - reb→src phantom (extra material) → a fill/envelope bridging an opening, or a fat annulus loop filled.
   - tessellation holes at a seam → caps not buried / no overlap (§5).
3. Fix the one cause, re-measure, repeat. Stop when p99 < 1 mm both ways AND watertight AND per-feature gate green.
4. **Per part, all four must hold**: feature-parity gate, surface cov@1mm/p99 both directions, watertight,
   and lint the OTHER parts unchanged (a shared extractor edit can regress them).

## 8. Operational gotchas

- All parts emit to the SAME `outputs_reb/reb.stl` — a later run CLOBBERS it. Run the part you're measuring
  LAST, or copy its reb out immediately.
- Helper modules must NOT do work at import time (a module-level read of a maybe-absent rebuild STL crashed
  the bezel gate on `import`). Wrap in `gate(src, reb)` + `if __name__ == "__main__"`.
- Kill stray python procs between OCCT builds (they pile up → CPU contention makes booleans look like hangs).
- Run builds with `PYTHONUTF8=1 python -u` (OCCT/stdout buffering).
- The residual floor is the genuinely-unmodelled cosmetic detail (embossed text, sub-mm sharp-edge corners),
  not a method failure — call it out honestly rather than chasing it past diminishing returns.
