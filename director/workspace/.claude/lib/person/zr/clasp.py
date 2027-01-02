"""clasp.py : the left hand moved as a whole until it lies on the right fist: soft flesh gives 2-3 mm, no more -> shift of the left wrist in metres, in the frame of the joined hands"""
from move import *; from scipy.spatial import cKDTree; hd=np.load("/home/ec2-user/lab/zb/d/hands.npz"); th=np.load("two.npz")["th"]; G,_,P=mats(T_(th[44:45])); A,B=[skin("hand"+s,hd[s+"_v"].astype(float),G[0]) for s in "LR"]; kA=hd["L_k"]; A=A[kA][::45]; F=hd["f"]; e_=np.cross(B[F[:,1]]-B[F[:,0]],B[F[:,2]]-B[F[:,0]]); N=np.stack([np.bincount(F.ravel(),np.repeat(e_[:,c_],3),len(B)) for c_ in range(3)],1); N/=np.linalg.norm(N,axis=1,keepdims=True)+1e-12; N*=np.sign(N[B[:,0].argmax(),0]); kd=cKDTree(B); res=[]; w0=P[0,K["l_wrist"]]
def sc(d,rot):
    R_=np.array([[math.cos(rot[1]),0,math.sin(rot[1])],[0,1,0],[-math.sin(rot[1]),0,math.cos(rot[1])]])@np.array([[math.cos(rot[0]),-math.sin(rot[0]),0],[math.sin(rot[0]),math.cos(rot[0]),0],[0,0,1]]); X=(A-w0)@R_.T+w0+d; q,j=kd.query(X,distance_upper_bound=.03); ok=np.isfinite(q); s=np.einsum("ij,ij->i",X[ok]-B[j[ok]],N[j[ok]])*1000; return np.percentile(s,.5) if ok.any() else 9,(np.abs(s+.5)<2.5).sum()/len(A)
for rz_ in(-.2,0.,.2):
    for dx in(-.03,-.02,-.01,0,.01):
        for dz in(-.012,-.004,.004,.012):
            lo,hi=-.05,.03          # out (towards -y) until it only touches
            for _ in range(8):
                m=(lo+hi)/2; p,_c=sc(np.array([dx,m,dz]),(rz_,0)); 
                if p<-2.5: hi=m
                else: lo=m
            p,c=sc(np.array([dx,lo,dz]),(rz_,0)); res.append((c,rz_,dx,lo,dz,p))
res.sort(reverse=True); print("now",sc(np.zeros(3),(0,0))); [print("contact %.2f turn %.2f shift %.3f %.3f %.3f deepest %.1f"%r) for r in res[:6]]
