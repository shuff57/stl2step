from build123d import *
from bd_warehouse.thread import Thread
MIN=(Align.CENTER,Align.CENTER,Align.MIN)
with BuildPart() as bodyB:
    Cone(bottom_radius=71.5,top_radius=73.5,height=17,align=MIN)
    with Locations(Pos(0,0,17)): Cylinder(65.5,36,align=MIN)
    with Locations(Pos(0,0,53)): Cylinder(66,3.9,align=MIN)
    Cylinder(64,61,align=MIN,mode=Mode.SUBTRACT)
part=bodyB.part
th=Pos(0,0,19)*Thread(apex_radius=71.5,apex_width=2.0,root_radius=65.5,root_width=6.0,pitch=11.8,length=34,hand="left")
for s in th.solids(): part=part.fuse(s)
print("seq fuse: vol",round(part.volume),"rmax",round(part.bounding_box().max.X,1),"zmax",round(part.bounding_box().max.Z,1),"solids",len(part.solids()))
# cut overshoot above z56.9 with a tubular tool (don't touch the bore region)
tool=Pos(0,0,56.9)*Cylinder(200,30,align=MIN)
part=part.cut(tool)
print("after cut: vol",round(part.volume),"zmax",round(part.bounding_box().max.Z,1),"solids",len(part.solids()),"valid",part.is_valid)
