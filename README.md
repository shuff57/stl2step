# stl2step

Convert STL triangle meshes of **mechanical / prismatic parts** into **STEP BREP
solids with true analytic geometry** — real planes and cylinders with analytic
edges (lines, circles), not faceted triangles wrapped as faces.

This is a "Tier-3" converter: it performs surface reconstruction (feature
recognition), scoped to the tractable prismatic case. See
`docs/plans/2026-06-11-stl2step-design.md` for the full design.

## What it does

```
STL mesh
  -> preprocess   merge verts, per-face normals, adjacency
  -> segment      region-grow triangles across smooth edges -> one region/surface
  -> fit          RANSAC plane / cylinder per region (+ scipy refine)
  -> build        feed analytic surfaces to OpenCASCADE MakerVolume ->
                  exact analytic-edge intersections -> watertight solid
  -> export       write STEP (AP214)
```

On the bundled test part (a plate with two through-holes) the output is a single
watertight solid: **6 planes + 2 cylinders, 8 analytic-edge faces, 0 splines.**

## Scope (v1)

- **Fits:** planes + cylinders. Covers most machined faces, slots, bosses, round holes.
- **Not yet:** cones, spheres, tori (next), fillets/chamfers (deferred), organic
  freeform surfaces (out of scope).
- Planar faces are sized to the part bounding box, so v1 is strongest on convex /
  simple prismatic parts; deep pockets and steps are future work.

## Install

`pythonocc-core` requires conda:

```bash
conda create -n stl2step -c conda-forge python=3.11 \
    pythonocc-core=7.8.1 trimesh numpy scipy pytest -y
conda activate stl2step
pip install -e .
```

## Usage

```bash
stl2step part.stl -o part.step
# options: --feature-angle 25   --tol 0.5
```

## Develop / test

```bash
python tests/make_fixtures.py   # (re)generate the ground-truth plate
pytest -q                       # 19 tests, one suite per pipeline stage
```

Tests assert against *known* ground truth (we build the BREP, mesh it, then
check the converter recovers it) — correctness is verified by assertion, not by
eye.
