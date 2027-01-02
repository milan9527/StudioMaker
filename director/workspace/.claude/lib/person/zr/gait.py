"""gait.py act.npz.. : how he walks, against healthy men (Murray 1964, Perry): side sway of the hips 4-5 cm, up and down 4-5 cm, trunk tilt to the sides 2-3 deg each way, head still; feet do not slide"""
import sys,numpy as np; g=np.load("rig.npz",allow_pickle=True); K={str(n):i for i,n in enumerate(g["keep"])}; RB=g["R"]; PB=g["P"]
def rep(f,a=None,b=None):
    z=np.load(f); L=int(z["lead"]); G=z["G"][L:].astype(float)[a:b]; P=z["P"][L:].astype(float)[a:b]; t=np.arange(len(G))/24.; R=lambda n:G[:,K[n]][:,:3,:3]; det=lambda x:x-np.polyval(np.polyfit(t,x,1),t); up=lambda n:R(n)[:,:,2]; deg=np.degrees; d=P[-1,0,:2]-P[0,0,:2]; d/=np.linalg.norm(d); s=np.array([-d[1],d[0]]); cm=lambda x:round(float(np.ptp(x)*100),1); roll=lambda n:deg(np.arcsin(np.clip(up(n)[:,:2]@s,-1,1))); pit=lambda n:deg(np.arcsin(np.clip(up(n)[:,:2]@d,-1,1))); yaw=lambda n:deg(np.unwrap(np.arctan2(-R(n)[:,:2,1]@s,-R(n)[:,:2,1]@d)))
    hp=(P[:,K["l_upleg"]]+P[:,K["r_upleg"]])/2; hd=P[:,K["c_head"]]; fl,fr=P[:,K["l_foot"]],P[:,K["r_foot"]]; print("==",f,len(t),"frames; speed m/s",round(float(np.linalg.norm(P[-1,0,:2]-P[0,0,:2])/t[-1]),2)); print(" hips: to the sides cm",cm(det(hp[:,:2]@s)),"up/down",cm(det(hp[:,2]))," head: to the sides",cm(det(hd[:,:2]@s)),"up/down",cm(det(hd[:,2])))
    for n in("root","c_spine3","c_head"): r,p,y=roll(n),pit(n),yaw(n); print(f"  {n:9} tilt sideways {r.min():.1f}..{r.max():.1f}  forward {p.min():.1f}..{p.max():.1f}  turn {y.min():.1f}..{y.max():.1f}")
    sl=[]; 
    for q in("l_ball","r_ball"): x=P[:,K[q]]; lo=x[:,2]<np.percentile(x[:,2],12)+.006; v=np.linalg.norm(np.diff(x[:,:2],axis=0),axis=1)*24; c=lo[1:]&lo[:-1]; sl.append(round(float(np.median(v[c])*100),1) if c.any() else None)
    print("  standing feet slide cm/s",sl,"step width cm",round(float(np.median(np.abs((fl-fr)[:,:2]@s))*100),1),"wrists swing cm",[cm((P[:,K[q]]-hp)[:,:2]@d) for q in("l_wrist","r_wrist")])
if __name__=="__main__": [rep(f) for f in sys.argv[1:]]
