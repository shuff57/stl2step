from build123d import *
BORE=64.0; ROOT=65.5
MERIDIAN=[(BORE,0.0),(71.5,0.0),(71.5,2.0),(73.5,16.0),(73.5,17.0),
          (ROOT,19.0),(ROOT,53.0),(66.0,54.0),(66.0,56.9),(BORE,56.9),(BORE,0.0)]
with BuildPart() as body:
    with BuildSketch(Plane.XZ):
        with BuildLine():
            Polyline(MERIDIAN)
        make_face()
    revolve(axis=Axis.Z)
p=body.part
bb=p.bounding_box()
print("revolve-only: valid",p.is_valid,"vol %.0f"%p.volume,"faces",len(p.faces()))
print("bbox min",[round(v,2) for v in bb.min.to_tuple()],"max",[round(v,2) for v in bb.max.to_tuple()])
