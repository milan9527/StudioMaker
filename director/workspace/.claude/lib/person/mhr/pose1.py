"""pose1.py : the man's left hand, flat (for the picture) and hanging at ease -> poses.npz (metres, before the size of the man)"""
from mh import *
import json
ID={40:2.2}; FLAT=dict(thumb0_rz=.10)
REL=dict(index1_rz=.29,index2_rz=.43,index3_rz=.20,middle1_rz=.37,middle2_rz=.53,middle3_rz=.25,ring1_rz=.43,ring2_rz=.59,ring3_rz=.27,pinky1_rz=.46,pinky2_rz=.53,pinky3_rz=.25,index1_ry=-.07,ring1_ry=.07,pinky1_ry=.13,thumb0_rz=.16,thumb0_ry=-.10,thumb1_rz=.14,thumb2_rz=.20,thumb3_rz=.16)
print([ (JN[a],round(float(SW[SI==a].sum()),1)) for a in range(len(JN)) if "l_thumb" in JN[a] or "l_index" in JN[a]]); REL.update(json.loads(sys.argv[1]) if len(sys.argv)>1 else {}); SC=1.06; o={}
J=[JN.index(n) for n in JN if n.startswith("l_") and any(t in n for t in("wrist","thumb","index","middle","ring","pinky"))]; arm=[j for j,n in enumerate(JN) if n.startswith("l_") and ("lowarm" in n or "forearm" in n or "elbow" in n)]; print([JN[a] for a in arm])
v0,j0=run(FLAT,None) if 0 else run({"l_"+a:b for a,b in FLAT.items()},ID); v1,j1=run({"l_"+a:b for a,b in REL.items()},ID); wh=(np.isin(SI,J)*SW).sum(1); wr=j0[JN.index("l_wrist")]; k=(wh>.02)&(np.linalg.norm(v0-wr,axis=1)<.25); k|=((np.isin(SI,arm)*SW).sum(1)>.3)&(np.linalg.norm(v0-wr,axis=1)<.085); f=F[k[F].all(1)]; u=np.unique(f); mp=np.full(len(k),-1); mp[u]=np.arange(len(u)); fi=np.zeros((len(u),5))
for i,n in enumerate(("thumb","index","middle","ring","pinky")): fi[:,i]=(np.isin(SI[u],[j for j,q in enumerate(JN) if q in [f"l_{n}{a}" for a in(1,2,3)]+[f"l_{n}_null"] or (n!="thumb" and 0)])*SW[u]).sum(1)
np.savez("poses.npz",u=u,flat=v0[u]*SC,rel=v1[u]*SC,f=mp[f],jf=j0*SC,jr=j1*SC,names=np.array(JN),fing=fi,hand=wh[u]); print(len(u),"points")
