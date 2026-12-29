---
name: promptcad
description: Generate a parametric FreeCAD model from a prompt + mate-part specs. Resolve real dimensions (web + confirm), emit a spreadsheet-driven PartDesign macro, verify headless, deliver editable .FCStd + .STEP + preview. Use when the user says "make me a mount/bracket/enclosure/adapter for X that fits Y".
---

# promptcad — prompt → parametric FreeCAD model

Turns "make me a wall mount for a Pi 5 that holds a buck converter inside" into an
editable FreeCAD part. The model is **Spreadsheet-driven**: every dimension is a cell
in a `Params` sheet, every sketch is fully constrained and bound to it — so the user
opens the `.FCStd` and changes a cell, and the whole part rebuilds in the GUI.

**There is no generator program. Claude IS the generator.** You write a short macro
per request using the `pdlib` helpers, then run it through the harness which verifies
it headless. The helpers exist so the fragile part (constrained sketches) can't misfire.

## Workflow (follow every step)

```
1. RESOLVE   read the prompt + mate specs. For each named real part (Pi 5, NEMA 17,
   dims       a connector, a board) WEB-SEARCH its datasheet: envelope, mounting-hole
             pattern + pitch, hole dia. List the numbers you found.
     │
     ▼
2. CONFIRM   show the resolved dims to the user, ONE compact table. Wait for
             "yes"/edits. Never model on unconfirmed hallucinated dims — a wrong
             hole pitch = a wasted print.
     │
     ▼
3. GENERATE  write <name>.py: import pdlib, new_part(...) with every dim as a param,
             build with the helpers (rect/circle → pad/pocket/fillet). Keep the
             PARAMS list human-readable — those become the editable cells.
     │
     ▼
4. VERIFY    python -m promptcad.build <name>.py --name <name> --out <dir>
             Require a zero exit code and check this run's result against
             PASS==true, valid_solid, bbox matches intent,
             recompute_errors==[], underconstrained_sketches==[]. Read the .png.
             HOLE-CRITICAL parts: also MEASURE — the coarse preview can't show
             small holes. Use pdlib.measure_features(body.Tip) and assert the
             bore/hole radii + positions match the resolved spec (pitch, dia)
             before calling finish().
     │  FAIL ─┐
     ▼        │ 5. SELF-HEAL: read <name>.freecad.log for the exception, fix the
   DELIVER    │    macro, rerun. Max 3 attempts, then stop and show the user.
     │  ◄──────┘
     ▼
6. DELIVER   hand over <name>.FCStd (edit in GUI), <name>.step (import anywhere),
             <name>.png (preview). Tell the user which Params cells to tweak.
```

## pdlib API (what your macro may call)

Runs inside `freecadcmd`. Import: `sys.path.insert(0, <promptcad dir>); from pdlib import *`

| call | makes |
|------|-------|
| `doc, P = new_part(name, w=60, d=40, h=12, ...)` | doc + `Params` sheet. `P.e("w")`→expr, `P.v("w")`→float |
| `body = add_body(doc)` | PartDesign Body |
| `rect(body, P, "w", "d", name=, support=None)` | centered fully-constrained rectangle, W×D bound to Params. `support=(feat,"FaceN")` attaches to a face |
| `circle(body, P, "r", cx=, cy=, name=, support=)` | fully-constrained circle; center constraints named `<name>_x/_y` for binding |
| `pad(body, sketch, P, "h", reversed=, midplane=)` | extrude |
| `pocket(body, sketch, P, "depth", through=)` | cut (through=True → ThroughAll) |
| `top_face(feature)` | `"FaceN"` of highest +Z planar face — attach pockets/holes here, don't hard-code indices |
| `fillet_all_vertical_edges(feature, P, "r")` | round the 4 corners |
| `measure_features(feature)` | deduped `[{r,x,y}]` of cylindrical faces — assert hole/bore pattern vs spec |
| `finish(doc, name, out_dir)` | recompute, verify, export STEP+STL+FCStd, write result.json |

**Binding a derived dim** (e.g. cavity = envelope − 2 walls): build the sketch, then
`sk.setExpression("Constraints.<Name>_w", f"{P.e('out_w')} - 2*{P.e('wall')}")`.

## Rules that keep it reliable

- Every dimension goes through `Params`. No magic numbers in geometry — they'd be un-editable.
- Attach pockets/holes with `top_face(feat)`, never a literal `"Face6"` (indices shift).
- Aliases: `Params` auto-prefixes reserved short names (`w`→`p_w`); reference via `P.e()`, never raw.
- Run only trusted macros. They execute Python with your account's permissions.
- Build one part per run. Perform all geometry checks before calling
  `finish(doc, name, os.environ["PROMPTCAD_OUT"])` as the last step. Match
  `name` to `--name`. The temporary directory holds only the managed exports.
- Pick a fresh `--out` directory for a new version after editing a published
  file. The harness checks saved file hashes to protect your changes.
- A failed run leaves the previous successful files in place. Check the command's
  exit status and latest `.freecad.log` before using a saved report. A preview is
  available only if this run supplies a PNG path.
- If `.<name>.building` already exists, check for a running build first. After
  it stops, inspect any `previous` folder and preserve those files before moving
  the interrupted build directory aside.
- The .png is a coarse matplotlib preview (no depth-sort). Trust the geometric gate, not the pixels.

## Try it

```
python -m promptcad.build promptcad/example_mount.py --name pi_mount --out ./promptcad/out
```
builds a wall-mount enclosure (envelope + rounded corners + board cavity + 2 screw holes),
all parameters live in the FCStd's `Params` sheet.

## Known gaps (add when needed, not before)

- Preview is form-only; wire pyrender/trimesh offscreen if a shaded view is needed.
- No boss/standoff-post helper yet (for screwing a board down inside) — add a `post()` helper.
- Hole *patterns* (4-hole rectangular pitch) are hand-placed per macro; fold into a helper if repeated.
