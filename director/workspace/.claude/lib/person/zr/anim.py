"""anim.py : the test of movement: walks, stops, salutes, points -> act.npz (G per frame, flaps) for simulation and pictures"""
from move import *; from wear import Wear; from scipy.ndimage import gaussian_filter1d as gf1
W=np.load("walk.npz")["th"]; Q=np.load("poses.npz"); B=BIND.numpy(); S_=lambda x:np.clip(x,0,1)**3*(np.clip(x,0,1)*(6*np.clip(x,0,1)-15)+10); ty=[PN.index("root_t"+c) for c in "xyz"]; LEAD=30
def blend(keys,n):
    """keys: [(frame, pose)], eased; arms a little behind the trunk"""
    o=np.zeros((n,204)); late=np.array([5. if any(t in p for t in("wrist","index","middle","ring","pinky","thumb","lowarm")) else 2.5 if "elbow" in p or "uparm" in p else 0. for p in PN[:204]])
    f=np.arange(n)[:,None]-late[None]; o[:]=keys[0][1]
    for (a,p),(b,q) in zip(keys,keys[1:]): o+=(q-p)*S_((f-a)/(b-a))
    return o
def br(o): t=np.arange(len(o))/24.; o=o.copy(); o[:,PN.index("spine_bend1")]+=.010*np.sin(t*1.5); o[:,PN.index("neck_bend")]-=.006*np.sin(t*1.5+.4); return o
two=br(np.load("two.npz")["th"])
def pack(nm,th,cyc=False):
    L=blend([(0,B),(LEAD-6,th[0]),(LEAD,th[0])],LEAD); L[:,ty]=th[0][ty]*S_(np.arange(LEAD)/(LEAD-6.))[:,None]+B[ty]*(1-S_(np.arange(LEAD)/(LEAD-6.)))[:,None]; a=np.r_[L,th]; G,Rw,P=mats(T_(a)); w=Wear("rig.npz","../zb/d/"); th_=w.flaps(G); np.savez(nm,G=G.astype(np.float32),flap=th_.astype(np.float32),lead=LEAD,P=P.astype(np.float32),th=a); print(nm,len(a),"flap degrees",np.degrees(th_.max(1))[::12].round(),"lowest sole",round(float(P[:,[K["l_ball"],K["r_ball"]],2].min()),3))
[pack(f"act_{n}.npz",dict(walk=W,two=two)[n]) for n in (sys.argv[1:] or ("walk","two"))]
