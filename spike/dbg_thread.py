from build123d import *
from bd_warehouse.thread import Thread
BORE=64.0; ROOT=65.5
MERIDIAN=[(BORE,0.0),(71.5,0.0),(71.5,2.0),(73.5,16.0),(73.5,17.0),
          (ROOT,19.0),(ROOT,53.0),(66.0,54.0),(66.0,56.9),(BORE,56.9),(BORE,0.0)]
with BuildPart() as body:
    with BuildSketch(Plane.XZ):
        with BuildLine(): Polyline(MERIDIAN)
        make_face()
    revolve(axis=Axis.Z)
print("after revolve: vol %.0f"%body.part.volume, "zmax %.1f"%body.part.bounding_box().max.Z)
# build thread SEPARATELY, then fuse explicitly
th = Thread(apex_radius=71.5, apex_width=2.0, root_radius=ROOT, root_width=6.0,
            pitch=11.8, length=34, hand="left")
th = Pos(0,0,19) * th
print("thread alone: vol %.0f"%th.volume, "zrange %.1f..%.1f"%(th.bounding_box().min.Z,th.bounding_box().max.Z),
      "rmax %.1f"%th.bounding_box().max.X)
fused = body.part + th
bb=fused.bounding_box()
print("fused: vol %.0f"%fused.volume,"bbox r %.1f zmax %.1f"%(bb.max.X,bb.max.Z),"valid",fused.is_valid)
