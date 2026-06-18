from build123d import *
from bd_warehouse.thread import Thread
MIN=(Align.CENTER,Align.CENTER,Align.MIN)
def rpt(tag,p):
    bb=p.bounding_box(); print(f"{tag:22} vol={p.volume:8.0f} rmax={bb.max.X:6.2f} zmax={bb.max.Z:6.2f} valid={p.is_valid}")
with BuildPart() as b:
    Cone(bottom_radius=71.5,top_radius=73.5,height=17,align=MIN); rpt("1 rim cone",b.part)
    with Locations(Pos(0,0,17)): Cylinder(65.5,36,align=MIN)
    rpt("2 +wall",b.part)
    with Locations(Pos(0,0,53)): Cylinder(66,3.9,align=MIN)
    rpt("3 +lip",b.part)
    Cylinder(64,61,align=MIN,mode=Mode.SUBTRACT); rpt("4 -bore",b.part)
    with Locations(Pos(0,0,19)):
        Thread(apex_radius=71.5,apex_width=2.0,root_radius=65.5,root_width=6.0,pitch=11.8,length=34,hand="left")
    rpt("5 +thread",b.part)
    Cylinder(80,56.9,align=MIN,mode=Mode.INTERSECT); rpt("6 clip",b.part)
