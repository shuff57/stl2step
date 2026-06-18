# Handoff — drive the FLANGE to 99.8% coverage (1:1), like the bezel

## Goal
The **bezel** is the validated 1:1 reference: per-feature gate **9/9**, heatmap **99.8%** coverage,
max dev 3.67mm (the floor = the unmodeled embossed "alarm.com" text). Drive the **flange**
(`spike/flange.py`) to the same standard. It's currently at **98.1%** / max **2.08mm** (was 95.6%
before the groove + notch fixes this session). Close the last ~1.7%.

## How the bezel + flange features were fixed (the method — USE THIS)
The winning loop is **heatmap → pin the worst deviation → SECTION it → measure → model the measured
profile (analytic, not a guessed primitive) → rebuild → re-check**. Two section tools exist:
- `spike/section_groove.py` — vertical cut through the bore @22.5deg (misses notches@0/90/.. + corner
  holes@45) → groove (r,z) profile, src vs reb. This is how the groove V-channel was found.
- `spike/section_notch.py` — HORIZONTAL plan-view cuts at z2 / z7 → notch count/angle/width/depth.
  This is how the ramped notch was found.
- `spike/notch_depth.py` (in /tmp originally) — notch radial depth vs z at a notch center.
Angular SAMPLING of the flange interior is unreliable (the square plate edge @r79.5 and the groove
both contaminate it) — **always prefer a section cut** for flange interior features.

What was fixed this session (both via the loop above; see commits 7999753, 00f445e):
1. **Groove** was a rectangular cylinder band (r74.5, z5-7.5) — WRONG. The source is a tapered
   V-CHANNEL: bore r72 ramps ~45deg out to a peak r74.7 @ z6.2 (base frame), back to r73, open to
   the top. Now a REVOLVED inner profile (`BORE_PROFILE`).
2. **Notches** were full-height r75 box cuts — over-cut the bottom (the ~3.3mm red ring @z0). Source
   notch is SOLID below z~4, RAMPS r72@z4 -> r75@z6, full r75 to top. Now a revolved-arc ramped
   cutter (`NOTCH_PROFILE`, `NOTCH_ARC`).

## Remaining residual (what to fix next) — pin the heatmap, it's small + localized
Run `make_dashboard.py`, open the flange Heatmap, read the red pins (or `dash/data.json` hotspots):
- **6 pins @ r72.9, z~8.0 (the bore TOP edge), ~2.08mm** — the dominant residual. This is the
  notch-top / groove-top-opening transition at the top face. SECTION it: a vertical cut through a
  notch (plane on Z @0deg) AND @22.5deg, look at how the bore meets the TOP face (z8.68) vs the
  rebuild. Likely a top chamfer / the notch top edge shape / the bore-top opening (the source bore
  near the top read ~r73, see section_groove.py — there may be a top counterbore or chamfer the
  rebuild doesn't have). Model it into `BORE_PROFILE` (the top end) or the notch top.
- **Corner counterbores / holes** — check the 4 corner holes (r2.54 + r5.14 counterbore @ +-66,+-66)
  in the heatmap; the counterbore depth/diameter may be slightly off. Section a hole vertically.
- **Embossed "Partalarm.Co" text** on the top face — cosmetic, DEFER (this is the flange's analogue
  of the bezel's alarm.com text = the true coverage floor, ~1-2mm over a small area).

## Build a per-feature flange GATE (recommended — makes "1:1" measurable like the bezel)
`spike/parity_features.py` is bezel-specific (rim/thread/lug). The flange has NO per-feature gate
(the dash shows "feature parity: bezel only"). Write `parity_flange.py` (mirror parity_features.py):
measure src vs reb on plate L/W/T, corner R, bore r, groove peak r + z, notch count/angle/depth,
hole positions + counterbore. Gate per-feature, not global coverage. Then the flange has a 1:1
acceptance test like the bezel's 9/9. Wire it into the dash (featParity is bezel-only at index.html).

## Setup (same as the bezel)
- Worktree `C:/Users/shuff/Documents/GitHub/reSHape/.worktrees/build123d-fork`, branch
  `feature/build123d-cadkhana`. Conda env `khana`. Prefix `PYTHONUTF8=1`. Run from worktree root.
- Python `C:/Users/shuff/miniconda3/envs/khana/python.exe`, khana `.../khana/Scripts/khana.exe`.
- **Build:** `khana build spike/flange.py` (exits 0; writes outputs_flange/{assembly,flange}.{stl,step}).
  Printability segfaults OCCT -> it's opt-in via `FLANGE_PRINTABILITY=1` (same fix as bezel).
- **Dashboard:** `python spike/make_dashboard.py` then serve spike/ -> http://127.0.0.1:8765/dash/.
  Flange button; Heatmap shows red pins; Slice cuts on X/Y/Z; the VIEW CUBE (top-right) snaps views;
  Blink flips src/reb. Hard-refresh (Ctrl+Shift+R) after HTML edits.
- **Section tools:** `python spike/section_groove.py` / `section_notch.py` -> spike/*.png.

## Flange model (`spike/flange.py`) — current knobs
`L,W,T=158.98,158.99,8.68 CORNER_R=20`; `BORE_PROFILE` (bore + V-groove revolved inner profile,
`GROOVE_R=74.7 BORE_TOP=73 GZL/GZP/GZU` = groove lower/peak/upper z, origin frame z=base-T/2);
`HOLE_R/CB_R/CB_DEPTH/HX/HY` (corner holes); `NOTCH_R_IN/R_OUT/ARC, NOTCH_RAMP_Z/FULL_Z, NOTCH_PROFILE`
(ramped bayonet notches @0/90/180/270, revolved-arc cutter). Box centered at origin (z -T/2..T/2);
dashboard re-centers base->z0, so base-frame z = origin z + T/2.

## Gotchas (don't relearn)
- Flange interior angular sampling is contaminated by the square plate edge (r79.5) + groove ->
  SECTION cuts only for groove/notch/hole profiles.
- Box centered at origin: convert measured base-frame z (z0=bottom) to origin frame via z - T/2.
- Bore/groove/notch are CUTS -> embed cutters slightly past faces (overshoot z by +-1) to avoid
  coincident-face booleans; the revolved inner profile cuts bore+groove in one shot.
- `revolve(..., revolution_arc=ARC, mode=Mode.SUBTRACT)` for the arc notch; center via Rotation(-ARC/2).
- Auto feature-tree said "5x notch @ [49,121,...]" = a MIS-extraction (plate-edge/corner contamination);
  the real notches are 4 @ 0/90/180/270 (confirmed by section_notch.py).

## Definition of done
Flange heatmap >= 99.5% coverage (ideally 99.8%, matching the bezel), max dev <= ~2mm with the only
residual being the embossed text. A `parity_flange.py` per-feature gate passing all rows. Commit each
feature fix separately with the section evidence (PNG) like the groove/notch commits.
