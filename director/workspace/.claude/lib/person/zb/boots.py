"""boots.py : plain black boots of soft leather, drawn over the man's own feet: the foot as a volume, closed and let out, creases at the ankle, a flat thick sole -> d/boots.npz"""
import numpy as np; import scipy.ndimage as nd; from scipy.spatial import cKDTree
S_=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1)); un=lambda v:v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12); st=np.load("d/stand.npz"); P=st["P"]; bones=[str(b) for b in st["bones"]]; I=bones.index; B=st["B"].astype(float); Q=st["bf"]; rg=np.random.default_rng(4); O={}
def sub(q,n=5): w=np.linspace(0,1,n); return np.concatenate([(B[q]*np.array([(1-a)*(1-b),a*(1-b),a*b,(1-a)*b])[None,:,None]).sum(1) for a in w for b in w])
for S,nm,sg in((".L","L",1),(".R","R",-1)):
    k=(B[Q][:,:,0].mean(1)*sg>.0)&(B[Q][:,:,2].min(1)<.52)&(np.abs(B[Q][:,:,0].mean(1))<.30)&(B[Q][:,:,2].max(1)<.60); W=sub(Q[k]); h=.003; lo=np.array([W[:,0].min()-.04,W[:,1].min()-.05,-.03]); n=np.ceil((np.array([W[:,0].max()+.04,W[:,1].max()+.04,.52])-lo)/h).astype(int); G=np.zeros(n,bool); i=np.round((W-lo)/h).astype(int); ok=((i>=0)&(i<n)).all(1); G[tuple(i[ok].T)]=1; G=nd.binary_closing(G,iterations=2); 
    for z in range(n[2]): G[:,:,z]=nd.binary_fill_holes(G[:,:,z])
    # the toes become one rounded tip, a little drawn out and up
    an,toe=P[I("foot"+S)],P[I("toe2-1"+S)]; d=(toe-an)*[1,1,0]; d/=np.linalg.norm(d); D=nd.distance_transform_edt(~G)*h-nd.distance_transform_edt(G)*h; X,Y,Z=[lo[a]+np.arange(n[a])*h for a in range(3)]; gx,gy,gz=np.meshgrid(X,Y,Z,indexing="ij"); u=(gx-an[0])*d[0]+(gy-an[1])*d[1]
    L=D-(.0075+.0035*S_((gz-.16)/.16)+.004*S_((u-.10)/.06)*S_((.07-gz)/.03)); sm=nd.gaussian_filter(L,2.2); toeb=nd.gaussian_filter(L,(5.,5.,3.)); t=S_((u-.07)/.06)*S_((.10-gz)/.03); L=sm*(1-t)+(toeb-.003)*t; L=np.maximum(L,.010-gz); L=np.maximum(L,gz-.455)
    from skimage.measure import marching_cubes
    V,F,_,_=marching_cubes(L,0.,spacing=(h,)*3); V=V+lo; e=np.unique(np.sort(np.r_[F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]],1),axis=0); from scipy.sparse import coo_matrix
    M=coo_matrix((np.ones(2*len(e)),(np.r_[e[:,0],e[:,1]],np.r_[e[:,1],e[:,0]])),(len(V),)*2).tocsr(); dg=np.asarray(M.sum(1)).ravel()[:,None]
    for _ in range(8):
        for l in(.6,-.63): V=V+(M@V/dg-V)*l
    def nrm(V): q=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); return un(np.stack([np.bincount(F.ravel(),np.repeat(q[:,c],3),len(V)) for c in range(3)],1))
    N=nrm(V); N*=np.sign((N*(V-V.mean(0))).sum()); z=V[:,2]; ax=np.interp(z,[0,.1,.25,.45],[an[1],an[1],P[I("lowerleg01"+S)][1]*.5+an[1]*.5+.01,P[I("lowerleg01"+S)][1]+.02]); cx=np.interp(z,[0,.1,.45],[an[0],an[0],P[I("lowerleg01"+S)][0]*.7+an[0]*.3]); ph=np.arctan2((V[:,0]-cx)*sg,-(V[:,1]-ax)); uu=(V[:,0]-an[0])*d[0]+(V[:,1]-an[1])*d[1]
    # soft folds round the ankle and up the shaft: slanting rolls that come and go
    f=np.zeros(len(V))
    for z0,a,wd,tl,c0,cw in((.105,.0042,.0085,.018,.1,1.0),(.128,.0038,.0095,-.022,2.3,1.1),(.152,.0040,.0100,.020,-.6,.9),(.178,.0034,.0110,-.016,1.4,1.2),(.205,.0032,.0120,.022,-2.2,1.0),(.238,.0026,.0140,-.020,.4,1.3),(.275,.0022,.0160,.02,2.8,1.1),(.118,.0030,.0080,.012,-2.6,.8),(.320,.0016,.018,-.02,-1.,1.2)):
        c=z0+tl*np.sin(ph+c0)+.004*np.sin(3*ph+c0*2); env=np.exp(-.5*(((ph-c0+np.pi)%(2*np.pi)-np.pi)/cw)**2); dz=(z-c)/wd; f+=a*env*(np.exp(-.5*dz**2)-.75*np.exp(-.5*(dz+1.55)**2))
    tb=S_((.50-np.abs(uu-.055)/.05)/.5)*S_((z-.055)/.02)*S_((.13-z)/.03)*(ph**2<1.4); f+=.0016*np.sin(uu*330+2*np.sin(ph*2))*tb; nl=rg.normal(0,1,len(V)); 
    for _ in range(14): nl=.5*nl+.5*(M@nl)/dg[:,0]
    f+=nl/nl.std()*.00045; seam=np.exp(-.5*(ph*.055/.0022)**2)*S_((z-.10)/.03)*(z<.452); f+=.0016*seam; V=V+N*f[:,None]
    keep=V[F][:,:,2].min(1)>.0108; top=V[F][:,:,2].min(1)>.4535; F2=F[keep&~top]
    O[nm+"_v"]=V.astype(np.float32); O[nm+"_t"]=F2.astype(np.int32)
    # sole: outline of the boot near the ground
    b=V[(V[:,2]<.030)][:,:2]; c=b.mean(0); t=np.linspace(-np.pi,np.pi,181)[:-1]; an_=np.arctan2(b[:,1]-c[1],b[:,0]-c[0]); r=np.hypot(*(b-c).T); ia=np.round((an_+np.pi)/(2*np.pi)*180).astype(int)%180; R=np.zeros(180); np.maximum.at(R,ia,r); R=nd.gaussian_filter1d(nd.maximum_filter1d(R,3,mode="wrap"),2.,mode="wrap")+.0015; o=c+np.stack([np.cos(t)*R,np.sin(t)*R],1); up=.010*S_(((o-an[:2])@d[:2]-.13)/.05)
    rings=[(-.0035,0.),(-.0005,.0015),(.0006,.006),(.0006,.0125),(-.0006,.0165),(-.006,.0180)]; cn=lambda q:o+(o-c)/np.linalg.norm(o-c,axis=1,keepdims=True)*q; SV=np.concatenate([np.c_[cn(q),zz+up*(.55+.45*zz/.018)] for q,zz in rings]+[[[*c,0.]],[[*c,.018]]]); m_=180; g=np.arange(6*m_).reshape(6,m_); j=np.roll(g,-1,1); q_=np.stack([g[:-1],j[:-1],j[1:],g[1:]],-1).reshape(-1,4); SF=np.r_[q_[:,[0,1,2]],q_[:,[0,2,3]],np.stack([j[0],g[0],np.full(m_,6*m_)],1),np.stack([g[5],j[5],np.full(m_,6*m_+1)],1)]
    O[nm+"_sv"]=SV.astype(np.float32); O[nm+"_st"]=SF.astype(np.int32); print(nm,len(V),"points; sole",np.ptp(o,axis=0).round(3),"shaft",np.ptp(V[V[:,2]>.44][:,0]).round(3))
k=(B[Q][:,:,2].max(1)<.62)&(B[Q][:,:,2].min(1)>.42); u=np.unique(Q[k]); mp=np.full(len(B),-1); mp[u]=np.arange(len(u)); O["T_v"]=B[u].astype(np.float32); O["T_f"]=mp[Q[k]].astype(np.int32); np.savez("d/boots.npz",**O)
