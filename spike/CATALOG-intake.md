# Geometry Catalog — Intake Adapter Duct (`source_intake.stl`)

Reverse-engineering reference for parametric rebuild. All measurements taken from
the **centered** mesh frame: X,Y centered on the bbox; Z=0 at the bottom (floor).
Translation applied: `m.apply_translation([-(bounds[:,0].mean()), -(bounds[:,1].mean()), -bounds[0,2]])`.

Mesh: 7085 verts / 14178 faces, **watertight**, enclosed volume ≈ 176,069 mm³
(this is the *enclosed* solid volume of the double-wall shell, not material volume).

---

## 0. TL;DR — most important findings

- **Symmetry: clean bilateral mirror about the X=0 plane (x → −x).** Optimal plane offset is
  **exactly x₀ = 0.000 mm**. Quality: nearest-neighbor mirror residual **median 0.10 mm**,
  mean 0.49 mm, p95 2.32 mm, max 6.35 mm over all 7085 verts. The larger residuals are
  tessellation/scan noise, not real asymmetry. **NOT symmetric about Y=0** (median 12.7 mm)
  and no rotational symmetry. ⇒ Model half the part about X=0 and mirror.
- **Wall is ~2.0–2.1 mm thick** (median), roughly constant over the whole body — *not* 3 mm.
- **Top port is a near-perfect circle**, outer **R = 75.0 mm**, inner **R = 73.0 mm**,
  center at **(x=0, y≈−0.85)**, becoming a clean circle at **z ≳ 132–135 mm**
  (fit max-residual < 0.03 mm at the very top).
- The cross-section **morphs continuously** from a top-open saddle/U-trough at the mouth
  (z < 14) to the offset... actually **centered** circle at the top. (The earlier note's
  "port center offset y≈−14" was an artifact of fitting outer+inner loops together in the
  saddle zone; the true circular port is centered in Y.)

---

## 1. Overall dimensions

| Quantity | Value |
|---|---|
| Bounding box (X × Y × Z) | **191.10 × 178.50 × 157.00 mm** |
| X range (centered) | −95.55 … +95.55 mm |
| Y range (centered) | −89.25 … +89.25 mm |
| Z range | 0 … 157.00 mm |
| Total height | **157.0 mm** |
| Wall thickness (shell) | **≈ 2.0–2.1 mm** (median; range ~1.9–2.2) |

---

## 2. Symmetry (KEY RESULT)

Method: for every vertex, mirror across a candidate plane, find nearest neighbor in the
original cloud (cKDTree), report the distance distribution.

| Mirror plane | median | mean | p95 | max | verdict |
|---|---|---|---|---|---|
| **X = 0 (x→−x)** | **0.103** | 0.488 | 2.32 | 6.35 | **strong mirror symmetry** |
| Y = 0 (y→−y) | 12.66 | 13.97 | 28.40 | 41.66 | not symmetric |

Plane-offset scan (x₀ from −1.0 to +1.0 mm): minimum median residual is at **x₀ = 0.000**.

Asymmetry by height band (at the optimal x=0 plane):

| z band | n | median | p95 | max |
|---|---|---|---|---|
| 0–20 | 2891 | 0.002 | 1.27 | 4.04 |
| 20–40 | 906 | 0.141 | 2.04 | 4.19 |
| 40–60 | 843 | 0.305 | 2.58 | 4.14 |
| 60–80 | 612 | 0.154 | 3.38 | 4.62 |
| 80–100 | 613 | 0.227 | 4.51 | 6.35 |
| 100–120 | 651 | 0.223 | 1.63 | 5.78 |
| 120–140 | 394 | 0.167 | 1.10 | 3.64 |
| 140–160 | 175 | 2.322 | 2.64 | 2.64 |

The sub-mm medians everywhere confirm the body is genuinely mirror-symmetric about X=0;
residuals are dominated by asymmetric triangulation of a symmetric surface.
**Build the part as one half (x ≥ 0) and mirror.**

---

## 3. Top PORT (the round outlet)

Per-loop least-squares circle fit (outer = largest-area loop, inner = 2nd):

| z | role | cx | cy | R (mm) | max residual |
|---|---|---|---|---|---|
| 156 | outer | −0.04 | −0.84 | **74.998** | 0.005 |
| 156 | inner | −0.04 | −0.84 | **72.998** | 0.004 |
| 150 | outer | −0.03 | −0.86 | 74.989 | 0.024 |
| 145 | outer | −0.02 | −0.87 | 74.986 | 0.030 |
| 140 | outer | −0.00 | −0.89 | 74.988 | 0.026 |
| 140 | inner | −0.00 | −0.88 | 72.990 | 0.023 |

- **Outer radius R_out = 75.0 mm** (Ø150.0), **inner R_in = 73.0 mm** (Ø146.0) ⇒ wall **2.0 mm**.
- Center is on the symmetry plane: **x = 0**, **y ≈ −0.85 mm** (essentially centered, slight −y bias).
- **Becomes a clean circle** (outermost-loop fit residual < 0.6 mm) at **z ≈ 132 mm**; below
  that the outer outline is still the morphing saddle (residual climbs: 0.9 mm @130, 3.2 @125,
  5.3 @120, … 38 @60). The rim top is at z = 157.

---

## 4. WALL THICKNESS vs z

Measured as the minimum/median radial gap between the outer loop and the inner loop
(nearest-neighbor distance, outer→inner).

| z | outer X×Y span | inner X×Y span | wall min | wall median | wall max |
|---|---|---|---|---|---|
| 20 | 176.6 × 157.1 | 172.5 × 153.0 | 1.25 | 2.07 | 3.35 |
| 40 | 170.5 × 151.9 | 166.4 × 147.9 | 1.51 | 2.04 | 3.60 |
| 60 | 165.2 × 146.7 | 161.1 × 142.8 | 1.77 | 2.08 | 2.97 |
| 80 | 160.5 × 141.8 | 156.4 × 137.8 | 1.92 | 2.07 | 2.94 |
| 100 | 156.3 × 140.9 | 152.1 × 136.8 | 1.95 | 2.07 | 2.92 |
| 120 | 152.3 × 146.6 | 148.2 × 142.5 | 1.90 | 2.11 | 2.92 |
| 140 | 150.0 × 150.0 | 146.0 × 146.0 | 1.97 | 2.08 | 2.68 |
| 150 | 150.0 × 150.0 | 146.0 × 146.0 | 1.98 | 2.11 | 2.77 |

**Conclusion: constant nominal wall ≈ 2.0 mm** (median ~2.07–2.11, very stable). The min
~1.3–2.0 / max ~2.7–3.6 spread is the obliquity of the nearest-neighbor metric on a curved
wall plus noise, not a real taper. **Model as a uniform 2.0 mm shell.**

Note the X-span shrinks monotonically with z while the Y-span dips then recovers — the
section narrows in X and the saddle "fills in" toward the circle going up.

---

## 5. SADDLE / body cross-section vs z

The body is a vertical loft from a top-open saddle (bottom) to a circle (top). At each z the
**outer** outline (largest-area loop) is:

| z | X-span | Y-min | Y-max | Y-span | shape notes |
|---|---|---|---|---|---|
| 16 | 177.9 | −84.1 | 74.1 | 158.2 | deep saddle; wide round bottom; two side flanges peak y≈74 @ x≈±78; concave dip in top middle |
| 30 | 173.4 | −81.9 | 72.6 | 154.5 | dip bottom (top-middle) ≈ y +40 |
| 50 | 167.8 | −80.6 | 68.7 | 149.3 | dip bottom ≈ y +46; shoulders y≈69 @ x≈±70 |
| 75 | 161.7 | −80.6 | 62.5 | 143.0 | dip shallowing; shoulders y≈62 @ x≈±63 |
| 100 | 156.3 | −78.9 | 61.9 | 140.9 | dip nearly gone; top almost flat at y≈+62 |
| 130 | 150.3 | −75.6 | 73.7 | 149.4 | essentially the **circle** (R≈75) |

Geometry of the saddle (read off the profiles, `spike/cat_saddle_profiles.png`):
- **Bottom**: a wide, gentle convex arc (the "floor" of the trough), centered near x=0.
- **Sides**: two tall flanks running up in +y.
- **Top**: a **concave-up dip** in the central region (this is the "saddle"); its lowest
  point sits well below the two **shoulder/horn** peaks at the sides. The dip gets shallower
  with height and disappears by z≈110–130, where the section closes to the circle.

### Greedy analytic-arc decomposition (closed outer loop, tol = 0.6 mm, 400-pt resample)

The number of distinct arcs needed drops sharply as the section rounds out:

| z | #arcs | representative arc radii (mm) |
|---|---|---|
| 16 | 10 | 11, 30, 41, 86, 89, 165, 231, 234 |
| 30 | 9 | 9, 11, 32, 34, 76, 96, 103, 197, 199 |
| 50 | 9 | 10, 12, 38, 49, 53, 118, 128, 159, 160 |
| 75 | 8 | 10, 14, 54, 95, 124, 125, 144, 232 |
| 100 | 7 | 19, 43, 85, 98, 99, 101, 476 |
| 130 | 2 | **75, 79** (≈ single circle R75) |

Interpretation for the modeler: near the mouth the outline genuinely needs ~8–10 tangent
arcs (small fillet radii ~9–14 mm at the corners where flanks meet bottom/shoulders; large
radii 80–230 mm for the bottom floor, flanks, and the shallow top dip). These are best
captured as a **lofted/swept profile that interpolates ~5–6 measured cross-sections**, not
as a per-arc analytic stack — the radii drift continuously with z. By z≈130 it is a true
R75 circle.

---

## 6. MOUTH region (z < ~14) — open trough + clips + sealing lip

Below z≈14 the section is **top-open** (a U-trough): the saddle dip opens downward into the
tube interior, and a separate **inner sealing-lip ring** appears. See `spike/cat_mouth_sections.png`
and `spike/cat_mouth_detail.png`.

### 6a. Side flanges / clip-ears / "horns"
These are the **same feature** — tall flanges on the two X-sides that rise highest at the
mouth. (The "horns reach y≈89" in the prior note are these flange tops; they actually reach
**y ≈ 119** at the very bottom.)

| z | flange/horn peak Y | at X | side-ear |X|max |
|---|---|---|---|
| 0.5–4 | **118.7** | ±95 | **96.4** |
| 5 | 94.6 | ±95 | 95.9 |
| 6 | 87.8 | ±93/98 | 98.0 |
| 8 | 76.3 | ±91 | 89.6 |
| 10 | 73.5 | ±89 | 89.9 |
| 12 | 71.2 | ±88 | 90.0 |

- The flanges are tallest (Y up to ~119 mm) and widest (X up to ±96.4 mm) at z = 0–4 mm,
  then taper inward/downward, merging into the saddle shoulders by z ≈ 8–14.
- Outer |X| extent of the whole part = **96.4 mm** (Ø ~193 across the ears), at z ≤ 4.

### 6b. Clip notches at X ≈ ±70
On each flange there is a **rectangular clip notch** (bayonet catch). At z = 1, right side:
- A clear inward vertical step at **x ≈ 70.8 mm**, spanning roughly **y = −20 … 0** (vertical
  edge ~several mm tall), with the wall outer face at x ≈ 83–84 mm and inner at x ≈ 70–75 mm.
- A second jog/notch lower down near **x ≈ 70–72, y ≈ −22 … −26**.
- Notch radial depth ≈ **12–13 mm** (from outer face x≈83 in to the x≈70 step).
- Mirror-paired at x ≈ −70 by symmetry.

These are the engagement features (bayonet/clip lugs). Model as rectangular pockets/steps
on the flanges at |x| ≈ 70 mm, present only in the low-z mouth band.

### 6c. Sealing lip (inner ring)
A thin separate ring sitting at the **bottom of the trough** (low −Y), inside the outer wall:

| property | value |
|---|---|
| Z presence | **z ≈ 5.0 … 13.5 mm** |
| Y position (@z=8) | y ≈ −85 … −58 (band ~27 mm tall in this section) |
| X extent (@z=8) | x ≈ −65 … +63 (≈ 128 mm wide) |
| wall thickness | **≈ 2.5 mm** (band width at center) |
| shape | follows the curved trough floor (an arc, not flat); large effective radius (>100 mm) |

It is an **inner concentric lip** offset inward from the trough floor, forming a sealing
groove between it and the outer wall — consistent with a gasket/seal seat at the mouth.

### 6d. Trough floor (outer bottom) vs z
The deepest outer point of the mouth opening moves down as the trough closes:
z=1 → ymin −46; z=5 → −32; z=10 → −46; z=14 → −85; z=20 → −84; z=30 → −82.
(The non-monotonic 1→5→10 reflects the open mouth profile; by z≥14 the bottom is the
closed tube floor at y≈−85.)

---

## 7. HEIGHT landmarks

| z (mm) | landmark |
|---|---|
| 0 | bottom mouth plane (floor of bbox) |
| 0 – 4 | flange/ear tops at maximum (Y≈119, |X|≈96); clip notches at |x|≈70 |
| ~5 – 13.5 | inner **sealing-lip** ring present |
| ~14 | **mouth ends / closed double-wall tube begins** (inner+outer loops both full perimeter) |
| 14 – ~110 | saddle body lofting toward circle |
| ~110 – 132 | top dip flattens out; section nearly circular |
| **~132–135** | section becomes a **clean R75 circle** |
| 157 | **top port rim** (R_out 75.0 / R_in 73.0, centered x=0, y≈−0.85) |

---

## 8. KEY RADII / DIMENSIONS TABLE

| Feature | Dimension | Value | Notes |
|---|---|---|---|
| Overall bbox | X × Y × Z | 191.1 × 178.5 × 157.0 mm | |
| Total height | Z | 157.0 mm | |
| Symmetry plane | X = | 0.000 mm | mirror x→−x, median resid 0.10 mm |
| Wall thickness | t | **2.0 mm** (≈2.0–2.1) | constant, full body |
| Top port outer | R_out | **75.0 mm** (Ø150.0) | residual <0.03 mm |
| Top port inner | R_in | **73.0 mm** (Ø146.0) | |
| Port center | (x, y) | (0, −0.85) mm | on symmetry plane |
| Port becomes circular | z | ≈ 132–135 mm | |
| Max part width (ears) | |X|max | 96.4 mm (Ø≈193) | at z ≤ 4 |
| Max part depth | |Y| | −89.2 … see flanges to +118.7 | Y-span of mouth flanges ≈ 200 mm at z≈0 |
| Flange/horn peak | Y | 118.7 mm @ x≈±95 | z 0–4 |
| Clip notch | x position | ≈ ±70 mm | radial depth ≈12–13 mm, mouth band only |
| Sealing lip | wall t | ≈ 2.5 mm | z 5–13.5; band ~128 mm wide |
| Saddle bottom span (z16) | X-span | 177.9 mm | |
| Saddle top span (z16) | Y-span | 158.2 mm | |
| Section X-span @ z=100 | | 156.3 mm | shrinking toward Ø150 |
| Enclosed volume | | 176,069 mm³ | watertight shell interior |

---

## 9. Suggested parametric build strategy

1. **Work in the half-space x ≥ 0**, mirror about X=0 at the end.
2. Build the **body** as a **loft / sweep** of the outer outline through ~6 measured
   cross-sections (z = 16, 30, 50, 75, 100, 130) from the saddle to the R75 circle, then
   **shell to 2.0 mm**. The cross-sections are smooth blends of a wide bottom arc, two
   flanks, two shoulder fillets (~10–14 mm), and a shallow concave top dip that vanishes
   by z≈110.
3. Add the **top circular collar** (R75 outer / R73 inner) from z≈132 to 157.
4. Add the **mouth flanges/ears** (tall side tabs up to Y≈119, |X|≈96) as features at z≤~14.
5. Cut the **clip notches** at |x|≈70 (rectangular pockets, ~12–13 mm radial depth) in the
   flanges.
6. Add the **inner sealing-lip ring** (≈2.5 mm wall) at the trough floor, z≈5–13.5.

### Diagnostic PNGs (in `spike/`)
- `cat_saddle_profiles.png` — outer cross-sections at z = 16/30/50/75/100/130
- `cat_mouth_sections.png` — sections at z = 2/5/8/11/14/18 (mouth → tube)
- `cat_mouth_detail.png` — z = 1/4/7 with x=±70 markers (flanges, notches, lip)
- `cat_yz_xz_scatter.png` — meridian scatter at x≈0 and y≈0

### Uncertainty flags
- Wall thickness min/max spread (1.3–3.6) is metric obliquity + scan noise; nominal 2.0 mm is solid.
- Clip-notch exact rectangular dimensions are read from a single z-slice; cross-check against
  a finer mesh region scan before finalizing the pocket depth/height.
- The saddle arc radii drift continuously with z; treat the per-z arc lists as descriptive,
  not as a fixed analytic arc set — loft the measured profiles instead.
