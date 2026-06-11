"""Stage 7 -- verify: does the reconstructed STEP resemble the input mesh?

Post-build fidelity check. Tessellates the solid, samples both surfaces,
measures symmetric point-to-surface deviation (normalized by the part's
bbox diagonal), and combines it with volume / area / watertightness into a
pass / warn / fail verdict.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import trimesh

from OCC.Core.BRepMesh import BRepMesh_IncrementalMesh
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_FACE
from OCC.Core.TopoDS import topods
from OCC.Core.BRep import BRep_Tool
from OCC.Core.TopLoc import TopLoc_Location

# --- thresholds (tunable; kept in one place) -------------------------------
FAIL_MAX_DEV = 0.05      # symmetric Hausdorff > 5% of bbox diag -> fail
FAIL_VOL_LO = 0.85       # volume ratio outside [lo, hi] -> fail
FAIL_VOL_HI = 1.15
WARN_MEAN_DEV = 0.01     # mean deviation > 1% of bbox diag -> warn
SAMPLES = 20_000         # surface sample points per direction


def step_to_mesh(shape, lin_defl: float = 0.3) -> trimesh.Trimesh:
    """Tessellate an OCC shape into a trimesh (for measurement only)."""
    BRepMesh_IncrementalMesh(shape, lin_defl, False, 0.5, True)
    verts, faces = [], []
    exp = TopExp_Explorer(shape, TopAbs_FACE)
    while exp.More():
        face = topods.Face(exp.Current())
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation(face, loc)
        if tri is not None:
            trsf = loc.Transformation()
            base = len(verts)
            for i in range(1, tri.NbNodes() + 1):
                p = tri.Node(i).Transformed(trsf)
                verts.append((p.X(), p.Y(), p.Z()))
            for i in range(1, tri.NbTriangles() + 1):
                a, b, c = tri.Triangle(i).Get()
                faces.append((base + a - 1, base + b - 1, base + c - 1))
        exp.Next()
    return trimesh.Trimesh(vertices=np.array(verts), faces=np.array(faces),
                           process=False)


@dataclass
class FidelityReport:
    verdict: str                 # "pass" | "warn" | "fail"
    score: float                 # 0..1
    volume_ratio: float
    area_ratio: float
    mean_dev: float              # normalized by bbox diagonal
    max_dev: float               # normalized by bbox diagonal
    bbox_dev: tuple              # (dx, dy, dz) = output - input, mm
    watertight: bool
    messages: list = field(default_factory=list)

    def summary(self) -> str:
        head = {"pass": "PASS", "warn": "WARN", "fail": "FAIL"}[self.verdict]
        lines = [
            f"fidelity: {head}  (score {self.score:.2f})",
            f"  volume ratio : {self.volume_ratio:.3f}",
            f"  area ratio   : {self.area_ratio:.3f}",
            f"  mean dev     : {self.mean_dev * 100:.2f}% of bbox diag",
            f"  max dev      : {self.max_dev * 100:.2f}% of bbox diag",
            f"  watertight   : {self.watertight}",
        ]
        lines += [f"  - {m}" for m in self.messages]
        return "\n".join(lines)


def _as_trimesh(obj) -> trimesh.Trimesh:
    if isinstance(obj, trimesh.Trimesh):
        return obj
    return trimesh.Trimesh(vertices=np.asarray(obj.vertices, float),
                           faces=np.asarray(obj.faces), process=False)


def _deviation(a: trimesh.Trimesh, b: trimesh.Trimesh, n: int) -> np.ndarray:
    """Symmetric surface deviation: sample a->b and b->a, return all distances."""
    da = trimesh.proximity.ProximityQuery(b).on_surface(a.sample(n))[1]
    db = trimesh.proximity.ProximityQuery(a).on_surface(b.sample(n))[1]
    return np.concatenate([np.abs(da), np.abs(db)])


def compare_meshes(input_tm, output_tm, n: int = SAMPLES) -> FidelityReport:
    inp = _as_trimesh(input_tm)
    out = _as_trimesh(output_tm)

    watertight = bool(out.is_watertight)

    diag = float(np.linalg.norm(inp.extents)) or 1.0
    if watertight:
        # Full symmetric deviation: both directions are meaningful.
        dev = _deviation(inp, out, n) / diag
    else:
        # Non-watertight output: sampling from inp into out finds large distances
        # over missing faces — not a geometric mismatch but a topological gap.
        # Measure only the output→input direction (is the output surface close?).
        db = trimesh.proximity.ProximityQuery(inp).on_surface(out.sample(n))[1]
        dev = np.abs(db) / diag
    mean_dev, max_dev = float(dev.mean()), float(dev.max())

    in_vol = abs(float(inp.volume)) or 1e-9
    # trimesh volume is unreliable for non-watertight meshes; skip the volume
    # ratio check in that case (topology flag already captures the problem).
    vol_ratio = abs(float(out.volume)) / in_vol if watertight else 1.0
    area_ratio = float(out.area) / (float(inp.area) or 1e-9)
    bbox_dev = tuple(np.round(out.extents - inp.extents, 4))

    messages, fail = [], False
    if max_dev > FAIL_MAX_DEV:
        fail = True
        messages.append(
            f"surface deviates up to {max_dev * 100:.1f}% of the part size "
            f"(limit {FAIL_MAX_DEV * 100:.0f}%) — output does not resemble input")
    if watertight and not (FAIL_VOL_LO <= vol_ratio <= FAIL_VOL_HI):
        fail = True
        messages.append(
            f"volume is {vol_ratio * 100:.0f}% of the input "
            f"(expected {FAIL_VOL_LO * 100:.0f}-{FAIL_VOL_HI * 100:.0f}%)")

    if fail:
        verdict = "fail"
    elif mean_dev > WARN_MEAN_DEV or not watertight:
        verdict = "warn"
        if not watertight:
            messages.append("output solid is not watertight")
        if mean_dev > WARN_MEAN_DEV:
            messages.append(
                f"mean surface deviation {mean_dev * 100:.2f}% exceeds "
                f"{WARN_MEAN_DEV * 100:.0f}%")
    else:
        verdict = "pass"

    score = float(max(0.0, min(1.0, 1.0 - max_dev / FAIL_MAX_DEV)))
    return FidelityReport(verdict, score, vol_ratio, area_ratio, mean_dev,
                          max_dev, bbox_dev, watertight, messages)


def verify_fidelity(input_mesh, solid, n: int = SAMPLES) -> FidelityReport:
    """Compare a built OCC solid against the input mesh it was built from."""
    return compare_meshes(_as_trimesh(input_mesh), step_to_mesh(solid), n)
