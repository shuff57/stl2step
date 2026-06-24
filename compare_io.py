"""Compare a mesh input (3MF/STL) against a STEP output: stats + side-by-side render."""
import sys
import numpy as np
import trimesh

from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.BRepMesh import BRepMesh_IncrementalMesh
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_FACE, TopAbs_SOLID, TopAbs_EDGE, TopAbs_SHELL
from OCC.Core.TopoDS import topods
from OCC.Core.BRep import BRep_Tool
from OCC.Core.TopLoc import TopLoc_Location
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepGProp import brepgprop


def load_step(path):
    reader = STEPControl_Reader()
    if reader.ReadFile(path) != IFSelect_RetDone:
        raise RuntimeError("failed to read STEP")
    reader.TransferRoots()
    shape = reader.OneShape()
    return shape


def count(shape, typ):
    exp = TopExp_Explorer(shape, typ)
    n = 0
    while exp.More():
        n += 1
        exp.Next()
    return n


def step_to_mesh(shape, lin_defl=0.3):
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
            n = tri.NbNodes()
            for i in range(1, n + 1):
                p = tri.Node(i).Transformed(trsf)
                verts.append((p.X(), p.Y(), p.Z()))
            for i in range(1, tri.NbTriangles() + 1):
                a, b, c = tri.Triangle(i).Get()
                faces.append((base + a - 1, base + b - 1, base + c - 1))
        exp.Next()
    return trimesh.Trimesh(vertices=np.array(verts), faces=np.array(faces), process=False)


def stats(m):
    ext = m.bounding_box.extents
    try:
        vol = m.volume
    except Exception:
        vol = float("nan")
    return {
        "verts": len(m.vertices),
        "faces": len(m.faces),
        "bbox": ext,
        "area": m.area,
        "volume": vol,
        "watertight": m.is_watertight,
        "centroid": m.centroid,
    }


def fmt(label, s, extra=""):
    bb = s["bbox"]
    print(f"  {label}")
    print(f"    bbox (mm):   {bb[0]:.3f} x {bb[1]:.3f} x {bb[2]:.3f}")
    print(f"    volume:      {s['volume']:.3f} mm^3")
    print(f"    surf area:   {s['area']:.3f} mm^2")
    print(f"    centroid:    ({s['centroid'][0]:.2f}, {s['centroid'][1]:.2f}, {s['centroid'][2]:.2f})")
    print(f"    tris:        {s['faces']}   watertight: {s['watertight']}")
    if extra:
        print(f"    {extra}")


def render(meshes, labels, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    fig = plt.figure(figsize=(14, 7))
    for idx, (m, lab) in enumerate(zip(meshes, labels)):
        ax = fig.add_subplot(1, 2, idx + 1, projection="3d")
        tris = m.vertices[m.faces]
        col = Poly3DCollection(tris, alpha=1.0, facecolor="#9ec5fe",
                               edgecolor="#1c3d6b", linewidths=0.15)
        ax.add_collection3d(col)
        v = m.vertices
        ctr = v.mean(axis=0)
        r = (v.max(axis=0) - v.min(axis=0)).max() / 2
        for setlim, c in zip((ax.set_xlim, ax.set_ylim, ax.set_zlim), ctr):
            setlim(c - r, c + r)
        ax.set_title(lab, fontsize=11)
        ax.view_init(elev=25, azim=-60)
        try:
            ax.set_box_aspect((1, 1, 1))
        except Exception:
            pass
    fig.tight_layout()
    fig.savefig(out, dpi=110)
    print(f"\n  rendered -> {out}")


def main():
    src, dst, out = sys.argv[1], sys.argv[2], sys.argv[3]
    mesh_in = trimesh.load(src, process=True, force="mesh")
    shape = load_step(dst)
    mesh_out = step_to_mesh(shape)

    print("\n=== INPUT (mesh) ===")
    fmt("3MF/STL", stats(mesh_in))
    print("\n=== OUTPUT (STEP) ===")
    extra = (f"solids: {count(shape, TopAbs_SOLID)}  shells: {count(shape, TopAbs_SHELL)}  "
             f"BREP faces: {count(shape, TopAbs_FACE)}  edges: {count(shape, TopAbs_EDGE)}")
    fmt("STEP", stats(mesh_out), extra)

    # quick deltas
    bi, bo = stats(mesh_in)["bbox"], stats(mesh_out)["bbox"]
    print("\n=== DELTA (output - input) ===")
    print(f"    bbox diff:   {bo[0]-bi[0]:+.3f} x {bo[1]-bi[1]:+.3f} x {bo[2]-bi[2]:+.3f} mm")
    vi, vo = mesh_in.volume, mesh_out.volume
    if vi:
        print(f"    volume:      {vo:.1f} vs {vi:.1f}  ({100*(vo-vi)/vi:+.1f}%)")

    render([mesh_in, mesh_out], ["INPUT  (3MF mesh)", "OUTPUT  (STEP)"], out)


if __name__ == "__main__":
    main()
