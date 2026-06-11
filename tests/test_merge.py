"""Stage 3b -- consolidate: merge fragmented same-surface regions.

Real parts fragment a single flat face into many regions (engraved text,
chamfers, tessellation). consolidate() must regroup regions that describe the
same analytic surface into one primitive (refit from the union) and drop size
slivers, so the builder sees one face per real surface.

We simulate fragmentation by splitting each true region of the plate into
pieces, then assert consolidation recovers the original 8 primitives and a
clean watertight solid.
"""
from pathlib import Path

import numpy as np
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_FACE, TopAbs_SOLID
from OCC.Core.BRepCheck import BRepCheck_Analyzer
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepGProp import brepgprop

from stl2step.io_mesh import load_mesh
from stl2step.segment import segment
from stl2step.fit import fit_primitives, Plane, Cylinder
from stl2step.merge import consolidate
from stl2step.build import build_solid

FIXTURE = Path(__file__).parent / "fixtures" / "plate.stl"


def _fragment(labels: np.ndarray, pieces: int = 3) -> np.ndarray:
    """Split every region into up to `pieces` sub-regions by face index."""
    out = np.zeros_like(labels)
    nxt = 0
    for r in range(labels.max() + 1):
        idx = np.where(labels == r)[0]
        for k, chunk in enumerate(np.array_split(idx, min(pieces, len(idx)))):
            out[chunk] = nxt + k
        nxt += min(pieces, len(idx))
    return out


def _count(shape, typ):
    exp, n = TopExp_Explorer(shape, typ), 0
    while exp.More():
        n += 1
        exp.Next()
    return n


def test_fragmentation_helper_actually_fragments():
    mesh = load_mesh(FIXTURE)
    labels = segment(mesh)
    frag = _fragment(labels)
    assert frag.max() + 1 > labels.max() + 1  # more regions than real faces


def test_consolidate_recovers_six_planes_two_cylinders():
    mesh = load_mesh(FIXTURE)
    frag = _fragment(segment(mesh))
    prims = fit_primitives(mesh, frag)
    assert len(prims) > 8  # fragmented

    merged = consolidate(mesh, frag, prims)
    assert sum(isinstance(p, Plane) for p in merged) == 6
    assert sum(isinstance(p, Cylinder) for p in merged) == 2


def test_consolidated_cylinder_radius_is_accurate():
    mesh = load_mesh(FIXTURE)
    frag = _fragment(segment(mesh))
    merged = consolidate(mesh, frag, fit_primitives(mesh, frag))
    for c in [p for p in merged if isinstance(p, Cylinder)]:
        assert abs(c.radius - 4.0) < 1e-2


def test_build_from_consolidated_is_clean_solid():
    mesh = load_mesh(FIXTURE)
    frag = _fragment(segment(mesh))
    merged = consolidate(mesh, frag, fit_primitives(mesh, frag))

    solid = build_solid(mesh, frag, merged)
    assert _count(solid, TopAbs_SOLID) == 1
    assert _count(solid, TopAbs_FACE) == 8
    assert BRepCheck_Analyzer(solid).IsValid()

    props = GProp_GProps()
    brepgprop.VolumeProperties(solid, props)
    assert abs(abs(props.Mass()) - 10994.0) < 50.0
