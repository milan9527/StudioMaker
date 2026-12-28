import numpy as np; from PIL import Image; from ras import raster
H=np.load("out/hero.npz"); U=__import__("who").UF; v=H["bv"]*U; w=H["bw"]; n=H["names"].tolist(); J=dict(zip(H["jnames"].tolist(),H["joints"]*U)); f=H["bf"].astype(np.int64)
def frame(q):
    core=np.flatnonzero(w[:,n.index("hand_"+q)]>.6); p=v[core]; c=p.mean(0); e,V=np.linalg.eigh(np.cov((p-c).T)); L=V[:,2]*np.sign((c-J["wr_"+q])@V[:,2]); N=V[:,0]*np.sign(V[0,0]*(-1 if q=="l" else 1)); S=np.cross(L,N); S*=np.sign(S[1]); return J["wr_"+q],L,N,S
if __name__=="__main__":
    out=[]
    for q in "lr":
        o,L,N,S=frame(q); used=(w[:,n.index("hand_"+q)]+w[:,n.index("fore_"+q)]>.5); F=f[used[f].all(1)]
        for sg in(1,-1):      # from the palm, from the back
            d=v-o; x=d@S*sg; y=d@L; z=-(d@N)*sg; P=np.c_[350+x*3600,60+y*3600,z]; D,I,B=raster(P,F,700,760); im=np.full((760,700,3),90.); h=I>=0; a=v[F[I[h]]]; nn=np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0]); nn/=np.linalg.norm(nn,axis=1,keepdims=True)+1e-12; im[h]=(np.array([235,185,165.]))*(.35+.65*np.abs(nn@(N*.8+S*.4+L*.45)))[:,None]; out.append(im)
    Image.fromarray(np.clip(np.concatenate(out,1),0,255).astype(np.uint8)).save("z.jpg",quality=92)
