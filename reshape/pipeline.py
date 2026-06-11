"""Orchestrate the full STL -> STEP conversion."""
from __future__ import annotations

from pathlib import Path

from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_FACE

from .io_mesh import load_mesh
from .segment import segment
from .fit import fit_primitives, Plane, Cylinder, Cone, Sphere, Torus
from .merge import consolidate
from .engraving import strip_engraving
from .build import build_solid
from .export import write_step
from .verify import verify_fidelity, apply_fail_policy, LowFidelityError
from .meshwrap import mesh_to_solid


def _count_faces(shape) -> int:
    exp, n = TopExp_Explorer(shape, TopAbs_FACE), 0
    while exp.More():
        n += 1
        exp.Next()
    return n


def convert(
    stl_path: str | Path,
    step_path: str | Path,
    feature_angle_deg: float = 25.0,
    tol: float | None = None,
    verify: bool = True,
    on_fail: str = "warn",
    fallback: bool = True,
) -> dict:
    """Convert a mesh to a STEP solid. Returns a summary dict.

    Analytic reconstruction is attempted first; if it fails (bad fidelity OR a
    build exception) and `fallback` is True, a faithful tessellated STEP is
    written instead.  `fallback=False` restores strict refusal.
    """
    mesh = load_mesh(stl_path)

    counts = {"regions": 0, "surfaces": 0, "planes": 0, "cylinders": 0,
              "cones": 0, "spheres": 0, "tori": 0}
    analytic_report = None
    solid = None
    analytic_ok = False
    try:
        labels = segment(mesh, feature_angle_deg=feature_angle_deg)
        prims = fit_primitives(mesh, labels, tol=tol)
        merged, face_surface = consolidate(mesh, labels, prims,
                                           return_face_surface=True)
        merged = strip_engraving(mesh, merged, face_surface)
        solid = build_solid(mesh, labels, merged)
        counts = {
            "regions": int(labels.max()) + 1,
            "surfaces": len(merged),
            "planes": sum(isinstance(p, Plane) for p in merged),
            "cylinders": sum(isinstance(p, Cylinder) for p in merged),
            "cones": sum(isinstance(p, Cone) for p in merged),
            "spheres": sum(isinstance(p, Sphere) for p in merged),
            "tori": sum(isinstance(p, Torus) for p in merged),
        }
        analytic_report = verify_fidelity(mesh, solid) if verify else None
        analytic_ok = analytic_report is None or analytic_report.verdict != "fail"
    except Exception:
        analytic_ok = False

    if analytic_ok:
        method, report = "analytic", analytic_report
    elif not fallback:
        # strict: refuse, write nothing
        if analytic_report is not None:
            apply_fail_policy(analytic_report, "raise")   # raises LowFidelityError
        raise LowFidelityError(analytic_report) if analytic_report \
            else RuntimeError("analytic reconstruction failed and fallback disabled")
    else:
        solid = mesh_to_solid(mesh)
        report = verify_fidelity(mesh, solid) if verify else None
        method = "mesh-fallback"

    write_step(solid, step_path)
    return {
        **counts,
        "faces": _count_faces(solid),
        "method": method,
        "fidelity": report,
        "analytic_fidelity": analytic_report,
        "output": str(step_path),
    }
