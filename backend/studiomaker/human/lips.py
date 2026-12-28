"""Clean lips for a fitted face: an even edge of the mouth in every expression, red lips right up to that edge, lower teeth out of the way. Usage: lips.py asset.npz skin.png [out.npz]"""
import sys,numpy as np; from PIL import Image; from scipy.sparse import coo_matrix,diags; from scipy.sparse.csgraph import dijkstra,connected_components
f_in,skin=sys.argv[1:3]; A=dict(np.load(f_in)); 
if "lipmask" in A and "fe0" in A: A["fe"],A["fv"]=A["fe0"].copy(),A["fv0"].copy()
A["fe0"],A["fv0"]=A["fe"].copy(),A["fv"].copy(); v=A["fv"].astype(float); E=A["fe"].astype(float); ex=[str(x) for x in A["ex"]]; Q=A["fq"].astype(int); fm=A["fm"]; mats=[str(x) for x in A["mats"]]; n=len(v); c=A["mouth"].astype(float)
S=Q[fm==mats.index("M_Face")]; e=np.concatenate([np.stack([S[:,i],S[:,(i+1)%4]],1) for i in range(4)]) if (S>=0).all() else np.concatenate([np.stack([q[q>=0],np.roll(q[q>=0],-1)],1) for q in S]); u,k=np.unique(np.sort(e,1),axis=0,return_counts=True); span=A["span"] if "span" in A else None
b=u[k==1]; near=lambda i,r: np.linalg.norm((v[i]-c)*[1,.6,1.6],axis=1)<r; R=.085; b=b[near(b[:,0],R)&near(b[:,1],R)]; g=coo_matrix((np.ones(len(b)*2),(np.r_[b[:,0],b[:,1]],np.r_[b[:,1],b[:,0]])),shape=(n,n)).tocsr(); _,lab=connected_components(g,directed=False); ids=np.unique(b); L=np.bincount(lab[ids],minlength=lab.max()+1); 
best=max(np.flatnonzero(L>12),key=lambda q: L[q]);          # the edge of the mouth is the loop with most points; a wider one may be a seam elsewhere
loop=ids[lab[ids]==best]; w=np.ptp(v[loop,0]); print("edge of the mouth",len(loop),"wide",round(w,4),"loops",sorted(L[L>5])[::-1][:5])
el=np.linalg.norm(v[u[:,0]]-v[u[:,1]],axis=1)+1e-9; G=coo_matrix((np.r_[el,el],(np.r_[u[:,0],u[:,1]],np.r_[u[:,1],u[:,0]])),shape=(n,n)).tocsr(); d,_,src=dijkstra(G,directed=False,indices=loop,min_only=True,return_predecessors=True,limit=w*.8)
# --- shapes: smooth along and beside the edge; the edge itself along its own line
W=(G>0).astype(float); W=diags(1/np.maximum(np.asarray(W.sum(1)).ravel(),1))@W; B=(g>0).astype(float); B=diags(1/np.maximum(np.asarray(B.sum(1)).ravel(),1))@B; on=np.zeros(n,bool); on[loop]=True; fall=np.clip(1-(np.where(np.isfinite(d),d,9)-w*.12)/(w*.38),0,1); fall=fall*fall*(3-2*fall); act=np.flatnonzero(fall>0)
def even(X,times,k=.6):
    for _ in range(times): Y=np.where(on[:,None],B@X,W@X); X=X+k*fall[:,None]*(Y-X)
    return X
corner=[loop[v[loop,0].argmin()],loop[v[loop,0].argmax()]]
for i,x in enumerate(ex):
    if x.startswith(("jaw","mouth")): 
        q=even(E[i],9); 
        for a in corner: h=np.exp(-(np.linalg.norm(v-v[a],axis=1)/(w*.035))**2)[:,None]; q=q*(1-h)+E[i]*h
        E[i]=q
rest=even(v,3,.45); v=np.where((fall>0)[:,None],rest,v)
A["fe"]=E.astype(np.float32); A["fv"]=v.astype(np.float32)
# --- colour: a band of lip all along the edge; its breadth as in the picture, never nothing
T=np.array(Image.open(skin).convert("RGB"))/255.; duv=A["fduv"]; t=T[np.clip(((1-duv[:,1])*len(T)).astype(int),0,len(T)-1),np.clip((duv[:,0]*len(T)).astype(int),0,len(T)-1)]; skn=np.median(t[(d>w*.45)&(d<w*.6)],0) if ((d>w*.45)&(d<w*.6)).any() else np.median(t,0)
mid=np.abs(v[:,0]-c[0])<w*.22; xs=np.linspace(-.5,.5,21)*w+c[0]; line=np.array([v[loop,2][np.abs(v[loop,0]-x)<w*.06].mean() if (np.abs(v[loop,0]-x)<w*.06).any() else np.nan for x in xs]); ok=~np.isnan(line); low=v[:,2]<np.interp(v[:,0],xs[ok],line[ok]); red=lambda q: q[:,0]-.5*(q[:,1]+q[:,2]); base=red(skn[None])[0]; col={}
prof={}
for nm,q in(("up",~low),("low",low)):
    s=mid&q&(d>w*.03)&(d<w*.13); m=t[s]; m=m[red(m)>=np.percentile(red(m),35)]; l_=m@[.3,.59,.11]; m=m[l_>=np.percentile(l_,45)]; q_=np.median(m,0); g_=q_@[.3,.59,.11]; col[nm]=np.clip(g_+(q_-g_)*.88,0,1); D=np.arange(.0,.4,.02)*w; r=[np.median(red(t[mid&q&(np.abs(d-x)<w*.02)])) if (mid&q&(np.abs(d-x)<w*.02)).any() else base for x in D]; half=base+(max(r)-base)*.5; prof[nm]=float(D[max(j for j,x in enumerate(r) if x>=half)]) if max(r)>base+.02 else w*.12
prof={k_:min(x,w*(.17 if k_=="up" else .21)) for k_,x in prof.items()}          # shadow beside the lips is not lip
print("lip",{k_:x.round(2).tolist() for k_,x in col.items()},"skin",skn.round(2),"breadth/width",{k_:round(x/w,3) for k_,x in prof.items()})
s=np.clip(1-(np.abs(v[:,0]-c[0])/(w*.5))**2.6,0,1); br=np.where(low,prof["low"],prof["up"])*(.24+.76*s); mk=np.clip((br*1.0-d)/(w*.055)+.5,0,1); mk=np.where(np.isfinite(d),mk*mk*(3-2*mk),0)
for _ in range(2): mk=.5*mk+.5*(W@mk)
dark=np.clip(1-d/(w*.05),0,1)*.30; cc=np.where(low[:,None],col["low"],col["up"])*(1-dark[:,None]*[.55,.9,.85]); have=np.clip((red(t)-base)/max(red(np.array([col["low"]]))[0]-base,.03),0,1)          # where the picture shows lip its own colour and gloss stay
A["lipmask"]=(mk*(1-.80*have*np.clip(d/(w*.04),0,1))).astype(np.float32); A["liptone"]=cc.astype(np.float32)
# --- teeth: the lower row, its gum and the tongue sink behind the lip
tv=np.unique(Q[np.isin(fm,[mats.index("M_Teeth"),mats.index("M_GumsTongue")])]); tv=tv[tv>=0]; j=np.linalg.norm(E[ex.index("jawOpen")][tv],axis=1); lo=tv[j>j.max()*.4]; A["fv"][lo]+=np.array([0,w*.06,-w*.13],np.float32)
hi=np.unique(Q[fm==mats.index("M_Teeth")]); hi=hi[(hi>=0)&~np.isin(hi,lo)]; p=A["fv"][hi].astype(float); ly=v[loop][np.abs(v[loop,0]-c[0])<w*.15,1].mean(); print("front teeth behind the edge of the lip by",round((p[:,1].min()-ly)/w,3),"of the breadth; row",round(np.ptp(p[:,0])/w,2)); ug=np.unique(Q[np.isin(fm,[mats.index("M_Teeth"),mats.index("M_GumsTongue")])]); ug=ug[(ug>=0)&~np.isin(ug,lo)]; q=A["fv"][ug].astype(float); q[:,1]+=ly+w*.035-p[:,1].min(); mid9=np.abs(p[:,0]-c[0])<w*.12; ue=loop[(np.abs(v[loop,0]-c[0])<w*.12)]; edge=np.sort(v[ue,2])[::-1][:max(3,len(ue)//2)].mean(); q[:,2]+=edge-w*.252-p[mid9,2].min(); print("cutting edge moved by",round((edge-w*.252-p[mid9,2].min())/w,3),"of the breadth"); A["fv"][ug]=q
inside=np.zeros(n,bool); k_=Q[np.isin(fm,[mats.index("M_Teeth"),mats.index("M_GumsTongue"),50])]; inside[np.unique(k_[k_>=0])]=True; A["deep"]=np.where(inside,np.clip((A["fv"][:,1]-ly-w*.10)/(w*.30),0,1),0).astype(np.float32)          # the mouth gets dark quickly behind the front teeth
assert np.isfinite(A["fv"]).all() and np.isfinite(A["fe"]).all(),"broken mouth"
np.savez(sys.argv[3] if len(sys.argv)>3 else f_in,**A)
