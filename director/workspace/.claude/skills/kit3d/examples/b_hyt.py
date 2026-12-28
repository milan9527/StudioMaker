import sys; sys.path.insert(0,"/tmp/y/bl"); import time,json; T0=time.time()
import bpy; bpy.ops.wm.read_factory_settings(use_empty=True)
exec(open("/tmp/y/bl/arch.py").read())
P_=lambda n:print("STEP",n,round(time.time()-T0),flush=True)
MATS(); J=Jets("jets",SP); haiyan(); P_("haiyan"); pos=zodiac(J); hyt_garden(); P_("garden")
figures(pos) if "figures" in globals() else None
forest(420,-170,170,48,230,lambda x,y:True); farhills(); box("far",-900,900,-300,900,-.25,-.15,GR,0); J.build("water"); P_("all"); finish("/tmp/y/hyt.blend"); P_("saved")
