from build123d import *
from bd_warehouse.thread import Thread
MIN=(Align.CENTER,Align.CENTER,Align.MIN)
with BuildPart() as bodyB:
    Cone(bottom_radius=71.5,top_radius=73.5,height=17,align=MIN)
    with Locations(Pos(0,0,17)): Cylinder(65.5,36,align=MIN)
    with Locations(Pos(0,0,53)): Cylinder(66,3.9,align=MIN)
    Cylinder(64,61,align=MIN,mode=Mode.SUBTRACT)
body=bodyB.part
print("body vol",round(body.volume),"rmax",round(body.bounding_box().max.X,1))
thread=Pos(0,0,19)*Thread(apex_radius=71.5,apex_width=2.0,root_radius=65.5,root_width=6.0,pitch=11.8,length=34,hand="left")
f=body.fuse(thread)
print("after fuse vol",round(f.volume),"rmax",round(f.bounding_box().max.X,1),"zmax",round(f.bounding_box().max.Z,1),"solids",len(f.solids()))
clip=Cylinder(80,56.9,align=MIN)
print("clip vol",round(clip.volume),"z",round(clip.bounding_box().min.Z,1),"..",round(clip.bounding_box().max.Z,1))
g=f.intersect(clip)
print("after intersect vol",round(g.volume),"solids",len(g.solids()))
