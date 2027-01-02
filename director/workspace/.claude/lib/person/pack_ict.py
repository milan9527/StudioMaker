import json,re,numpy as np
from concurrent.futures import ProcessPoolExecutor
D="/tmp/lab/src/ICT-FaceKit/FaceXModel/"; J=json.load(open(D+"vertex_indices.json")); print(J.keys(),{k:(len(v) if hasattr(v,"__len__") else v) for k,v in J.items()})
def V(n): return np.array([l.split()[1:4] for l in open(D+n+".obj") if l.startswith("v ")],np.float32)
if __name__=="__main__":
    n=V("generic_neutral_mesh"); F=[];FT=[];T=[];M=[];m=""
    for l in open(D+"generic_neutral_mesh.obj"):
        if l.startswith("vt "): T.append(l.split()[1:3])
        elif l.startswith("usemtl"): m=l.split()[1]
        elif l.startswith("f "): p=[x.split("/") for x in l.split()[1:]]; F.append([int(x[0])-1 for x in p]); FT.append([int(x[1])-1 for x in p]); M.append(m)
    ex=J["expressions"]; ids=[f"identity{i:03d}" for i in range(60)]
    with ProcessPoolExecutor(6) as P: A=list(P.map(V,ex+ids))
    E=np.stack([a-n for a in A[:len(ex)]]); I=np.stack([a-n for a in A[len(ex):]])
    Q=np.array([f+[-1]*(4-len(f)) for f in F],np.int32); QT=np.array([f+[-1]*(4-len(f)) for f in FT],np.int32); mats=sorted(set(M)); np.savez_compressed("/tmp/lab/ict.npz",n=n,E=E.astype(np.float32),I=I.astype(np.float32),ex=np.array(ex),F=Q,FT=QT,T=np.array(T,np.float32),M=np.array([mats.index(x) for x in M]),mats=np.array(mats),lm68=np.array(J["idx_to_landmark_verts"]))
    print(n.shape,n[:9409].min(0),n[:9409].max(0),E.shape,Q.shape,mats)
