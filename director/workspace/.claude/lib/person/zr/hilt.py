"""hilt.py : the left hand closed on the hilt: palm pressed on it, every finger bent until it meets it -> hilt.json"""
from touch_ import *; z=np.load("act_two.npz"); L=int(z["lead"]); i=L; th=z["th"][i]; S=np.load("/home/ec2-user/lab/zb/d/sword.npz"); M=z["sword"][i].astype(float); V=np.concatenate([S[k+"_v"] for k in("grip","bronze")]).astype(float); n=len(S["grip_v"]); F=np.concatenate([S["grip_f"],S["bronze_f"]+n]); m=V[:,0]<.205; c=V*[0,1,1]; N=c/np.maximum(np.linalg.norm(c,axis=1,keepdims=True),1e-9)          # away from the middle of the hilt
end=V[:,0]<.0005; N[end]=[-1,0,0]; W=(V@M[:3,:3].T+M[:3,3])[m]; WN=(N@M[:3,:3].T)[m]; W,WN=W[::5],WN[::5]; HJ=json.load(open("hilt.json")) if os.path.exists("hilt.json") else {}
t=th.copy()
for f in FI[:4]:
    for j,v in(("1_rz",.25),("2_rz",.3),("3_rz",.15)): t[PN.index("l_"+f+j)]=v
G,R_,P=mats(T_(th[None])); p=-R_[0,K["l_wrist"]][:,1]; C=Closer("l_",t,W,WN); s=C.slide(p,-.03,.04,-2.0,False); print("palm moves off the hilt by mm",round(s*1000,1)); o={f:round(C.bend(f,("1_rz","2_rz","3_rz"),(.15,.25,.15),(1.45,1.60,1.0),-1.,p*s),2) for f in FI[:4]}
Ix=lambda f:[PN.index("l_"+f+j) for j in("1_rz","2_rz","3_rz")]
for a,b in(("ring","middle"),("pinky","ring")): C.th[Ix(a)]=np.maximum(C.th[Ix(a)],C.th[Ix(b)]*.93)          # no finger stays behind its neighbour
o["thumb"]=round(C.bend("thumb",("0_rz","0_ry","1_rz","2_rz","3_rz"),(.12,-.10,.05,.10,.10),(.30,-.62,.60,.85,.70),-1.5,p*s),2); print(o,{f:round(C.depth(C.at(C.th,C.part[f])+p*s,1.),1) for f in FI}); json.dump(dict(h=HJ.get("h",.034)+s,fingers={f+j:float(C.th[PN.index("l_"+f+j)]) for f in FI for j in("1_rz","2_rz","3_rz")+(("0_rz","0_ry") if f=="thumb" else ())}),open("hilt.json","w"))
