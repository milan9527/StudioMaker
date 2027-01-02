"""flags.py : war flags out of clo.py. Flag(kind,seq,tex,at,rot=0,scale=1,phase=0,pole=True,glow=..).tick(i)
kind banner (1.55 x 3.1 m, hoist on the pole), tri (1.6 high, 2.5 long), streamer (.44 x 4.2, hangs from a bar), altar (.50 x .72) ; seq still, breeze, strong, turn (calm, from 1.0-1.7 s on the wind comes up, streams at 3 s)
at = top of the cloth on the pole; rot = radians, direction TO which the wind blows (0 = +x ; north-west = 3*pi/4); phase = any whole number: other movement and other moment; tex = name of tex/flag_NAME.png or (text, colour)
burn: Flag(...,burn=dict(t0=1.,at=(u,v),speed=.35)) : a hole eats its way from (u right, v down; 0..1)"""
import bpy,os,math,numpy as np; from mathutils import Matrix,Vector; from bk import *
DIR=next((d for d in("nature/","") if os.path.isdir(d+"flagsim")),"nature/"); _M={}; _P={}; SIZE=dict(banner=(1.55,3.1),tri=(2.5,1.6),streamer=(.44,4.2),altar=(.72,.50))
CH={("曹","indigo"):"cao",("曹","red"):"cao_red",("周","red"):"zhou",("黄","azure"):"huang",("黃","azure"):"huang",("帅","yellow"):"shuai",("帥","yellow"):"shuai"}
def seqdata(kind,seq,p):
    k=f"{kind}_{seq}_{p}"
    if k not in _P: z=np.load(f"{DIR}flagsim/{k}.npz"); _P[k]=(z["x"],z["lo"].astype(np.float32),((z["hi"]-z["lo"])/65535).astype(np.float32))
    return _P[k]
def cloth_mat(tex,kind,burn=None):
    key=(tex,kind,None if burn is None else id(burn))
    if key in _M: return _M[key]
    m=Mat("flag "+tex,Roughness=.62,Specular_IOR_Level=.28,Sheen_Weight=.25,Sheen_Roughness=.35); im=m.t.nodes.new("ShaderNodeTexImage"); im.image=bpy.data.images.load(os.path.abspath(f"{DIR}tex/flag_{tex}.png"),check_existing=True); im.extension="EXTEND"; im.interpolation="Cubic"; uv=m.t.nodes.new("ShaderNodeUVMap"); uv.uv_map="uv"; m.link(uv.outputs[0],im.inputs[0]); W,H=SIZE[kind]; P=m.vm("MULTIPLY",uv.outputs[0],(W,H,0.)); c=im.outputs[0]; al=im.outputs[1]
    # plain weave: threads of .9 mm, seen only from near ; crumples
    sx=m.n("SeparateXYZ",0,i_Vector=P); sy=m.n("SeparateXYZ",1,i_Vector=P); th=lambda a:m.ma("SINE",m.ma("MULTIPLY",a,6.2832/.0016)); wv=m.ma("MULTIPLY",th(sx),th(sy)); cr=m.noise(P,7.,5.,.6); m.set("Normal",m.bump(cr,.010,.6,m.bump(wv,.00012,.5))); c=m.mix(1.,c,m.mix(m.ma("MULTIPLY_ADD",wv,.5,.5),(.90,.90,.90),(1.06,1.06,1.06)),"MULTIPLY"); em=None
    if burn is not None:
        bt=m.at("burn"); bt=m.ma("ADD",bt,m.ma("MULTIPLY",m.ma("SUBTRACT",m.noise(P,9.,6.,.65),.5),.55)); T=m.n("Value"); m.burnT=T.node.outputs[0]; d=m.ma("SUBTRACT",bt,T); al=m.ma("MULTIPLY",al,m.ma("GREATER_THAN",d,0.)); ch=m.ramp(d,0.,.55); c=m.mix(ch,(.006,.005,.004),c); br=m.ramp(d,.25,1.1); c=m.mix(br,m.mix(1.,c,(.42,.24,.12),"MULTIPLY"),c); gl=m.ma("MULTIPLY",m.ramp(d,.10,.0),m.ramp(m.noise(P,40.,2.),.35,.65,.25,1.)); em=gl
        m.set("Emission Color",(1.,.20,.025)); m.set("Emission Strength",m.ma("MULTIPLY",gl,16.))
    m.set("Base Color",c); tl=m.n("BsdfTranslucent",i_0=m.mix(1.,c,(1.15,1.05,.95),"MULTIPLY")); mx=m.n("MixShader",i_0=.36,i_1=m.b.outputs[0],i_2=tl); tr=m.n("BsdfTransparent"); m.out(m.n("MixShader",i_0=al,i_1=tr,i_2=mx)); m.m.use_transparent_shadow=True if hasattr(m.m,"use_transparent_shadow") else None; _M[key]=m; return m
def wood(col=(.10,.055,.03)):
    if "pole" not in _M: m=Mat("pole lacquer",Roughness=.45); P=m.n("TexCoord",3); m.set("Base Color",m.mix(m.noise(P,14.,5.),tuple(x*.6 for x in col),tuple(x*1.3 for x in col))); m.set("Normal",m.bump(m.noise(P,30.),.002)); _M["pole"]=m; b=Mat("flag bronze",Metallic=1.,Roughness=.35); b.set("Base Color",(.42,.27,.11)); _M["brz"]=b; h=Mat("tassel",Roughness=.9); h.set("Base Color",(.35,.02,.015)); _M["tas"]=h
    return _M["pole"],_M["brz"],_M["tas"]
class Flag:
    def __init__(s,kind,seq,tex,at=(0,0,0),rot=0.,scale=1.,phase=0,pole=True,down=None,burn=None,coll=None):
        s.k=kind; s.q=seq; s.ph=phase; s.D=seqdata(kind,seq,phase%6); nF,nu,nv=s.D[0].shape[:3]; s.nF=nF; s.off=(phase//6*29)%90 if seq!="turn" else 0
        if not isinstance(tex,str): tex=(kind if kind in("banner","tri") else kind)+"_"+CH[tuple(tex)]
        s.burn=burn; m=cloth_mat(tex,kind,burn); s.m=m; u,v=np.meshgrid(np.linspace(0,1,nu),np.linspace(0,1,nv),indexing="ij"); F=grid(nu,nv); UV=np.stack([u.ravel()[F],1-v.ravel()[F]],-1); at_={}
        if burn is not None: W,H=SIZE[kind]; bu,bv=burn.get("at",(.55,.8)); dx,dz=(u-bu)*W,(v-bv)*H; r=np.hypot(dx,np.where(dz<0,dz*.55,dz*1.3)); at_["burn"]=(r/burn.get("speed",.45)).ravel()
        s.o=mesh(f"flag {tex}",np.zeros((nu*nv,3)),F,m,at_,UV,1 if kind!="altar" else 0,coll=coll); s.M=Matrix.Translation([float(a) for a in at])@Matrix.Rotation(rot,4,"Z")@Matrix.Scale(scale,4); s.o.matrix_world=s.M; s.P=[s.o]
        if pole: s.pole(down if down is not None else 2.2,scale)
        s.tick(0)
    def pole(s,down,sc):
        W,H=SIZE[s.k]; a,b,c=wood(); n=14
        if s.k=="streamer": L=[(0,-.30,0),(0,.30,0)]; X=tube(np.array(L),[.012,.012],10); s.P.append(mesh("bar",X.reshape(-1,3),grid(2,10,True),a)); s.P.append(mesh("cord",tube(np.array([(0,-.28,0),(0,0,.25),(0,.28,0)]),[.004]*3,6).reshape(-1,3),grid(3,6,True),c))
        else:
            r=.018 if s.k!="altar" else .009; top=.30 if s.k!="altar" else .10; z=np.linspace(-H-down,top,24); X=tube(np.c_[0*z,0*z,z],np.linspace(r*1.25,r*.9,24),n); s.P.append(mesh("pole",X.reshape(-1,3),grid(24,n,True),a)); q=.11 if s.k!="altar" else .04; p=np.array([(0,0,0),(.16,0,.05),(.34,0,.20),(.20,0,.45),(.05,0,.90),(0,0,1.)]); h=np.linspace(0,1,20); R=np.interp(h,p[:,2],p[:,0]); f=np.arange(n)/n*6.2832; Y=np.stack([R[:,None]*np.cos(f)*q*1.6,R[:,None]*np.sin(f)*q*.5,np.repeat(h[:,None],n,1)*q*2.2+top],-1); s.P.append(mesh("finial",Y.reshape(-1,3),grid(20,n,True),b,sub=1))
            if s.k!="altar":          # red yak hair under the point
                g=np.random.default_rng(s.ph); N=160; a0=g.uniform(0,6.28,N); L=g.uniform(.10,.19,N); t=np.linspace(0,1,7)[None]; X=np.stack([np.cos(a0)[:,None]*(.018+.045*t**.6*g.uniform(.6,1.2,(N,1))),np.sin(a0)[:,None]*(.018+.045*t**.6*g.uniform(.6,1.2,(N,1))),top-L[:,None]*t],-1); s.P.append(curves("tassel",X,.0012,c))
        for o in s.P[1:]: o.matrix_world=s.M
    def pts(s,i):
        x,lo,k=s.D; n=s.nF-s.off
        if s.q!="turn" and i>=n-1: j=(n-2)-(i-n)%(n-1)          # longer than the recording: backwards again
        else: j=min(i,n-1)
        return lo+x[max(j,0)+s.off].reshape(-1,3).astype(np.float32)*k
    def tick(s,i):
        put(s.o,s.pts(i))
        if s.burn is not None: s.m.burnT.default_value=i/24-s.burn.get("t0",0.)
    def move(s,M): s.M=M; [setattr(o,"matrix_world",M) for o in s.P]
