"""river.py : water, sky, air. R=River(state,wind_dir=(x,y),sea=None) ; R.wake([...]), R.hulls([...]) ; R.tick(i,t,skydir) AFTER the camera stands ; R.height(x,y,t) ; R.ride(x,y,rot,L,B,t)->4x4 ; R.air() once after all materials exist"""
import numpy as np,math,os
try: import bpy; from bk import *; from mathutils import Vector,Matrix
except ImportError: bpy=None
S_=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1)); G_=9.81
def lev(K,t):
    from cams import key
    return K(t) if callable(K) else key(K,t)
val=lambda K,t:float(np.ravel(lev(K,t))[0]); vec=lambda K,t:[float(a) for a in np.ravel(lev(K,t))]
class Sea:
    """wind sea of a river: four periodic pieces of 256 x 256 waves that share the spectrum"""
    L=(151.,37.,8.9,2.1); N=256
    def __init__(s,hs=.2,wind=4.,dir=(0,1),seed=3,chop=1.15):
        s.hs,s.U,s.chop=hs,max(wind,1.5),chop; d=np.array(dir,float); d/=np.linalg.norm(d)+1e-9; s.C=[]; N=s.N; fp=min(1.9,.62*(3./max(hs,.05)*.1)**.5+.10); wp_=2*math.pi*fp; kp=wp_**2/G_; cut=[2*math.pi/L*N*.20 for L in s.L]
        for j,L in enumerate(s.L):
            k1=np.fft.fftfreq(N,1/N)*2*np.pi/L; kx,ky=np.meshgrid(k1,k1,indexing="ij"); k=np.hypot(kx,ky); k[0,0]=1; lo=0 if j==0 else cut[j-1]; hi=cut[j] if j<3 else 1e9; w=np.sqrt(G_*k*(1+(k/370)**2)); sg=np.where(w<wp_,.07,.09); Sw=w**-5*np.exp(-1.25*(wp_/w)**4)*3.3**np.exp(-(w/wp_-1)**2/(2*sg**2)); Sk=Sw*.5*np.sqrt(G_/k)/k; c=(kx*d[0]+ky*d[1])/k; sp=np.where(c>0,c**2,.06*c**2)+.02; P=Sk*sp*(k>=lo)*(k<hi)*(2*np.pi/L)**2; P[0,0]=0; r=np.random.default_rng(seed+j); h=(r.normal(size=(N,N))+1j*r.normal(size=(N,N)))*np.sqrt(P/2); s.C.append([h,kx,ky,k,w,L])
        v=sum((np.abs(c[0])**2).sum()*.5*2 for c in s.C); g=hs/4/math.sqrt(v+1e-12); tail=.55+.45*min(wind/5.,1.)
        for j,c in enumerate(s.C): c[0]=c[0]*g*(1. if j<2 else tail)
        s.m=[(None,None)]*4; s.t=None; s.slope=[]
    def at(s,t,deep=True):
        if s.t==t: return s
        s.t=t; s.M=[]
        for j,(h0,kx,ky,k,w,L) in enumerate(s.C):
            H=h0*np.exp(-1j*w*t); F=lambda a:np.fft.ifft2(a).real*a.size; z=F(H)*1.; cx=F(1j*kx/k*H); cy=F(1j*ky/k*H); s.M.append((z.astype(np.float32),cx.astype(np.float32),cy.astype(np.float32)))
        return s
    def smp(s,j,x,y,c=(0,)):
        N=s.N; L=s.L[j]; u=x/L*N; v=y/L*N; a=np.floor(u).astype(np.int64); b=np.floor(v).astype(np.int64); u=(u-a).astype(np.float32); v=(v-b).astype(np.float32); a&=N-1; b&=N-1; a1,b1=(a+1)&(N-1),(b+1)&(N-1); o=[]
        for q in c: A=s.M[j][q]; o.append((A[a,b]*(1-u)+A[a1,b]*u)*(1-v)+(A[a,b1]*(1-u)+A[a1,b1]*u)*v)
        return o
def fresh(im,q,w,h):
    """a new picture in the place of the old one: with data kept between renders Cycles never looks again at an image that only got new pixels"""
    n=im.name; c=im.colorspace_settings.name; im.name=n+".old"; k=bpy.data.images.new(n,w,h,float_buffer=True,alpha=False); k.colorspace_settings.name=c; k.pixels.foreach_set(q.ravel()); k.update(); im.user_remap(k); bpy.data.images.remove(im); return k
class River:
    def __init__(s,S,wind_dir=(-.7,.7),sea=None,seed=3,res=(900,620),clouds=True):
        import bpy; s.sc=bpy.context.scene; s.S=S; w=S["world"]; s.w=w; s.sea=Sea(w["hs"] if sea is None else sea,w.get("wind",4.),wind_dir,seed); s.res=res; s.wk=[]; s.hl=[]; s.mat=s.water(); n,m=res[1]+1,res[0]; s.o=mesh("river",np.zeros((n*m,3)),grid(n,m),s.mat,dict(foam=np.zeros(n*m),far=np.zeros(n*m))); s.sky(); s.V={}; s.fogd=[]
    # ------------------------------------------------ water
    def water(s):
        m=Mat("river water",Roughness=.05,IOR=1.333,Specular_IOR_Level=.5); P=m.n("NewGeometry",0); s.im=[]; far=m.at("far"); hs=None
        for j in(2,3):
            im=bpy.data.images.new(f"wave{j}",256,256,float_buffer=True,alpha=False); im.colorspace_settings.name="Non-Color"; s.im.append(im); e=m.t.nodes.new("ShaderNodeTexImage"); e.image=im; e.interpolation="Cubic"; L=s.sea.L[j]; m.link(m.vm("ADD",m.vm("SCALE",P,i_Scale=1/L),(.5/256,.5/256,0)),e.inputs[0]); q=m.n("SeparateColor",0 if j==3 else 1,i_0=e.outputs[0]); h=m.ma("MULTIPLY",m.ma("SUBTRACT",m.n("SeparateColor",0,i_0=e.outputs[0]),.5),m.n("SeparateColor",1,i_0=e.outputs[0]) if 0 else 1.); g=m.n("Value"); s.__dict__[f"g{j}"]=g.node.outputs[0]; x=m.ma("MULTIPLY",m.ma("MULTIPLY",h,g),m.ramp(far,(60. if j==2 else 14.),(520. if j==2 else 110.),1.,0.)); hs=x if hs is None else m.ma("ADD",hs,x)
        mic=m.ma("MULTIPLY",m.noise(P,26.,3.,.6),m.ramp(far,3.,26.,.0012,0.)); m.set("Normal",m.bump(m.ma("ADD",hs,mic),1.)); r=m.n("Value"); s.rough=r.node.outputs[0]; m.set("Roughness",m.ma("ADD",r,m.ramp(far,15.,700.,0.,.13))); fo=m.at("foam"); n=m.noise(P,2.6,8.,.68,0,1.2); n2=m.noise(P,13.,5.,.7,0,.8); k=m.ma("MULTIPLY_ADD",n,.7,m.ma("MULTIPLY",n2,.3)); f=m.ramp(m.ma("SUBTRACT",m.ma("MULTIPLY",fo,.95),k),-.30,.16); f=m.ma("MULTIPLY",f,m.ramp(fo,.02,.22)); b=Mat("foam",Roughness=.8); df=m.n("BsdfDiffuse",i_0=(.62,.66,.64)); c=m.n("RGB"); s.col=c.node.outputs[0]; m.set("Base Color",m.mix(m.ramp(m.noise(P,.055,5.,.6),.35,.7),c,m.mix(1.,c,(1.45,1.25,1.0),"MULTIPLY"))); m.out(m.n("MixShader",i_0=f,i_1=m.b.outputs[0],i_2=df)); return m
    def wake(s,L): s.wk=L          # dict(path=f(t)->(x,y), L=14, B=3.4, v=None, foam=1.)
    def hulls(s,L): s.hl=L          # dict(at=(x,y) or f(t), rot=bow direction in radians or f(t), L, B)
    def height(s,x,y,t): s.sea.at(t); x,y=np.asarray(x,float),np.asarray(y,float); return sum(s.sea.smp(j,x,y)[0] for j in(0,1))
    def ride(s,x,y,rot,L,B,t,k=1.):
        """how a hull lies on the waves: heave, pitch, roll (slower than the water, as it has mass) -> matrix; bow looks to +x of the hull turned by rot"""
        c,d=math.cos(rot),math.sin(rot); u,v=np.meshgrid(np.linspace(-.5,.5,9)*L,np.linspace(-.5,.5,5)*B,indexing="ij"); z=0
        for q,wq in((-.35,.25),(0.,.5),(.35,.25)): z=z+wq*s.height(x+u*c-v*d,y+u*d+v*c,t+q)
        h=z.mean(); p=(z*u).sum()/(u*u).sum(); r=(z*v).sum()/(v*v).sum(); return np.array((Matrix.Translation((x,y,h*k))@Matrix.Rotation(rot,4,"Z")@Matrix.Rotation(-p*k,4,"Y")@Matrix.Rotation(r*.8*k,4,"X")))
    def surf(s,i,t):
        c=s.sc.camera; M=np.array(c.matrix_world); o=M[:3,3]; h=max(o[2],.25); hf=math.atan(c.data.sensor_width/2/c.data.lens); vf=math.atan(math.tan(hf)*s.sc.render.resolution_y/s.sc.render.resolution_x); f=-M[:3,2]; yaw=math.atan2(f[1],f[0]); pit=math.asin(np.clip(-f[2],-1,1)); lo,hi=min(pit+vf*1.35+.10,1.5),max(pit-vf*1.3,0.); n,m=s.res[1],s.res[0]
        ph=np.linspace(lo,max(hi,0.),n+1)[:-1]; ph=np.maximum(ph,.00006*h**.5); r=h/np.tan(ph); r=np.minimum(r,42000.); r=np.r_[r,42000.]; r=np.maximum.accumulate(r+np.arange(n+1)*1e-4); hw=min(hf*1.25+.06+max(pit,0)*.5,math.pi); a=yaw+np.linspace(-hw,hw,m); ca,sa=np.cos(a),np.sin(a); X=o[0]+r[:,None]*ca; Y=o[1]+r[:,None]*sa; dr=np.gradient(r); da=2*hw/m*r; cell=np.maximum(np.minimum(dr,da*4),da)[:,None]; s.sea.at(t); Z=np.zeros_like(X); DX=np.zeros_like(X); DY=np.zeros_like(X); foam=np.zeros_like(X); var=0
        for j,L in enumerate(s.sea.L[:3]):
            lam=(22.,5.5,1.5)[j]; w=S_((lam/3.-cell)/(lam/3.*.75)).astype(np.float32); R_=w[:,0]>.01
            if not R_.any(): continue
            q=s.sea.smp(j,X[R_],Y[R_],(0,1,2)); Z[R_]+=q[0]*w[R_]; DX[R_]+=q[1]*w[R_]*s.sea.chop; DY[R_]+=q[2]*w[R_]*s.sea.chop
            if s.sea.hs>.25 and j in(0,1):          # white water where the crests are pressed together, and for a moment after
                for dt,g in((0.,1.),(.3,.7),(.65,.4)):
                    if dt: s2=Sea.__new__(Sea); s2.__dict__.update(s.sea.__dict__); s2.t=None; s2.at(t-dt)
                    else: s2=s.sea
                    N=s2.N; e=L/N; z,cx,cy=s2.M[j]; gx=lambda A:(np.roll(A,-1,0)-np.roll(A,1,0))/2/e; gy=lambda A:(np.roll(A,-1,1)-np.roll(A,1,1))/2/e; J=(1+gx(cx)*s.sea.chop)*(1+gy(cy)*s.sea.chop)-gx(cy)*gy(cx)*s.sea.chop**2; old=s2.M[j]; s2.M=list(s2.M); s2.M[j]=(np.clip((.62-J)*2.2,0,1).astype(np.float32),)+old[1:]; foam[R_]=np.maximum(foam[R_],s2.smp(j,X[R_],Y[R_])[0]*g); s2.M[j]=old
        X0,Y0=X,Y; X=X+DX; Y=Y+DY
        for k in s.wk: dz,fo=s.wakeat(k,X0,Y0,t); Z+=dz; foam=np.maximum(foam,fo)
        for k in s.hl+[dict(at=q["path"],rot=q.get("rot"),L=q["L"],B=q["B"]) for q in s.wk]:
            p=np.array(k["at"](t) if callable(k["at"]) else k["at"],float)[:2]; rt=k.get("rot"); rt=rt(t) if callable(rt) else rt
            if rt is None: q=np.array(k["at"](t+.05),float)[:2]-np.array(k["at"](t-.05),float)[:2]; rt=math.atan2(q[1],q[0])
            u=(X-p[0])*math.cos(rt)+(Y-p[1])*math.sin(rt); v=-(X-p[0])*math.sin(rt)+(Y-p[1])*math.cos(rt); l=np.clip(np.abs(u)/(k["L"]/2),0,1); b=k["B"]/2*(1-l**3.2)**.6; d=np.where(np.abs(u)<k["L"]/2,b-np.abs(v),-9.); Z=Z-.9*S_(d/.35-.15); foam=np.maximum(foam,.42*S_(1-np.abs(d-.0)/.34)*(d>-3))
        D=np.hypot(X0-o[0],Y0-o[1]); P=np.stack([X,Y,Z],-1).reshape(-1,3); put(s.o,P); at=s.o.data.attributes; at["foam"].data.foreach_set("value",np.clip(foam,0,1).astype(np.float32).ravel()); at["far"].data.foreach_set("value",np.sqrt(D*D+h*h).astype(np.float32).ravel())
        for n_,(im,j,g) in enumerate(zip(list(s.im),(2,3),(s.g2,s.g3))):
            z=s.sea.M[j][0]; 
            if j==2: wm=1.
            a=float(np.abs(z).max())+1e-6; v=np.ones((256,256,4),np.float32); v[...,:3]=(z.T/a*.5+.5)[...,None]; s.im[n_]=fresh(im,v,256,256); g.default_value=2*a*(.55 if j==2 else 1.)
    def wakeat(s,k,X,Y,t):
        """bow wave, the two arms behind it, the broken water of the stern"""
        L,B=k["L"],k["B"]; tt=t-np.arange(0,26,.3); p=np.array([np.array(k["path"](a),float)[:2] for a in tt]); q=np.array(k["path"](t+.05),float)[:2]-np.array(k["path"](t-.05),float)[:2]; v=np.linalg.norm(q)/.1; d=q/(np.linalg.norm(q)+1e-9); near=(np.abs(X-p[0,0])<60+v*26)&(np.abs(Y-p[0,1])<60+v*26); dz=np.zeros_like(X); fo=np.zeros_like(X)
        if v<.15 or not near.any(): return dz,fo
        x,y=X[near],Y[near]; rx,ry=x-p[0,0],y-p[0,1]; al=rx*d[0]+ry*d[1]; behind=np.maximum(L/2-al,0.); tau=np.clip(behind/v,0,25.9); px=np.interp(tau,np.arange(0,26,.3),p[:,0])+d[0]*L/2; py=np.interp(tau,np.arange(0,26,.3),p[:,1])+d[1]*L/2; j=np.minimum((tau/.3).astype(int),len(p)-2); tg=p[j]-p[j+1]; tg/=np.linalg.norm(tg,axis=1,keepdims=True)+1e-9; ex,ey=x-px,y-py; lat=-ex*tg[:,1]+ey*tg[:,0]; a=np.abs(lat); s_=behind; A=min(.0085*v*v,.26)*k.get("foam",1.)**.5; lam=2*np.pi*v*v/G_
        w=B*.42*np.clip(s_/(L*.28),0,1)**.6; arm=w+s_*.30; rid=np.exp(-((a-arm)/(.35+.05*s_))**2)*np.exp(-s_/(9+6*v))*np.clip(s_/.8,0,1); z=A*rid*(1+.5*np.cos(2*np.pi*(a-arm)/max(lam*.5,.8))); inner=(a<arm)*S_((arm-a)/1.5); z=z+A*.45*np.cos(2*np.pi*s_/max(lam,1.)+.4)*inner*np.exp(-s_/(20+8*v))*(s_>L*.8); bow=np.exp(-((a-B*.22)**2)/(B*.20)**2-((al-L*.44)/1.3)**2); z=z+A*.9*bow
        st=S_((s_-L*.90)/1.5)*np.exp(-((a/(B*.30+.07*np.sqrt(np.maximum(s_-L,0)*v)+.01))**4))*np.exp(-np.maximum(s_-L,0)/(6.+5.*v)); f=np.maximum.reduce([.62*st*(.45+.55*np.exp(-np.maximum(s_-L,0)/3.)),.75*rid*np.exp(-s_/(3+1.2*v))*min(v/2.6,1.1),bow*min(v/2.6,.9),.55*np.exp(-((a-w-.15)/.32)**2)*(s_<L)*(s_>.3)*min(v/3.,1.)]); dz[near]=z; fo[near]=f*min(v/2.,1.)*k.get("foam",1.); return dz,fo
    # ------------------------------------------------ sky
    def sky(s):
        w=s.sc.world or bpy.data.worlds.new("w"); s.sc.world=w; w.use_nodes=True; t=w.node_tree; t.nodes.clear(); N=t.nodes.new; K=t.links.new; out=N("ShaderNodeOutputWorld"); s.pi=bpy.data.images.new("plate",8,8,float_buffer=True,alpha=False); s.ei=bpy.data.images.new("env",8,8,float_buffer=True,alpha=False); [setattr(q.colorspace_settings,"name","Linear Rec.709") for q in(s.pi,s.ei)]; tc=N("ShaderNodeTexCoord"); a=N("ShaderNodeTexImage"); a.image=s.pi; a.extension="EXTEND"; a.interpolation="Cubic"; K(tc.outputs["Window"],a.inputs[0]); e=N("ShaderNodeTexEnvironment"); e.image=s.ei; s.na,s.ne=a,e; b1,b2=N("ShaderNodeBackground"),N("ShaderNodeBackground"); K(a.outputs[0],b1.inputs[0]); K(e.outputs[0],b2.inputs[0]); s.b1,s.b2=b1,b2; lp=N("ShaderNodeLightPath"); mx=N("ShaderNodeMixShader"); K(lp.outputs["Is Camera Ray"],mx.inputs[0]); K(b2.outputs[0],mx.inputs[1]); K(b1.outputs[0],mx.inputs[2]); K(mx.outputs[0],out.inputs[0]); s.sunl=sun((0,0,1),1.); w.cycles.sampling_method="MANUAL"; w.cycles.sample_map_resolution=512
    def load(s,im,f):
        a=np.load(f).astype(np.float32); h,w=a.shape[:2]; a=np.maximum(a,0)
        q=np.ones((h,w,4),np.float32); q[...,:3]=a[::-1,:,:3]; env=im is s.ei; k=fresh(im,q,w,h)
        if env: s.ei=k; s._ea=a[...,:3]; s._en=f
        else: s.pi=k
    # ------------------------------------------------ air: haze by distance and height, worked out exactly along every ray
    def group(s):
        g=bpy.data.node_groups.new("air","ShaderNodeTree"); g.interface.new_socket("S",in_out="INPUT",socket_type="NodeSocketShader"); g.interface.new_socket("S",in_out="OUTPUT",socket_type="NodeSocketShader"); N=g.nodes.new; K=g.links.new; I=N("NodeGroupInput"); O=N("NodeGroupOutput")
        def v(k): q=N("ShaderNodeValue"); s.V[k]=q.outputs[0]; return q.outputs[0]
        def c(k): q=N("ShaderNodeRGB"); s.V[k]=q.outputs[0]; return q.outputs[0]
        def ma(op,*a,cl=False):
            q=N("ShaderNodeMath"); q.operation=op; q.use_clamp=cl
            for i,x in enumerate(a): K(x,q.inputs[i]) if hasattr(x,"links") else setattr(q.inputs[i],"default_value",x)
            return q.outputs[0]
        def vm(op,*a,out=0,scale=None):
            q=N("ShaderNodeVectorMath"); q.operation=op
            for i,x in enumerate(a): K(x,q.inputs[i]) if hasattr(x,"links") else setattr(q.inputs[i],"default_value",x)
            if scale is not None: K(scale,q.inputs["Scale"]) if hasattr(scale,"links") else setattr(q.inputs["Scale"],"default_value",scale)
            return q.outputs[out]
        geo=N("ShaderNodeNewGeometry"); lp=N("ShaderNodeLightPath"); d=lp.outputs["Ray Length"]; P=geo.outputs["Position"]; In=geo.outputs["Incoming"]; z=lambda a:(lambda q:(K(a,q.inputs[0]),q.outputs[2])[1])(N("ShaderNodeSeparateXYZ")); z1=z(P); z0=ma("ADD",z1,ma("MULTIPLY",z(In),d)); tot=None
        ns=N("ShaderNodeTexNoise"); ns.inputs["Detail"].default_value=4.; off=N("ShaderNodeCombineXYZ"); tm=v("time"); K(ma("MULTIPLY",tm,.5),off.inputs[0]); K(ma("MULTIPLY",tm,-.35),off.inputs[1]); K(vm("SCALE",vm("ADD",P,off.outputs[0]),scale=.016),ns.inputs["Vector"]); wob=ma("MULTIPLY_ADD",ns.outputs[0],1.9,.05)
        for k,h,nn in(("fog","fogh",0),("low","lowh",1)):
            H=v(h); rho=v(k); e0=ma("EXPONENT",ma("DIVIDE",ma("MULTIPLY",ma("MAXIMUM",z0,0.),-1.),H)); e1=ma("EXPONENT",ma("DIVIDE",ma("MULTIPLY",ma("MAXIMUM",z1,0.),-1.),H)); dz=ma("SUBTRACT",z1,z0); sg=ma("MULTIPLY",ma("SUBTRACT",ma("MULTIPLY",ma("GREATER_THAN",dz,0.),2.),1.),ma("MAXIMUM",ma("ABSOLUTE",dz),.02)); m_=ma("MAXIMUM",ma("DIVIDE",ma("MULTIPLY",H,ma("SUBTRACT",e0,e1)),sg),ma("MINIMUM",e0,e1)); od=ma("MULTIPLY",ma("MULTIPLY",rho,m_),d); od=ma("MULTIPLY",od,wob) if nn else od; tot=od if tot is None else ma("ADD",tot,od)
        T=ma("EXPONENT",ma("MULTIPLY",tot,-1.)); sd=N("ShaderNodeCombineXYZ"); s.V["sd"]=sd.inputs; cs=ma("MAXIMUM",ma("MULTIPLY",vm("DOT_PRODUCT",In,sd.outputs[0],out=1),-1.),0.); g1=ma("POWER",cs,5.); col=vm("ADD",c("air"),vm("SCALE",c("beam"),scale=g1)); gl=vm("SCALE",c("glow"),scale=ma("EXPONENT",ma("ADD",ma("DIVIDE",ma("MAXIMUM",z1,0.),-60.),ma("DIVIDE",d,-420.)))); em=N("ShaderNodeEmission"); K(vm("ADD",col,gl),em.inputs[0]); mx=N("ShaderNodeMixShader"); ok=ma("MAXIMUM",lp.outputs["Is Camera Ray"],lp.outputs["Is Glossy Ray"]); K(ma("MULTIPLY",ma("SUBTRACT",1.,T),ok),mx.inputs[0]); K(I.outputs[0],mx.inputs[1]); K(em.outputs[0],mx.inputs[2]); K(mx.outputs[0],O.inputs[0]); return g
    def air(s,skip=("fire","plate","card","ember","mist")):
        """wraps every material of the scene in the air; call once when everything is built (again for late ones)"""
        g=bpy.data.node_groups.get("air") or s.group()
        for m in bpy.data.materials:
            if not m.use_nodes or m.name.lower().startswith(skip) or m.get("aired"): continue
            o=next((n for n in m.node_tree.nodes if n.type=="OUTPUT_MATERIAL" and n.is_active_output),None)
            if o is None or not o.inputs["Surface"].links: continue
            l=o.inputs["Surface"].links[0].from_socket; q=m.node_tree.nodes.new("ShaderNodeGroup"); q.node_tree=g; m.node_tree.links.new(l,q.inputs[0]); m.node_tree.links.new(q.outputs[0],o.inputs["Surface"]); m["aired"]=1
    def tick(s,i,t,skydir=None,water=True):
        w=s.w
        if skydir:
            f=f"{skydir}/p{i:04d}.npy"; os.path.exists(f) and s.load(s.pi,f); ev=sorted(x for x in os.listdir(skydir) if x[0]=="e" and int(x[1:5])<=i); ev and s.load(s.ei,skydir+"/"+ev[-1])
        if s.ei.size[0]>8 and w.get('airsky',1.)>0 and s.sc.camera:          # the air has the colour of the sky low over the horizon
            if getattr(s,'_ek',None)!=s._en: A=s._ea; s.hz=A[int(A.shape[0]*.475):int(A.shape[0]*.497)].mean(0); s._ek=s._en
            f_=s.sc.camera.matrix_world.to_3x3()@Vector((0,0,-1)); n_=len(s.hz); c_=int(((-math.atan2(f_.y,f_.x)/(2*math.pi)+.5)%1)*n_); s.hza=[float(a) for a in s.hz[[(c_+q)%n_ for q in range(-60,61)]].mean(0)]
        s.b1.inputs[1].default_value=val(w.get("skyk",1.),t); s.b2.inputs[1].default_value=val(w.get("envk",1.),t); d=vec(w["sun"],t); s.sunl.rotation_euler=(-Vector(d)).to_track_quat("-Z","Y").to_euler(); s.sunl.data.energy=val(w["sunk"],t); s.sunl.data.color=vec(w["suncol"],t); s.sunl.data.angle=math.radians(w.get("sunang",.6)); s.col.default_value=(*vec(w["water"],t),1); s.rough.default_value=.045+.03*min(s.sea.U/8,1)
        for k in("fog","fogh","low","lowh"):
            if k in s.V: s.V[k].default_value=val(w.get(k,10.),t)
        if s.V:
            s.V["time"].default_value=t; n=np.array(d)/np.linalg.norm(d)
            for a,b in zip(s.V["sd"],n): a.default_value=float(b)
            for k in("air","beam","glow"): s.V[k].default_value=(*vec(w.get(k,(0,0,0)),t),1)
            if getattr(s,'hza',None): e=w.get('airsky',1.); s.V['air'].default_value=(*[a*e+b*(1-e) for a,b in zip(s.hza,vec(w['air'],t))],1)
        s.sc.view_settings.exposure=val(w.get("expo",0.),t)
        if water: s.surf(i,t)
