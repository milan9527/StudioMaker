"""bake.py NAME : skin of the head from the fine picture -> tex/alb.png tex/hgt.png (face, S), tex/alb2.png tex/hgt2.png (back of the head)"""
import sys,os,numpy as np,time; sys.path[:0]=["/home/ec2-user/lab","."]; from ras import raster; from PIL import Image; import scipy.ndimage as nd; from scipy.optimize import least_squares; from scipy.interpolate import RBFInterpolator; from scipy.spatial import cKDTree; from lm import detect
T0=time.time(); S_=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1)); g=nd.gaussian_filter; n_=sys.argv[1]; S=int(sys.argv[2]) if len(sys.argv)>2 else 6144; os.makedirs("tex",exist_ok=True); z=np.load(f"d/{n_}_fit.npz"); b=np.load("d/base.npz"); V=z["v"]; tr=b["tr"]; F,FT,T,M=b["F"],b["FT"],b["T"],b["M"]; mats=[str(m) for m in b["mats"]]; lt,lb=b["lt"],b["lb"]; say=lambda *a:print(*a,round(time.time()-T0),"s",flush=True)
e=np.cross(V[tr[:,1]]-V[tr[:,0]],V[tr[:,2]]-V[tr[:,0]]); N=np.stack([np.bincount(tr.ravel(),np.repeat(e[:,c],3),len(V)) for c in range(3)],1); N/=np.linalg.norm(N,axis=1,keepdims=True)+1e-12; N*=-np.sign(N[np.argmin(V[:,1]+1e3*(np.abs(V[:,0])>2)+1e3*(np.linalg.norm(N,axis=1)<.5)),1]); ML=np.load(f'd/{n_}_head.npz')['ML'].astype(float)
# ---- light that reaches each point in the flat light of the picture
AF=os.path.exists(f"d/{n_}_ao.npy") and np.load(f"d/{n_}_ao.npy")
if AF is False or len(AF)!=len(V):
    al=np.concatenate([tr,F[np.isin(M,[mats.index(m) for m in("M_ScleraLeft","M_ScleraRight")])][:,:3]]); k=420/340.; num=np.zeros(len(V)); den=np.zeros(len(V)); G=(1+5**.5)/2; K=260
    for i in range(K):
        u=1-(2*i+1)/K; ph=2*np.pi*i/G; d=np.array([np.sqrt(1-u*u)*np.cos(ph),np.sqrt(1-u*u)*np.sin(ph),u]); wl=.30+.70*max(0,-d[1])**1.0
        if d[2]<-.55: wl*=.5
        y_=-d; x_=np.cross([0,0,1.],y_); x_/=np.linalg.norm(x_)+1e-9; z_=np.cross(y_,x_); q=np.stack([V@x_,V@z_,V@y_],1); Pj=np.c_[q[:,0]*k+210,210-(q[:,1]-0)*k,q[:,2]]; D,_,_=raster(Pj,al.astype(np.int64),420,420); xi,yi=Pj[:,0].astype(int),Pj[:,1].astype(int); ok=(xi>1)&(yi>1)&(xi<418)&(yi<418); zz=np.full(len(V),1e9); zz[ok]=np.maximum.reduce([D[yi[ok]+a,xi[ok]+c] for a in(0,) for c in(0,)]); vis=(Pj[:,2]<zz+2.2)|(zz>1e8); c=np.maximum(N@d,0); num+=wl*c*vis; den+=wl*max(-d[1]*1.,0)
    AF=num/den; np.save(f"d/{n_}_ao.npy",AF); say("light",AF[np.unique(tr)].min().round(2),np.percentile(AF[np.unique(tr)],[5,50,95]).round(2))
# ---- where each point of the head lies in the picture: a true camera, and what it leaves by a thin plate
im=Image.open("d/front3.png"); K3=1280/420; ph=Image.open("d/k2/bald_2.png").convert("RGB"); L=detect(ph); c=L[:,:2].mean(0); h=np.ptp(L[:,1])*.85; L2=detect(ph.transform((1024,1024),Image.EXTENT,[c[0]-h,c[1]-h,c[0]+h,c[1]+h],Image.BICUBIC)); L=np.c_[L2[:,0]/1024*2*h+c[0]-h,L2[:,1]/1024*2*h+c[1]-h]
con=[10,338,297,332,284,251,389,356,454,323,361,288,397,365,379,378,400,377,152,148,176,149,150,136,172,58,132,93,234,127,162,21,54,103,67,109]; use=np.setdiff1d(np.arange(468),con)
def cam(p,X):
    a,b_,c_=p[:3]; Rx=np.array([[1,0,0],[0,np.cos(a),-np.sin(a)],[0,np.sin(a),np.cos(a)]]); Ry=np.array([[np.cos(b_),0,np.sin(b_)],[0,1,0],[-np.sin(b_),0,np.cos(b_)]]); Rz=np.array([[np.cos(c_),-np.sin(c_),0],[np.sin(c_),np.cos(c_),0],[0,0,1]]); Q=X@(Rz@Ry@Rx).T; w=1+Q[:,1]*p[6]; return np.c_[p[4]+p[3]*Q[:,0]/w,p[5]-p[3]*Q[:,2]/w]
r=least_squares(lambda p:np.r_[(cam(p,ML[use])-L[use]).ravel(),(p[6]-.0012)*3e3],[0,0,0,5.,L[:,0].mean(),L[:,1].mean(),.0012],loss="soft_l1"); res=L[use]-cam(r.x,ML[use]); print("camera",r.x.round(4),"left px",np.abs(res).mean(0).round(2)); u_,i_=np.unique(cam(r.x,ML[use]).round(1),axis=0,return_index=True); rb=RBFInterpolator(cam(r.x,ML[use])[i_],res[i_],kernel="thin_plate_spline",smoothing=3.); gx,gy=np.meshgrid(np.arange(0,1121,16.),np.arange(0,1393,16.)); gq=np.c_[gx.ravel(),gy.ravel()]; cp=cam(r.x,ML[use]); fa=S_(1-(cKDTree(cp).query(gq)[0]-20)/120.); RG=(rb(gq)*fa[:,None]).reshape(*gx.shape,2)
np.savez("d/cam.npz",p=r.x,RG=RG); A3=np.asarray(im,np.uint8)
def photo(X):
    p=cam(r.x,X); p=p+np.stack([nd.map_coordinates(RG[...,c],[p[:,1]/16,p[:,0]/16],order=1,mode="nearest") for c in(0,1)],1); co=[p[:,1]*K3+1,p[:,0]*K3+1]; return np.stack([nd.map_coordinates(A3[...,c],co,order=1,mode="nearest",output=np.float32) for c in range(3)],1)/255.,p
# ---- colour of the scan itself for the sides
Ts=np.asarray(Image.open(f"d/{n_}_tex.png").resize((2048,2048),Image.LANCZOS),np.float32)/255; su=z["suv"]; sc=Ts[np.clip(((1-su[:,1])*2048).astype(int),0,2047),np.clip((su[:,0]*2048).astype(int),0,2047)]; okc=(sc.min(1)<.66)|(z['sv'][:,2]>ML[152,2]-18); okc&=~((z['sv'][:,2]<ML[152,2]-10)&(sc.min(1)/np.maximum(sc.max(1),.02)>.80)); okc&=z['sv'][:,2]>ML[152,2]-44; print('scan colour kept',okc.mean().round(3)); sc=sc[okc]; kd=cKDTree(z["sv"][okc])
def tile(ms,ud,S):
    k=np.isin(M,[mats.index(m) for m in ms]); f,t=F[k],FT[k]; f3=np.concatenate([f[:,[0,1,2]],f[:,[0,2,3]]]); t3=np.concatenate([t[:,[0,1,2]],t[:,[0,2,3]]]); ok=(f3>=0).all(1)&(t3>=0).all(1); f3,t3=f3[ok],t3[ok]; u=(T-[ud,0])*S; _,J,B=raster(np.c_[u[:,0],S-u[:,1],0*u[:,0]],t3.astype(np.int64),S,S); hit=J>=0; at=lambda X:(X[f3[J[hit]]]*B[hit].reshape(-1,3,*([1]*(X.ndim-1)))).sum(1).astype(np.float32); return hit,at
def full(hit,a,S,idx): o=np.zeros((S,S)+a.shape[1:],np.float32); o[hit]=a; return o[idx[0],idx[1]]
lin=lambda c:np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4); srgb=lambda c:np.where(c<=.0031308,c*12.92,1.055*np.clip(c,1e-6,None)**(1/2.4)-.055); LW=np.array([.2126,.7152,.0722],np.float32)
ey=[ML[[33,133]].mean(0),ML[[362,263]].mean(0)]; ez=(ey[0][2]+ey[1][2])/2; mo=ML[[13,14]].mean(0); nt=ML[1]
def run(ms,ud,S,nm,front):
    hit,at=tile(ms,ud,S); P,Nn,ao=at(V),at(N),at(AF); idx=nd.distance_transform_edt(~hit,return_distances=False,return_indices=True); mmt=np.sqrt(np.median(np.sum(np.diff(np.where(hit[...,None],0,0)[:1,:1].astype(float),axis=0)**2)) if 0 else 1); say(nm,"texels",hit.sum())
    # from the scan, coarse
    st=6; d,i=kd.query(P[::st],k=6); w=1/(d+.3)**2; w/=w.sum(1,keepdims=True); c1=(sc[i]*w[...,None]).sum(1); sid=np.repeat(c1,st,0)[:len(P)].astype(np.float32); sid=lin(sid); far=np.repeat(d[:,0],st)[:len(P)]
    ph_,pp=photo(P); ph_=lin(ph_).astype(np.float32); ny=-Nn[:,1]; cov=S_((ny-.18)/.34)*S_((P[:,2]-(ML[152,2]-62))/18.)*S_(1-(np.abs(P[:,0])-72)/5.); cov[(np.abs(P[:,0])>68)&(P[:,1]>-25)]=0; cov*=S_((P[:,2]-(ML[152,2]-20))/12.); cov*=1-S_((ph_[:,2]/np.maximum(ph_[:,0],.02)-.92)/.2)
    a9=np.clip(ao,.22,1.15)**.80; ph_/=a9[:,None]; sid/=np.clip(ao+.12,.35,1.1)[:,None]**.55
    cb=(cov>.9)&(P[:,2]<ez-12)&(P[:,2]>ez-45)&(np.abs(P[:,0])>22)&(np.abs(P[:,0])<50); return dict(hit=hit,P=P,N=Nn,ph=ph_,sid=sid,cov=cov.astype(np.float32),idx=idx,cheek=cb,far=far,ao=ao)
TG=np.array([.56,.345,.256],np.float32)
WH=sys.argv[3] if len(sys.argv)>3 else "face"
if WH=="back":
    q_=np.load("d/bk_state.npz"); tone,stone=q_["tone"],q_["stone"]; R=run(["M_BackHead"],1,S,"back",False)
else:
    R=run(["M_Face"],0,S,"face",True); tone=np.median(R["ph"][R["cheek"]],0); stone=np.median(R["sid"][R["cheek"]],0)
    print("tone photo",tone.round(3),"scan",stone.round(3))
    np.savez("d/bk_state.npz",tone=tone,stone=stone,cam=r.x)
def finish(R,S,nm):
    P=R["P"]; x,y,zc=P.T; ax=np.abs(x); sid=R['sid']*(tone/stone); X,Y,Zc=[full(R["hit"],P[:,c],S,R["idx"]) for c in range(3)]; AX=np.abs(X); fr=S_((-15-Y)/18.); cv=full(R["hit"],R["cov"],S,R["idx"]); mpt=np.median(np.hypot(np.diff(X[S//3:2*S//3:7,S//3:2*S//3],axis=1),np.diff(Zc[S//3:2*S//3:7,S//3:2*S//3],axis=1))); print(nm,"mm a texel",mpt.round(4)); s=lambda mm:mm/max(mpt,.01)
    def blur(a,mm):
        f=max(1,int(s(mm)/4)); sm=a[::f,::f] if f==1 else nd.uniform_filter(a,(f,f)+(0,)*(a.ndim-2))[f//2::f,f//2::f]; b_=g(sm,(s(mm)/f,)*2+(0,)*(a.ndim-2)); return np.stack([np.asarray(Image.fromarray(c).resize((a.shape[1],a.shape[0]),Image.BILINEAR)) for c in(np.moveaxis(b_,-1,0) if b_.ndim==3 else [b_])],-1).reshape(a.shape)
    def norm(a,m,mm): w=blur(m,mm); return blur(a*(m if a.ndim==2 else m[...,None]),mm)/np.maximum(w if a.ndim==2 else w[...,None],1e-4)
    fu=lambda a:full(R['hit'],a,S,R['idx']); pi_,si=fu(R['ph']),fu(sid.astype(np.float32)); ear=S_((AX-70)/3.)*S_((Y+22)/6.)*S_((45-Y)/8.); scl=np.clip(S_((Zc-(ez+58)+.25*np.maximum(AX-40,0))/14.)+S_((Y-28)/16.)*S_((Zc-(ez-45))/20.),0,1)*(1-ear)
    bd=cv*(1-ear)*(1-scl); rt_=np.stack([norm(pi_[...,c]/np.maximum(si[...,c],.02),bd*(cv>.3)*(cv<.98)+bd*1e-3,14.) for c in range(3)],-1); mix_=(1-ear*.85)*(1-scl*.6); rt_=1+(np.clip(rt_,.6,2.2)-1)*mix_[...,None]; si=si*rt_; side_=si.copy()
    # a patch of cheek, laid again and again
    w_=int(s(26))
    if nm=='face': hpi=pi_/np.maximum(blur(pi_,2.5),.02); yy,xx=np.where((cv>.97)&(Zc<ez-16)&(Zc>ez-44)&(X>26)&(X<54)); cy,cx=int(np.median(yy)),int(np.median(xx)); pt=hpi[cy-w_//2:cy+w_//2,cx-w_//2:cx+w_//2]; np.save('d/patch.npy',pt)
    else: pt=np.load('d/patch.npy'); pt=np.stack([np.asarray(Image.fromarray(pt[...,c]).resize((w_,w_),Image.LANCZOS)) for c in range(3)],-1)
    w_=len(pt); ra=np.clip(np.minimum(np.arange(w_)+.5,w_-np.arange(w_)-.5)/(w_*.25),0,1); wp=(ra[:,None]*ra[None])[...,None]; TX=np.zeros((S,S,3),np.float32); WX=np.zeros((S,S,1),np.float32)+1e-3; rg=np.random.default_rng(1); stp=int(w_*.62)
    for a_ in range(-w_//2,S,stp):
        for b_ in range(-w_//2,S,stp):
            p_=pt[::-1] if rg.random()<.5 else pt; p_=p_[:,::-1] if rg.random()<.5 else p_; p_=p_.transpose(1,0,2) if rg.random()<.3 else p_; ya,xa_=a_+int(rg.integers(-20,20)),b_+int(rg.integers(-20,20)); y0,x0,y1,x1=max(ya,0),max(xa_,0),min(ya+w_,S),min(xa_+w_,S)
            if y1>y0 and x1>x0: q_=(slice(y0-ya,y1-ya),slice(x0-xa_,x1-xa_)); TX[y0:y1,x0:x1]+=(p_[q_]-1)*wp[q_]; WX[y0:y1,x0:x1]+=wp[q_]**2
    TX/=np.sqrt(WX); si=blur(si,.5)*(1+TX*(1-ear*.5)[...,None]); wn_=np.maximum(S_((ML[152,2]+16-Zc)/16.)*S_((48+Y)/20.),np.maximum(S_((ML[152,2]-22-Zc)/16.),S_((Y-12)/16.)*S_((ML[152,2]+52-Zc)/18.))); si=si*(1-wn_[...,None])+tone*np.array([.97,.955,.95],np.float32)*(1+TX*.8)*wn_[...,None]; cv=cv*(1-wn_); im=pi_*cv[...,None]+si*(1-cv[...,None]); im=im*(TG/tone); im[...,2]=np.minimum(im[...,2],im[...,1]*.92); say("sides")
    lum=im@LW; 
    # hairs of brow and lash, moles: taken out of the colour
    brow=np.zeros((S,S),np.float32); 
    for I in((46,53,52,65,55,107,66,105,63,70),(276,283,282,295,285,336,296,334,293,300)):
        q=ML[list(I)]; o=np.argsort(np.abs(q[:5,0])); xa=np.abs(q[:5][np.argsort(np.abs(q[:5,0]))]); xb=np.abs(q[5:][np.argsort(np.abs(q[5:,0]))]); sd=np.sign(q[0,0]); lo=np.interp(X*sd,xa[:,0],q[:5][np.argsort(np.abs(q[:5,0]))][:,2]); hi=np.interp(X*sd,xb[:,0],q[5:][np.argsort(np.abs(q[5:,0]))][:,2]); brow=np.maximum(brow,S_((Zc-lo+5.5)/3.)*S_((hi+5.-Zc)/3.)*S_((X*sd-min(xa[0,0],xb[0,0])+7)/4.)*S_((max(xa[-1,0],xb[-1,0])+8-X*sd)/4.))
    eye=np.zeros((S,S),np.float32); 
    for I in((33,7,163,144,145,153,154,155,133,173,157,158,159,160,161,246),(263,249,390,373,374,380,381,382,362,398,384,385,386,387,388,466)):
        q=ML[list(I)]; cc=(q.max(0)+q.min(0))/2; eye=np.maximum(eye,S_(1.45-np.hypot((X-cc[0])/(np.ptp(q[:,0])/2+3.5),(Zc-cc[2])/(np.ptp(q[:,2])/2+4.2))*1.)*fr)
    lp=S_(1.35-np.hypot((X-mo[0])/30.,(Zc-mo[2])/13.))*fr; q1,q2=blur(lum,.35),blur(lum,1.9); dk1=q1/np.maximum(q2,.02)<.89; q_=4; lb_,nl_=nd.label(dk1[::q_,::q_]); sz_=np.bincount(lb_.ravel()); ob=nd.find_objects(lb_); ext=np.r_[0,[max(a.stop-a.start,b.stop-b.start) for a,b in ob]]*q_*mpt; okc=(sz_*(q_*mpt)**2<3.2)&(ext<2.6); okc[0]=False; dk1=dk1&np.repeat(np.repeat(okc[lb_],q_,0),q_,1)[:S,:S]; mole=S_(blur(nd.binary_dilation(dk1,iterations=int(s(.45)))*1.,.25)*1.8)*(1-brow)*(1-eye)*(1-lp)*(1-S_(1.35-np.hypot(X/20.,(Zc-nt[2]+9)/11.))*fr); iz=S_((1.5-np.hypot((AX-17)/5.5,(Zc-ez+10)/6.))/.6)*fr; bad=np.clip(np.maximum.reduce([brow,eye*.96,mole,iz*.92]),0,1); bad=bad*cv
    good=(1-np.clip(bad*1.5,0,1))*(1-lp)*(1-np.exp(-((np.hypot((AX-9),(Zc-nt[2]+8)))/7.)**2)); fl=norm(im,good+1e-3,9.); f2=norm(im,good+1e-3,4.); wg=S_(blur(good,4.)/.3)[...,None]; fl=fl*(1-wg)+f2*wg
    dl=S_((lum/np.maximum(fl@LW,.02)-.22)/.5)           # how much hair there was: the skin below keeps a shade of it
    fl=fl*(1-brow[...,None]*.30*(1-dl[...,None])*np.array([.8,1.,1.05],np.float32)); fl=fl*(1+TX*(1-eye*.6)[...,None]); im=im*(1-bad[...,None])+fl*bad[...,None]
    # shine of the picture taken down
    lum=im@LW; lo3=blur(lum,5.); hi=S_((lum/np.maximum(lo3,.02)-1.10)/.25)*(1-lp*.6)*.8; im*=(1-hi*(1-np.minimum(lo3*1.06/np.maximum(lum,.02),1)))[...,None]
    wm=np.clip((1-brow)*(1-lp)*(1-eye*.8),0,1)+1e-3; a3=norm(im@LW,wm,2.6); a18=norm(im@LW,wm,17.); kf=np.clip(a18/np.maximum(a3,.02),.7,2.2)**(.62+.28*(1-cv)*1.+(.45*cv*S_((AX-5)/4.)*S_((34-AX)/8.)*S_((Zc-nt[2]+14)/8.)*S_((ez+14-Zc)/10.))); kf=1+(kf-1)*(1-lp)*(1-np.clip(scl+ear,0,1))*(1-brow*.5); im=im*kf[...,None]; say('evened')
    # very large tones evened by half: what is left of the light
    vl=norm(im,good+1e-3,24.); rt=np.clip(TG/np.maximum(vl,.03),.6,1.7)**np.array([.45,.45,.45]); sc_=scl+ear; im=im*(1+(rt-1)*(1-np.clip(sc_,0,1))[...,None])
    # wings of the nose, lips: no stronger than skin is; the bag of the mouth dark
    nz=S_(1.35-np.hypot(X/24.,(Zc-nt[2]+6)/17.))*fr; lo4=blur(im,2.2); l4=(lo4@LW)[...,None]; tl=float(TG@LW); ch=TG/tl*np.array([1.05,.97,.93],np.float32); want=ch*np.clip(l4,tl*.86,tl*1.08); k4=(nz*.85)[...,None]; im=im*(1-k4)+im/np.maximum(lo4,.02)*want*k4
    vm=(lp>.8)&(cv>.9)&(im[...,0]>im[...,1]*1.75); lc=np.median(im[vm],0) if vm.sum()>100 else np.array([.42,.17,.15]); ll=float(lc@LW); print('lips',np.round(lc,3)); li=(im@LW)[...,None]; hot=np.clip(ll*1.12/np.maximum(li,.02),0,1); redd=S_((im[...,0]/np.maximum(im[...,1],.02)-1.72)/.35)*lp; im=im*(1-redd[...,None])+(im*hot*.55+lc*np.clip(li/ll,.55,1.12)*.45)*redd[...,None]
    # shadow of the shaven beard: weaker, and not green
    bz=S_(1.5-np.hypot((X-mo[0])/36.,(Zc-mo[2]+2)/24.))*fr*(1-S_((im[...,0]/np.maximum(im[...,1],.02)-1.66)/.25)); l5=blur(im@LW,1.6)[...,None]; w5=np.clip(tl*.93/np.maximum(l5,.02),.85,1.9)**.92; c5=im/np.maximum(l5,.02); c5=c5*.35+(im@LW)[...,None]/np.maximum(l5,.02)*TG/tl*np.array([1.,.985,.99],np.float32)*.65; im=im*(1-bz[...,None]*.85)+c5*l5*w5*bz[...,None]*.85
    el=im@LW; e3=np.clip(blur(el,2.)/tl,.80,1.10)[...,None]; im=im*(1-ear[...,None]*.8)+TG*np.array([1.03,.955,.94],np.float32)*e3*(1+TX*.7)*ear[...,None]*.8
    qz=S_(1.5-np.minimum(np.hypot((AX-34.)/9.,(Zc-mo[2]-1)/10.),np.hypot((AX-27.)/12.,(Zc-mo[2]-10)/7.)))*fr*(1-S_((im[...,0]/np.maximum(im[...,1],.02)-1.7)/.2)); g3=(im@LW)/np.maximum(blur(im@LW,1.2),.02); im=im*(1-qz[...,None]*.85)+TG*.97*np.clip(g3,.85,1.15)[...,None]*qz[...,None]*.85
    le=blur(im@LW,.5); up9=np.clip(tl*.86/np.maximum(le,.02),1,1.7); im=im*(1+(up9-1)*np.clip(eye*1.3,0,1)*.85)[...,None]; im=im*(1-eye[...,None]*.6)+(im@LW)[...,None]*TG/tl*np.array([1.02,.97,.95],np.float32)*eye[...,None]*.6
    # one skin tone: the spots of yellow and green in the picture calmed
    wc_=(1-S_((im[...,0]/np.maximum(im[...,1],.02)-1.75)/.3)*lp)*(1-np.clip(ear,0,1)*.6); lc=blur(im,3.); lc/=np.maximum((lc@LW)[...,None],.02); tc=TG/tl; want_=lc*.35+tc*.65; im=im*(1+(want_/np.maximum(lc,.02)-1)*wc_[...,None])
    # fine relief in mm: dark lines lie deep
    lg=np.log(np.maximum(im@LW,.01)); hp=blur(lg,.10)-blur(lg,.9); md=blur(lg,.35)-blur(lg,2.2); wh=(1-brow*.9)*(1-eye*.9); H=(hp*.55*(1+1.6*lp)+md*.35*(.05+1.5*lp))*wh; H=H*np.clip(cv+.0,0,1)+(blur(lg,.10)-blur(lg,.9))*.5*(1-cv)*wh
    np.save(f"d/{nm}_H.npy",H.astype(np.float32)); 
    for k_,a_ in dict(X=X,Y=Y,Z=Zc,cv=cv,brow=brow,eye=eye,lp=lp).items(): np.save(f"d/{nm}_{k_}.npy",a_.astype(np.float16 if k_ not in "XYZ" else np.float32))
    np.save(f"d/{nm}_im.npy",im.astype(np.float16)); out=(np.clip(srgb(im),0,1)*255+.5).astype(np.uint8); Image.fromarray(out).save(f"tex/{nm}_alb.png"); Image.fromarray(out).resize((990,990),Image.LANCZOS).save(f"/tmp/cg/z/{nm}.jpg",quality=86); h16=(np.clip(H+.5,0,1)*65535).astype(np.uint16); Image.fromarray(h16).save(f'tex/{nm}_hgt.png'); msk=np.stack([lp*fr,brow*0+np.clip(scl,0,1),np.clip(ear,0,1)],-1); Image.fromarray((np.clip(msk,0,1)*255).astype(np.uint8)).resize((2048,2048)).save(f'tex/{nm}_msk.png'); h8=np.clip(H*2+.5,0,1); Image.fromarray((h8*255).astype(np.uint8)).resize((990,990),Image.LANCZOS).save(f"/tmp/cg/z/{nm}_h.jpg",quality=86); say(nm,"H mm",np.percentile(H,[1,50,99]).round(3))
finish(R,S,WH)
