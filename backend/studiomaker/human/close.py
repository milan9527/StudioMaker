"""The neutral of a hand: fingers side by side, touching, level with each other. What each joint must turn for that is found once per model."""
import numpy as np,fingers; from scipy.optimize import least_squares; from hv import v
H=dict(np.load("out/hands_hero.npz"))
for q in "lr":
    H[q+"_par"]=np.zeros((5,4)); W=H[q+"_w"]; own=W.argmax(1); S,N,L=[H[q+k] for k in("_S","_N","_L")]; J=H[q+"_joints"]; p=v[H[q+"_ids"]]; wd=np.zeros((5,3))
    for i in range(1,5):
        for j in range(3): c=1+4*i+j; d=J[c+1]-J[c]; d=d/np.linalg.norm(d); s=np.cross(d,N); s/=np.linalg.norm(s); k=(own==1+i*3+j)&(W.max(1)>.7); r=(p[k]-J[c])@s; wd[i,j]=np.percentile(r,92)-np.percentile(r,8) if k.sum()>4 else 0
    wd=np.where(wd>0,wd,.015); base=[(4,7,9,0)]+[(5,11,6,0)]*4; par=np.zeros((5,4))
    def at_height(P,c,h):          # the neighbour's line at the same distance from the wrist
        Q=P[c:c+4]; l=(Q-H[q+"_o"])@L; h=np.clip(h,l.min(),l.max()); o=np.argsort(l); return np.stack([np.interp(h,l[o],Q[o,k]) for k in range(3)])
    for i,j in((1,2),(3,2),(4,3)):
        side=-1 if i<j else 1
        def f(x,full=False):
            pr=par.copy(); pr[i]=[x[0],x[1],x[1]*.6,x[2]]; H[q+"_par"]=pr; P=fingers.joints(q,H,base); e=[]
            for k in(2,3): a=P[1+4*i+k]*.94+P[4*i+k]*.06; b=at_height(P,1+4*j,(a-H[q+"_o"])@L); w=(wd[i,min(k-1,2)]+wd[j,min(k-1,2)])/2*.93; e+=[((a-b)@S*side-w)*1000,((a-b)@N-(-.0006 if i==1 else .0010))*600]
            a=P[2+4*i]; b=at_height(P,1+4*j,(a-H[q+"_o"])@L); e+=[max(((a-b)@S*side-(wd[i,0]+wd[j,0])/2*1.04)*300,0)]; return np.array(e+[x[0]*.03,x[1]*.03,x[2]*.01])
        r=least_squares(f,[0,0,0],bounds=([-22,-28,-26],[22,28,26])); par[i]=[r.x[0],r.x[1],r.x[1]*.6,r.x[2]]; print(q,"finger",i,"knuckle/middle/turn",r.x.round(1),"left over",f(r.x)[:4].round(2))
    H[q+"_par"]=par; print("breadth mm",(wd[1:]*1000).round(1).tolist())
np.savez("out/hands_hero.npz",**H)
