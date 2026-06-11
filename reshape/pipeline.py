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
from .verify import verify_fidelity, apply_fail_policy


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
) -> dict:
    """Convert an STL mesh to a STEP solid. Returns a summary dict."""
    mesh = load_mesh(stl_path)
    labels = segment(mesh, feature_angle_deg=feature_angle_deg)
    prims = fit_primitives(mesh, labels, tol=tol)
    merged, face_surface = consolidate(
        mesh, labels, prims, return_face_surface=True
    )
    merged = strip_engraving(mesh, merged, face_surface)
    solid = build_solid(mesh, labels, merged)

    report = verify_fidelity(mesh, solid) if verify else None
    if report is not None:
        apply_fail_policy(report, on_fail)   # raises here if on_fail='raise'
    write_step(solid, step_path)

    return {
        "regions": int(labels.max()) + 1,
        "surfaces": len(merged),
        "planes": sum(isinstance(p, Plane) for p in merged),
        "cylinders": sum(isinstance(p, Cylinder) for p in merged),
        "cones": sum(isinstance(p, Cone) for p in merged),
        "spheres": sum(isinstance(p, Sphere) for p in merged),
        "tori": sum(isinstance(p, Torus) for p in merged),
        "faces": _count_faces(solid),
        "output": str(step_path),
        "fidelity": report,
    }
