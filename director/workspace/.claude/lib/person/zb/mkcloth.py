import sys,numpy as np; O={}
for a in sys.argv[1:]: z=np.load(a); O.update({k:z[k] for k in z.files})
# the collar out of the sculpture is added by collar.py
import os
if os.path.exists("d/collar.npz"): z=np.load("d/collar.npz"); O.update({k:z[k] for k in z.files})
from scipy.sparse import coo_matrix
for k,n in(("b",5),("s",2)):          # the grain of the grid is taken out, the folds stay
    V=O[k+"_v"].astype(float); q=O[k+"_f"]; e=np.unique(np.sort(np.concatenate([q[:,[a,(a+1)%4]] for a in range(4)]),1),axis=0,return_counts=True); M=coo_matrix((np.ones(2*len(e[0])),(np.r_[e[0][:,0],e[0][:,1]],np.r_[e[0][:,1],e[0][:,0]])),(len(V),)*2).tocsr(); dg=np.maximum(np.asarray(M.sum(1)).ravel(),1)[:,None]; fx=np.zeros(len(V),bool); fx[np.unique(e[0][e[1]==1])]=1; w=np.where(fx,0,1.)[:,None]
    for _ in range(n):
        for l in(.6,-.5): V=V+(M@V/dg-V)*l*w
    O[k+"_v"]=V.astype(np.float32)
np.savez("d/cloth.npz",**O)
