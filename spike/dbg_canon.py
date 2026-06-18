from build123d import *
from bd_warehouse.thread import Thread
def rpt(t,p): bb=p.bounding_box(); print(f"{t:26} vol={p.volume:8.0f} rmax={bb.max.X:6.2f} z={bb.min.Z:5.1f}..{bb.max.Z:5.1f}")
# canonical: shaft cylinder at root radius + thread
th=Thread(apex_radius=71.5,apex_width=2.0,root_radius=65.5,root_width=6.0,pitch=11.8,length=34,hand="left")
rpt("thread alone",th)
shaft=Cylinder(65.5,34,align=(Align.CENTER,Align.CENTER,Align.MIN))
rpt("shaft alone",shaft)
a=shaft+th; rpt("shaft + thread (algebra)",a)
# does the thread carry its own core? check inner void
