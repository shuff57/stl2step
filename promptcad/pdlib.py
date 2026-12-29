"""Parametric building blocks for FreeCAD 1.1 (runs INSIDE freecadcmd).

Every dimension lives in a Spreadsheet ("Params") and every sketch is fully
constrained with its dims bound to that spreadsheet. That combination is what
makes a generated PartDesign tree both GUI-editable AND reliable to generate:
change a cell in FreeCAD, the whole model rebuilds.

Import from a macro run via freecadcmd:

    import sys; sys.path.insert(0, r"<...>/promptcad")
    from pdlib import *
    doc, P = new_part("mybox", w=60, d=40, h=12, wall=2.4)
    body = add_body(doc)
    outer = pad(body, rect(body, P, "w", "d"), P, "h")
    import os
    finish(doc, "mybox", out_dir=os.environ["PROMPTCAD_OUT"])
"""
import os
import FreeCAD as App
import Sketcher
import Part
from FreeCAD import Vector

ORIGIN = (-1, 1)  # sketch-origin point reference (geo -1, point 1)


# --------------------------------------------------------------------------- #
# params
# --------------------------------------------------------------------------- #
class Params:
    """Spreadsheet-backed params. .e(name) -> expression, .v(name) -> float."""

    def __init__(self, sheet, values):
        self.sheet = sheet
        self._alias = {}   # user name -> real spreadsheet alias
        self._val = {}
        for row, (name, val) in enumerate(values.items(), 1):
            sheet.set(f"A{row}", name)
            sheet.set(f"B{row}", repr(float(val)))
            alias = self._safe_alias(sheet, f"B{row}", name)
            self._alias[name] = alias
            self._val[name] = float(val)

    @staticmethod
    def _safe_alias(sheet, cell, name):
        # FreeCAD rejects some short/reserved aliases (e.g. "w","d","h").
        for candidate in (name, "p_" + name):
            try:
                sheet.setAlias(cell, candidate)
                return candidate
            except Exception:
                continue
        raise ValueError(f"could not alias {name!r}")

    def e(self, name):
        return f"Params.{self._alias[name]}"

    def v(self, name):
        return self._val[name]


def new_part(name, **values):
    """Create a document + Params spreadsheet. Returns (doc, Params)."""
    doc = App.newDocument(name)
    sheet = doc.addObject("Spreadsheet::Sheet", "Params")
    P = Params(sheet, values)
    doc.recompute()
    return doc, P


def add_body(doc, name="Body"):
    return doc.addObject("PartDesign::Body", name)


# --------------------------------------------------------------------------- #
# sketches (fully constrained, spreadsheet-bound)
# --------------------------------------------------------------------------- #
def _new_sketch(body, name):
    return body.newObject("Sketcher::SketchObject", name)


def _rect_geo(sk, hw, hd):
    """4-line closed rectangle centered on local origin, corners at +-hw/+-hd."""
    sk.addGeometry([
        Part.LineSegment(Vector(-hw, -hd, 0), Vector(hw, -hd, 0)),
        Part.LineSegment(Vector(hw, -hd, 0), Vector(hw, hd, 0)),
        Part.LineSegment(Vector(hw, hd, 0), Vector(-hw, hd, 0)),
        Part.LineSegment(Vector(-hw, hd, 0), Vector(-hw, -hd, 0)),
    ], False)
    for i in range(4):
        sk.addConstraint(Sketcher.Constraint("Coincident", i, 2, (i + 1) % 4, 1))
    sk.addConstraint(Sketcher.Constraint("Horizontal", 0))
    sk.addConstraint(Sketcher.Constraint("Horizontal", 2))
    sk.addConstraint(Sketcher.Constraint("Vertical", 1))
    sk.addConstraint(Sketcher.Constraint("Vertical", 3))
    # center on origin: symmetric opposite corners about the sketch origin
    sk.addConstraint(Sketcher.Constraint("Symmetric", 0, 1, 2, 1, ORIGIN[0], ORIGIN[1]))


def rect(body, P, w, d, name="Sketch", support=None):
    """Fully-constrained rectangle centered on origin, W x D bound to Params.

    support=None -> lies on XY. support=(feature,"FaceN") -> attached to that face.
    """
    sk = _new_sketch(body, name)
    if support is not None:
        sk.AttachmentSupport = [(support[0], (support[1],))]
        sk.MapMode = "FlatFace"
    _rect_geo(sk, P.v(w) / 2.0, P.v(d) / 2.0)
    cw = sk.addConstraint(Sketcher.Constraint("DistanceX", 0, 1, 0, 2, P.v(w)))
    cd = sk.addConstraint(Sketcher.Constraint("DistanceY", 1, 1, 1, 2, P.v(d)))
    sk.renameConstraint(cw, name + "_w")
    sk.renameConstraint(cd, name + "_d")
    sk.setExpression(f"Constraints.{name}_w", P.e(w))
    sk.setExpression(f"Constraints.{name}_d", P.e(d))
    body.Document.recompute()
    return sk


def circle(body, P, r, cx=0.0, cy=0.0, name="Sketch", support=None):
    """Fully-constrained circle, radius bound to Params, centered at (cx,cy) local."""
    sk = _new_sketch(body, name)
    if support is not None:
        sk.AttachmentSupport = [(support[0], (support[1],))]
        sk.MapMode = "FlatFace"
    sk.addGeometry([Part.Circle(Vector(cx, cy, 0), Vector(0, 0, 1), max(P.v(r), 0.1))], False)
    cx_i = sk.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, 0, 3, cx))
    cy_i = sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, 0, 3, cy))
    sk.renameConstraint(cx_i, name + "_x")
    sk.renameConstraint(cy_i, name + "_y")
    cr = sk.addConstraint(Sketcher.Constraint("Radius", 0, P.v(r)))
    sk.renameConstraint(cr, name + "_r")
    sk.setExpression(f"Constraints.{name}_r", P.e(r))
    body.Document.recompute()
    return sk


# --------------------------------------------------------------------------- #
# features
# --------------------------------------------------------------------------- #
def pad(body, sketch, P, length, name="Pad", reversed=False, midplane=False):
    p = body.newObject("PartDesign::Pad", name)
    p.Profile = sketch
    p.setExpression("Length", P.e(length))
    p.Reversed = reversed
    p.Midplane = midplane
    sketch.Visibility = False
    body.Document.recompute()
    return p


def pocket(body, sketch, P, depth, name="Pocket", through=False):
    pk = body.newObject("PartDesign::Pocket", name)
    pk.Profile = sketch
    if through:
        pk.Type = "ThroughAll"
    else:
        pk.setExpression("Length", P.e(depth))
    sketch.Visibility = False
    body.Document.recompute()
    return pk


def top_face(feature):
    """Name ('FaceN') of the highest planar face pointing +Z. For attaching a
    pocket/boss to the top of a solid without hard-coding a face index."""
    best_z, best_i = None, 0
    for i, f in enumerate(feature.Shape.Faces):
        try:
            n = f.normalAt(0, 0)
        except Exception:
            continue
        if n.z > 0.9 and f.Surface.TypeId == "Part::GeomPlane":
            z = f.CenterOfMass.z
            if best_z is None or z > best_z:
                best_z, best_i = z, i
    return f"Face{best_i + 1}"


def fillet_all_vertical_edges(feature, P, radius, name="Fillet"):
    """Fillet the vertical (Z-parallel) edges — the four corners of a box."""
    # FreeCAD 1.1 can invalidate the first generated edge references on the
    # first width edit. Recompute the spreadsheet dependencies twice before
    # capturing the pad's edges, without changing any user dimensions.
    for _ in range(2):
        P.sheet.touch()
        feature.Document.recompute()
    edges = []
    for i, e in enumerate(feature.Shape.Edges):
        try:
            d = e.tangentAt(e.FirstParameter)
        except Exception:
            continue
        if abs(d.z) > 0.9:
            edges.append(f"Edge{i + 1}")
    body = feature.getParentGeoFeatureGroup()
    fl = body.newObject("PartDesign::Fillet", name)
    fl.Base = (feature, edges)
    fl.setExpression("Radius", P.e(radius))
    body.Document.recompute()
    return fl


# --------------------------------------------------------------------------- #
# measurement: assert critical features against the resolved spec
# --------------------------------------------------------------------------- #
def measure_features(feature):
    """Deduped cylindrical faces as [{r,x,y}, ...], sorted. Use to VERIFY a
    hole/bore pattern matches the spec — the preview PNG can't show small holes,
    so this is the real gate for hole-critical parts.

    Note: convex fillet rounds are also cylinders; filter by radius against your
    spec (e.g. keep r within tolerance of the intended hole radius).
    """
    shape = feature.Shape if hasattr(feature, "Shape") else feature
    seen, out = set(), []
    for f in shape.Faces:
        s = f.Surface
        if s.TypeId == "Part::GeomCylinder":
            c = s.Center
            key = (round(s.Radius, 3), round(c.x, 3), round(c.y, 3))
            if key not in seen:
                seen.add(key)
                out.append({"r": round(s.Radius, 3), "x": round(c.x, 3), "y": round(c.y, 3)})
    return sorted(out, key=lambda d: (d["r"], d["x"], d["y"]))


# --------------------------------------------------------------------------- #
# finish: verify + export
# --------------------------------------------------------------------------- #
def finish(doc, name, out_dir, tip=None):
    """Recompute, geometric-verify, export STEP + STL + FCStd, write result.json.

    Returns the result dict. STL is for the preview renderer (trimesh).
    """
    import json
    doc.recompute()
    body = doc.getObject("Body") or next(
        (o for o in doc.Objects if o.TypeId == "PartDesign::Body"), None)
    tip = tip or (body.Tip if body else None)

    errors = [f"{o.Name}: {o.State}" for o in doc.Objects
              if "Invalid" in getattr(o, "State", []) or "Error" in getattr(o, "State", [])]
    # under-constrained sketches are a reliability red flag
    loose = []
    for o in doc.Objects:
        if o.TypeId == "Sketcher::SketchObject":
            dof = o.solve()  # returns 0 on success; use OpenConstraints count
            if getattr(o, "FullyConstrained", True) is False:
                loose.append(o.Name)

    shape = tip.Shape if tip else None
    valid = bool(shape and shape.isValid() and shape.Solids and shape.Volume > 1e-6)
    bbox = shape.BoundBox if shape else None

    # Under the harness, a macro must not publish over a prior successful
    # build before validation. Standalone FreeCAD calls retain their out_dir.
    out_dir = os.environ.get("PROMPTCAD_OUT", out_dir)
    os.makedirs(out_dir, exist_ok=True)
    step = os.path.join(out_dir, name + ".step")
    stl = os.path.join(out_dir, name + ".stl")
    fcstd = os.path.join(out_dir, name + ".FCStd")
    if tip:
        Part.export([tip], step)
        import Mesh
        Mesh.export([tip], stl)
    doc.saveAs(fcstd)

    result = {
        "name": name,
        "valid_solid": valid,
        "volume": round(shape.Volume, 2) if shape else 0.0,
        "bbox": [round(bbox.XLength, 2), round(bbox.YLength, 2), round(bbox.ZLength, 2)]
        if bbox else None,
        "recompute_errors": errors,
        "underconstrained_sketches": loose,
        "step": step, "stl": stl, "fcstd": fcstd,
        "PASS": valid and not errors and not loose,
    }
    with open(os.path.join(out_dir, name + ".result.json"), "w") as f:
        json.dump(result, f, indent=2)
    App.Console.PrintMessage("RESULT " + json.dumps(result) + "\n")
    return result


# --------------------------------------------------------------------------- #
# self-check: build a real hollow mount enclosure, assert it holds together
# --------------------------------------------------------------------------- #
def _demo(out_dir):
    # enclosure that MOUNTS TO a wall (back holes) and HOLDS a board INSIDE (cavity)
    doc, P = new_part(
        "demo_enclosure",
        out_w=64, out_d=48, out_h=22, wall=2.4, cav_h=18, fillet=3, hole_r=2.1)
    body = add_body(doc)
    outer = pad(body, rect(body, P, "out_w", "out_d"), P, "out_h")
    fl = fillet_all_vertical_edges(outer, P, "fillet")
    # cavity from the top
    inner = rect(body, P, "out_w", "out_d", name="Cavity",
                 support=(fl, top_face(fl)))
    # shrink cavity by 2*wall: bind via expression on its own dims
    inner.setExpression("Constraints.Cavity_w", f"{P.e('out_w')} - 2*{P.e('wall')}")
    inner.setExpression("Constraints.Cavity_d", f"{P.e('out_d')} - 2*{P.e('wall')}")
    doc.recompute()
    pocket(body, inner, P, "cav_h")
    # Test the editable parameter before writing any success report. Increasing
    # the wall must shrink the cavity, then the original volume must return.
    v0 = body.Tip.Shape.Volume
    try:
        P.sheet.set("B4", "4.0")
        doc.recompute()
        v1 = body.Tip.Shape.Volume
        if not v1 > v0:
            raise RuntimeError(f"parametric propagation failed: {v0} -> {v1}")
    finally:
        P.sheet.set("B4", str(P.v("wall")))
        doc.recompute()
    if abs(body.Tip.Shape.Volume - v0) > 1e-6:
        raise RuntimeError("restoring the wall did not restore the original solid")
    res = finish(doc, "demo_enclosure", out_dir)
    if not res["PASS"]:
        raise RuntimeError(f"self-check FAIL: {res}")
    App.Console.PrintMessage(f"SELFCHECK OK  vol {round(v0,2)} -> {round(v1,2)} on wall bump\n")
    return res


if __name__ == "__main__":
    import traceback
    out = os.environ.get("PROMPTCAD_OUT", os.path.dirname(os.path.abspath(__file__)))
    try:
        _demo(out)
    except Exception:
        App.Console.PrintError("SELFCHECK EXC\n" + traceback.format_exc() + "\n")
