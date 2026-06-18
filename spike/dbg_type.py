from build123d import *
from bd_warehouse.thread import Thread
th=Thread(apex_radius=71.5,apex_width=2.0,root_radius=65.5,root_width=6.0,pitch=11.8,length=34,hand="left")
print("type",type(th).__mro__[:3])
print("n solids",len(th.solids())," n faces",len(th.faces()))
shaft=Cylinder(65.5,34,align=(Align.CENTER,Align.CENTER,Align.MIN))
# try explicit fuse of shaft with EACH solid of the thread
from build123d import Part
acc=shaft
for s in th.solids(): acc=acc.fuse(s)
print("shaft.fuse(each thread solid): vol",round(acc.volume), "rmax",round(acc.bounding_box().max.X,1))
# try one-shot fuse with the compound
try:
    f2=shaft.fuse(th); print("shaft.fuse(th): vol",round(f2.volume),"rmax",round(f2.bounding_box().max.X,1))
except Exception as e: print("shaft.fuse(th) ERR",e)
