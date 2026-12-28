import sys; sys.path.insert(0,"/tmp/y/bl"); import time; T0=time.time()
import bpy; bpy.ops.wm.read_factory_settings(use_empty=True)
exec(open("/tmp/y/bl/fhsj.py").read()); from shoot import *
MATS(); CMATS(); fanghu(); print("STEP all",round(time.time()-T0)); finish("/tmp/y/fh.blend")
sky(16,120,.6,4.,hdri="kloofendal_48d_partly_cloudy_puresky",rot=0,col=(1,.80,.58)); c=camera((-38,-62,26),(0,18,5),32); setup(1280,720,48); still("/tmp/y/o/w.jpg"); aim(c,(3,-48,3.2),(0,10,8)); c.data.lens=28; still("/tmp/y/o/n.jpg"); aim(c,(13,-6,9.5),(-1,13,11.0)); c.data.lens=30; still("/tmp/y/o/e.jpg")
