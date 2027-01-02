from touch_ import *; th=np.load("two.npz")["th"][50]; G,_,P=mats(T_(th[None])); B=handpts("r_",G[0]); N=normals(B,F_,0); ar=np.load("/home/ec2-user/lab/zb/d/arm.npz"); n=np.array([0,-1.,0]); N*=1
# sign by a point in front: the back of the right hand looks away from him
c0=(P[0,K["l_wrist"]]+P[0,K["r_wrist"]])/2; near=np.linalg.norm(B-c0,axis=1)<.04; fr=B[near][:,1].argmin(); N*=np.sign(-N[near][fr,1]); t=th.copy()
for f in FI[:4]:
    for j,v in(("1_rz",.06),("2_rz",.06),("3_rz",.03)): t[PN.index("l_"+f+j)]=v
C=Closer("l_",t,B,N); s=C.slide(n); print("move the left palm outwards by mm",round(s*1000,1)); o={f:C.bend(f,("1_rz","2_rz","3_rz"),(.0,.02,.02),(.75,.45,.22),-1.,n*s) for f in FI[:4]}; print({f:[round(float(C.th[PN.index("l_"+f+j)]),2) for j in("1_rz","2_rz","3_rz")] for f in FI[:4]}); print("depths mm",{f:round(C.depth(C.at(C.th,C.part[f])+n*s,1.),1) for f in FI},"palm",round(C.depth(C.at(C.th,C.palm)+n*s,1.),1))
json.dump(dict(TK=.044+s,**{f+j:float(C.th[PN.index("l_"+f+j)]) for f in FI[:4] for j in("1_rz","2_rz","3_rz")}),open("clasp.json","w"))
