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
from OCC.Core.Bnd import Bnd_Box
from OCC.Core.BRepBndLib import brepbndlib

# --- thresholds (tunable; kept in one place) -------------------------------
FAIL_MAX_DEV  = 0.05   # symmetric Hausdorff > 5% of bbox diag -> fail (primary)
FAIL_VOL_LO   = 0.50   # only extreme volume divergence fails (< 50% or > 200%)
FAIL_VOL_HI   = 2.00
WARN_VOL_LO   = 0.85   # moderate volume divergence -> warn (subtle inaccuracy)
WARN_VOL_HI   = 1.15
WARN_MEAN_DEV = 0.01   # mean deviation > 1% of bbox diag -> warn
SAMPLES       = 20_000  # surface sample points per direction


def step_to_mesh(shape, lin_defl: float | None = None) -> trimesh.Trimesh:
    """Tessellate an OCC shape into a trimesh (for measurement only).

    Deflection defaults to 0.1% of the shape's bbox diagonal so volume
    accuracy is scale-independent.  Pass an explicit value to override.
    """
    if lin_defl is None:
        bb = Bnd_Box()
        brepbndlib.Add(shape, bb)
        diag = bb.CornerMin().Distance(bb.CornerMax())
        lin_defl = max(1e-3, diag * 0.001)   # 0.1% of part size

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


def compare_meshes(input_tm, output_tm, n: int = SAMPLES,
                   solid_valid: bool | None = None) -> FidelityReport:
    """Measure fidelity between two meshes.

    solid_valid: authoritative watertightness from BRepCheck_Analyzer (passed
    by verify_fidelity for real OCC solids).  When None, falls back to
    trimesh's is_watertight on the output mesh — reliable for synthetic
    trimesh fixtures but not for raw OCC tessellations.
    """
    inp = _as_trimesh(input_tm)
    out = _as_trimesh(output_tm)

    # Watertightness: trust BRepCheck when available; fall back to trimesh.
    watertight = bool(solid_valid) if solid_valid is not None else bool(out.is_watertight)

    diag = float(np.linalg.norm(inp.extents)) or 1.0
    dev = _deviation(inp, out, n) / diag
    mean_dev, max_dev = float(dev.mean()), float(dev.max())

    in_vol = abs(float(inp.volume)) or 1e-9
    vol_ratio = abs(float(out.volume)) / in_vol
    area_ratio = float(out.area) / (float(inp.area) or 1e-9)
    bbox_dev = tuple(np.round(out.extents - inp.extents, 4))

    fail, messages = False, []
    if max_dev > FAIL_MAX_DEV:
        fail = True
        messages.append(
            f"surface deviates up to {max_dev * 100:.1f}% of part size "
            f"(limit {FAIL_MAX_DEV * 100:.0f}%) — output does not resemble input")
    if not (FAIL_VOL_LO <= vol_ratio <= FAIL_VOL_HI):
        fail = True
        messages.append(
            f"volume is {vol_ratio * 100:.0f}% of input (far outside tolerance)")

    if fail:
        verdict = "fail"
    else:
        verdict = "pass"
        if not watertight:
            verdict = "warn"
            messages.append("output solid is not a valid closed solid")
        if mean_dev > WARN_MEAN_DEV:
            verdict = "warn"
            messages.append(
                f"mean surface deviation {mean_dev * 100:.2f}% exceeds "
                f"{WARN_MEAN_DEV * 100:.0f}%")
        if not (WARN_VOL_LO <= vol_ratio <= WARN_VOL_HI):
            verdict = "warn"
            messages.append(
                f"volume is {vol_ratio * 100:.0f}% of input — possible inaccuracy")

    score = float(max(0.0, min(1.0, 1.0 - max_dev / FAIL_MAX_DEV)))
    return FidelityReport(verdict, score, vol_ratio, area_ratio, mean_dev,
                          max_dev, bbox_dev, watertight, messages)


def verify_fidelity(input_mesh, solid, n: int = SAMPLES) -> FidelityReport:
    """Compare a built OCC solid against the input mesh it was built from.

    Watertightness is determined by BRepCheck_Analyzer on the OCC solid —
    the authoritative source — rather than trimesh's is_watertight, which
    returns False for all raw OCC tessellations due to un-merged shared
    vertices across face boundaries.
    """
    from OCC.Core.BRepCheck import BRepCheck_Analyzer
    valid = BRepCheck_Analyzer(solid).IsValid()
    return compare_meshes(_as_trimesh(input_mesh), step_to_mesh(solid), n,
                          solid_valid=valid)


class LowFidelityError(RuntimeError):
    """Raised when reconstruction fidelity is unacceptable and on_fail='raise'."""

    def __init__(self, report: "FidelityReport"):
        self.report = report
        super().__init__(report.summary())


def apply_fail_policy(report: "FidelityReport", on_fail: str = "warn") -> None:
    """Enforce the fidelity verdict. on_fail in {'raise','warn','ignore'}."""
    if report.verdict != "fail":
        return
    if on_fail == "raise":
        raise LowFidelityError(report)
    if on_fail == "warn":
        import warnings
        warnings.warn(f"reSHape low-fidelity output:\n{report.summary()}",
                      stacklevel=2)
    # "ignore": do nothing
