import sys; sys.path.insert(0,"/tmp/y/bl"); import time; T0=time.time()
import bpy; bpy.ops.wm.read_factory_settings(use_empty=True)
exec(open("/tmp/y/bl/arch.py").read())
P_=lambda n:print("STEP",n,round(time.time()-T0),flush=True)
MATS(); J=Jets("jets",SP); pr=niche(); cascade(pr); sp=pool(); hunt(J); P_("niche")
for s in(-1,1):
    tower(s*15.5,-13.5,J); poletree(s*5.75,-17.3); hedge([(s*24,4.3,0),(s*26.5,-3,0),(s*27,-26,0)][::s],3.4)
    for x,y in((8.6,-11.6),(10.6,-10.9)): tiertree(s*x,y)
    for x,y in((11.6,-.6),(20.5,2.6),(22.8,-.5)): cone(s*x,y,R.uniform(3.4,4.4),R.uniform(.8,1.1))
for p in sp: J.jet(p,(0,0,4.6),160,.0095,.02,end=p.z-.1)
P_("towers"); court(); yuanying(20,4.4); P_("yy"); CUR[0]="garden"
for s in(-1,1):
    for y in(8,11.5): tree("tree_small_02",(s*8.5,y,4.4),5.5); tree("pine_tree_01",(s*20,y+2,4.4),8)
    for i in range(9): x=s*R.uniform(10,22); inst(rocks()[i%3],(x,R.uniform(3.9,4.7),0),R.uniform(0,6),R.uniform(.5,1.1)); plant(V((s*R.uniform(10,22),R.uniform(3.0,4.3),0)),R.uniform(.6,1.2))
for i in range(150):
    x=R.uniform(-80,80); y=R.uniform(-34,95)
    if (abs(x)<29 and y<7) or (abs(x)<19 and y<34): continue
    z=4.3 if (abs(x)<24 and y>5) else -.1; tree(R.choice(("pine_tree_01","fir_tree_01","tree_small_02","tree_small_02","island_tree_02")),(x,y,z),R.uniform(8,14.5))
forest(110,-75,75,-34,8,lambda x,y:abs(x)>30.5); forest(420,-170,170,48,230,lambda x,y:True); farhills()
for s in(-1,1):
    for i in range(15): x=s*R.uniform(10.6,23); tree(R.choice(("island_tree_02","island_tree_03","pine_tree_01","tree_small_02")),(x,R.uniform(2.6,4.6) if abs(x)<13 or abs(x)>18.8 else R.uniform(4,4.8),0),R.uniform(2.2,4.4))
    for i in range(26): x=s*R.uniform(9.8,23); inst(rocks()[i%3],(x,R.uniform(1.6,4.4) if abs(x)<13 or abs(x)>19 else 4.6,-.05),(0,0,R.uniform(0,6)),(R.uniform(.5,1.1),R.uniform(.5,1.),R.uniform(.7,1.9)))
box("far",-900,900,-300,900,-.25,-.13,GR,0); J.build("water"); P_("all"); finish("/tmp/y/dsf.blend"); P_("saved")
