GOAL: Reverse-engineer source models 1:1 by thinking like a human engineer.

Learn from the web how mechanical parts are designed and how an engineer breaks an existing part back into the primitives/features it was built from. Don't see a mesh — see the SEQUENCE of decisions that made it: what primitive started this, what plane, what was added/cut in what order, why. Recover design intent, then express it as a clean fully-parametric recipe that regenerates the original 1:1 to tolerance. Non-negotiable: parametric + analytic (no NURBS/bezier or point-cloud fitting, even if it passes the gate); chamfers/drafts are cones, never staircased cylinders; every reconstruction is a feature RECIPE, not a captured surface.

Research widely — papers, standards, CAD/reverse-engineering videos, teardowns:
- Parametric/feature-based CAD ("4D" modeling): feature trees, design intent, parametric history. The "4th dimension" is the ORDER of operations and constraints, not just geometry. Read SolidWorks/Fusion/FreeCAD/Onshape tutorials, OpenCascade/OCCT + B-rep docs, papers on feature recognition, design-intent recovery.
- GD&T, DFM, manufacturing: WHY a part has its features: draft, fillets vs chamfers, machining/molding/casting marks — how it was made tells you how to rebuild it.
- Decomposition into base feature + add/cut ops: sketch plane, extrude/revolve/loft/sweep, boolean cut, pattern/mirror, chamfer/draft.

Then go deeper on six problems this pipeline is stuck on. It sorts any mesh into one of three "part-type vocabularies" by how the cross-section changes up the part: TURNED (revolve an (r,z) meridian; thread=helix sweep, tabs=revolved ramps); PRISMATIC (filleted Box + revolved bore/groove cut + flat box notches + hole/counterbore array); LOFTED (loft analytic arc/line sections for outer+inner walls, subtract = hollow duct).

1. Feature recognition & classification. Read AFR literature (rule-based, graph-based, hint-based, learned: BRepNet, UV-Net, AAGNet). Goal: a principled successor to the "radius-ratio variance" classifier and a path to a 4th+ part type, not one-off heuristics.
2. Robust lofting (OCCT ThruSections). Fragile — needs consistent section structure (K fixed-fraction segments) and anchoring (roll each loop to min-y, force CCW) or it twists/self-intersects. Research section correspondence, twist-free skinning, ruled vs smooth lofts, when sweep-along-guide or shell/offset beats a loft.
3. Compound/residual features — the unsolved part. Every part leaves a residual the vocabulary can't express: the duct MOUTH (saddle flare + bayonet clip-ears + sealing-lip ring), bezel text, flange floor. Research bayonet/clip lugs, gasket grooves, saddle->circle mouths, multi-body/boolean assembly onto a base solid.
4. Symmetry. The duct is a clean mirror about one plane (median resid 0.10mm); right move is model one half then mirror, but the pipeline ignores symmetry. Research symmetry detection (mirror/rotational/translational) and half-modeling for exact symmetry.
5. Parametric profile fitting. The meridian uses greedy line/arc segmentation with a tolerance — NOT spline-through-points (drifts to banned freeform). Research tolerance-driven primitive fitting (lines/arcs/circles/cones) and choosing tolerances from scan noise.
6. Closing the dimensional gap. The turned path runs emit->build->measure->fold-error-back->re-emit, because library primitives read part-specific, so no fixed offset generalizes. Research closed-loop iterative fitting and per-feature tolerance gating (gate each feature vs source, not one global RMS).

VALIDATE against known-good rebuilds: the TURNED bezel (9/9) and PRISMATIC flange (14/14) are solved parametric parts passing per-feature parity gates. Lint every finding against them: any technique must agree with how those two were decomposed or justify improving on them.

For each: deliver the technique AND how an engineer reasons about the part to find the minimal ordered feature set that rebuilds it 1:1.
