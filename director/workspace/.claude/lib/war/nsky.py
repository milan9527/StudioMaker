"""sky.py JOB.npz OUTDIR : clouds by ray marching on the GPU (Warp). For every frame a plate through the film camera and a small map of the whole sky for the light.
JOB: cam (F,4,4) camera to world (blender: looks to -z), tan (F,2) half width/height tangents, res (w,h), frames idx, st dict of arrays per frame: cover, dark, hole (radius km), holex,holey, sun (3), suncol(3), sunk, haze(3), hazed (km), sky0(3) zenith, sky1(3) horizon, flash (n: x,y,z,power), rain (amount), rx,ry (centre km), t (s)"""
import sys,os,json,time,numpy as np,warp as wp; wp.init(); D="cuda:0"; T0=time.time(); J=np.load(sys.argv[1],allow_pickle=True); O=sys.argv[2]; os.makedirs(O,exist_ok=True); st=J["st"].item(); F=len(J["cam"]); W,H=[int(a) for a in J["res"]]
@wp.struct
class St:
    t:float; cover:float; dark:float; hole:float; hx:float; hy:float; sun:wp.vec3; sc:wp.vec3; sk:float; haze:wp.vec3; hz:float; z0:float; z1:float; s0:wp.vec3; s1:wp.vec3; f:wp.vec4; rain:float; rx:float; ry:float; rr:float; mist:float; seed:wp.uint32; scale:float; wind:float; star:float; moon:float; fg:float; fx:float; fy:float; fr:float; fc:wp.vec3
@wp.func
def fbm(s:wp.uint32,p:wp.vec3,o:int):
    a=0.5; r=float(0.0); q=p; k=float(a)
    for i in range(o): r=r+k*wp.noise(wp.uint32(int(s)+i*7),q); q=q*2.03+wp.vec3(1.7,9.2,3.1); k=k*0.5
    return r
@wp.func
def dens(p:wp.vec3,s:St,o:int):          # km ; cloud between z0 and z1
    h=(p[2]-s.z0)/(s.z1-s.z0)
    if h<0.0 or h>1.0: return 0.0
    q=wp.vec3(p[0]+s.wind*s.t,p[1]+s.wind*0.4*s.t,p[2]*1.25); big=wp.noise(s.seed,wp.vec3(q[0]*0.22,q[1]*0.22,s.t*0.012)); n=fbm(wp.uint32(int(s.seed)+3),q*s.scale+wp.vec3(0.0,0.0,-s.t*0.03),o)
    c=s.cover+big*0.42
    if s.hole>0.0: dx=p[0]-s.hx; dy=p[1]-s.hy; r=wp.sqrt(dx*dx+dy*dy)+0.34*wp.noise(wp.uint32(int(s.seed)+11),q*1.7)*wp.min(s.hole*1.6,1.0); c=c-1.7*(1.0-wp.smoothstep(s.hole*0.55,s.hole*1.12,r))
    base=0.16+0.22*wp.noise(wp.uint32(int(s.seed)+5),wp.vec3(q[0]*0.8,q[1]*0.8,s.t*0.01)); prof=wp.smoothstep(wp.max(base-0.10,0.0),base+0.10,h)*(1.0-wp.smoothstep(0.45,1.0,h)*0.85); d=n*1.75+c-0.42-(1.0-prof)*0.9
    return wp.clamp(d*2.6,0.0,1.0)
@wp.func
def lit(p:wp.vec3,s:St):          # how much sun arrives
    if s.sk<=0.0: return 0.0
    l=(s.z1-p[2])/wp.max(s.sun[2],0.12); l=wp.min(l,3.5); a=float(0.0); n=6
    for i in range(n): u=(float(i)+0.5)/6.0; u=u*u; a=a+dens(p+s.sun*(l*u),s,3)*(2.0*((float(i)+0.5)/6.0)/6.0)*l
    return wp.exp(-a*7.5)*0.86+0.14*wp.exp(-a*1.3)
@wp.kernel
def sunmap(m:wp.array2d(dtype=float),s:St,L:float):
    i,j=wp.tid(); x=(float(i)/255.0-0.5)*L; y=(float(j)/255.0-0.5)*L; p=wp.vec3(x,y,s.z0+0.001); l=(s.z1-s.z0)/wp.max(s.sun[2],0.12); a=float(0.0)
    for k in range(10): a=a+dens(p+s.sun*(l*(float(k)+0.5)/10.0),s,3)*l/10.0
    m[i,j]=wp.exp(-a*6.5)
@wp.func
def look(m:wp.array2d(dtype=float),x:float,y:float,L:float):
    u=wp.clamp((x/L+0.5)*255.0,0.0,254.0); v=wp.clamp((y/L+0.5)*255.0,0.0,254.0); i=int(u); j=int(v); a=u-float(i); b=v-float(j); return (m[i,j]*(1.0-a)+m[i+1,j]*a)*(1.0-b)+(m[i,j+1]*(1.0-a)+m[i+1,j+1]*a)*b
@wp.func
def disc(d:wp.vec3,s:St):          # the moon itself with its seas, and the stars
    o=wp.vec3(0.0,0.0,0.0); a=wp.acos(wp.clamp(wp.dot(d,s.sun),-1.0,1.0)); R=0.0072
    if s.moon>0.0 and a<R*1.15:
        x=wp.normalize(wp.cross(wp.vec3(0.0,0.0,1.0),s.sun)); y=wp.cross(s.sun,x); q=wp.vec3(wp.dot(d,x)/R,wp.dot(d,y)/R,0.0); r=a/R; e=1.0-wp.smoothstep(0.97,1.04,r); m=0.80-0.34*wp.smoothstep(0.02,0.45,wp.noise(wp.uint32(5),q*1.5+wp.vec3(2.0,1.0,0.3))+0.35*wp.noise(wp.uint32(6),q*4.1))+0.10*wp.noise(wp.uint32(9),q*9.0); o=wp.vec3(1.0,0.97,0.90)*(s.moon*e*m*(0.78+0.22*wp.sqrt(wp.max(1.0-r*r,0.0))))
    if s.star>0.0 and a>R*1.1:
        q=d*150.0; c=wp.vec3(wp.floor(q[0]),wp.floor(q[1]),wp.floor(q[2])); g=wp.rand_init(int(c[0])*7919+int(c[1])*104729+int(c[2])*1299709); k=wp.randf(g)
        if k>0.972: p=c+wp.vec3(0.2+0.6*wp.randf(g),0.2+0.6*wp.randf(g),0.2+0.6*wp.randf(g)); p=wp.normalize(p); t=wp.length(d-p); b=wp.pow(wp.randf(g),5.0)*3.0+0.16; o=o+wp.vec3(0.85,0.92,1.0)*(s.star*b*wp.exp(-t*t/1.6e-7)*wp.smoothstep(0.02,0.35,d[2])*(0.75+0.25*wp.sin(s.t*6.0+k*900.0)))
    return o
@wp.kernel
def march(out:wp.array2d(dtype=wp.vec4),M:wp.mat44,tx:float,ty:float,s:St,m:wp.array2d(dtype=float),L:float,w:int,h:int,sph:int,N:int,seed:int):
    y,x=wp.tid(); rng=wp.rand_init(seed,y*w+x); org=wp.vec3(M[0,3],M[1,3],M[2,3])*0.001
    if sph==1: az=(float(x)+0.5)/float(w)*6.2831853; el=1.5707963-(float(y)+0.5)/float(h)*3.1415926; d=wp.vec3(wp.cos(el)*wp.cos(az-3.1415926),-wp.cos(el)*wp.sin(az-3.1415926),wp.sin(el))
    else: u=((float(x)+0.5)/float(w)*2.0-1.0)*tx; v=(1.0-(float(y)+0.5)/float(h)*2.0)*ty; d=wp.normalize(wp.vec3(M[0,0]*u+M[0,1]*v-M[0,2],M[1,0]*u+M[1,1]*v-M[1,2],M[2,0]*u+M[2,1]*v-M[2,2]))
    ds=wp.dot(d,s.sun); up=wp.max(d[2],0.0); sky=s.s0*wp.pow(up,0.55)+s.s1*(1.0-wp.pow(up,0.55)); g1=wp.pow(wp.max(ds,0.0),900.0)*24.0*wp.where(s.moon>0.0,0.10,1.0); g2=wp.pow(wp.max(ds,0.0),40.0)*0.9+wp.pow(wp.max(ds,0.0),7.0)*0.28; sky=sky+s.sc*(s.sk*(g1+g2)*0.35); sky=sky+disc(d,s)*(1.0-float(sph)); col=wp.vec3(0.0,0.0,0.0); tr=float(1.0); dz=float(0.0)
    if d[2]>0.004:
        a=wp.max((s.z0-org[2])/d[2],0.0); b=wp.min((s.z1-org[2])/d[2],a+9.0)
        if a<46.0 and b>a:
            st_=(b-a)/float(N); ph=0.42+0.95*wp.pow(wp.max(ds,0.0),9.0)+0.35*wp.pow(0.5+0.5*ds,2.0); wsum=float(0.0)
            for i in range(N):
                q=a+(float(i)+wp.randf(rng))*st_; p=org+d*q; e=dens(p,s,6)
                if e>0.003:
                    hh=(p[2]-s.z0)/(s.z1-s.z0); sl=lit(p,s); oc=dens(p+wp.vec3(0.05,0.0,0.16),s,4)*0.9+dens(p+wp.vec3(0.0,0.06,0.42),s,3)*1.5+dens(p+wp.vec3(0.0,0.0,0.85),s,2)*1.5; amb=(s.s0*0.55+s.s1*0.45)*(wp.exp(-oc*1.35)*1.15+0.15+0.12*hh)*s.dark; c=s.sc*(s.sk*sl*ph*1.6)+amb+s.haze*0.10*(1.0-hh)+wp.vec3(0.030,0.036,0.043)*wp.max(0.0,wp.min(1.0,(s.dark-1.2)*4.0))
                    gd=wp.vec3(s.fx-p[0],s.fy-p[1],p[2]*0.8); c=c+s.fc*(s.fg*(0.35+0.9*wp.exp(-oc*0.9))*(1.0-0.55*hh)/(1.0+wp.dot(gd,gd)/(s.fr*s.fr))); fl=wp.vec3(s.f[0],s.f[1],s.f[2])-p; c=c+wp.vec3(0.62,0.72,1.0)*(s.f[3]/(0.06+wp.dot(fl,fl)*3.2))
                    k=1.0-wp.exp(-e*st_*9.0); fa=1.0-wp.exp(-q/s.hz); c=c*(1.0-fa)+s.haze*fa; col=col+c*(tr*k); dz=dz+q*tr*k; tr=tr*(1.0-k)
                    if tr<0.012: break
    # air under the clouds: beams, mist, falling rain
    far=wp.where(d[2]>0.004,wp.min((s.z0-org[2])/wp.max(d[2],0.004),24.0),wp.where(d[2]<-0.0004,wp.min(-org[2]/d[2]+0.0,24.0),24.0)); far=wp.max(far,0.0); bm=wp.vec3(0.0,0.0,0.0); tb=float(1.0); nb=44
    for i in range(nb):
        u=(float(i)+wp.randf(rng))/44.0; q=far*u*u; dq=far*2.0*u/44.0; p=org+d*q; sh=look(m,p[0]+s.sun[0]/wp.max(s.sun[2],0.12)*(s.z0-p[2]),p[1]+s.sun[1]/wp.max(s.sun[2],0.12)*(s.z0-p[2]),L); lowm=wp.exp(-wp.max(p[2],0.0)*1.1); rn=float(0.0)
        if s.rain>0.0: rd=wp.sqrt((p[0]-s.rx)*(p[0]-s.rx)+(p[1]-s.ry)*(p[1]-s.ry)); stq=wp.noise(wp.uint32(77),wp.vec3(p[0]*2.6+p[2]*0.25,p[1]*2.6,p[2]*0.18+s.t*0.35)); rn=s.rain*(1.0-wp.smoothstep(s.rr*0.6,s.rr,rd))*wp.clamp(0.55+1.1*stq,0.0,1.6)
        k=(s.mist*lowm*0.055+rn*0.85)*dq; c=s.sc*(s.sk*sh*(0.10+0.85*wp.pow(wp.max(ds,0.0),6.0)+0.10*ds*ds)*1.5)+s.haze*(0.55+0.25*(1.0-rn)); a_=1.0-wp.exp(-k); bm=bm+c*(tb*a_); tb=tb*(1.0-a_)
    fc=1.0-wp.exp(-wp.where(d[2]>0.004,(s.z0-org[2])/wp.max(d[2],0.004),60.0)/(s.hz*1.4)); sky=sky*(1.0-fc*0.75)+s.haze*(fc*0.75); o=bm+(col+sky*tr)*tb; out[y,x]=wp.vec4(o[0],o[1],o[2],tr)
def S(i):
    s=St(); g=lambda k,d:(np.asarray(st[k])[i] if k in st else d); s.t=float(g("t",0)); s.cover=float(g("cover",.6)); s.dark=float(g("dark",.5)); s.hole=float(g("hole",0)); s.hx=float(g("holex",0)); s.hy=float(g("holey",1.)); q=np.asarray(g("sun",(0,.5,.8)),float); s.sun=wp.vec3(*(q/np.linalg.norm(q)).tolist()); s.sc=wp.vec3(*map(float,g("suncol",(1,.8,.5)))); s.sk=float(g("sunk",0)); s.haze=wp.vec3(*map(float,g("haze",(.1,.11,.12)))); s.hz=float(g("hazed",12)); s.z0=float(g("z0",.9)); s.z1=float(g("z1",2.6)); s.s0=wp.vec3(*map(float,g("sky0",(.1,.2,.4)))); s.s1=wp.vec3(*map(float,g("sky1",(.3,.35,.4)))); s.f=wp.vec4(*map(float,g("flash",(0,0,1.5,0)))); s.rain=float(g("rain",0)); s.rx=float(g("rx",0)); s.ry=float(g("ry",0)); s.rr=float(g("rr",9)); s.mist=float(g("mist",.2)); s.seed=wp.uint32(int(g("seed",42))); s.scale=float(g("scale",.62)); s.wind=float(g("wind",.02)); s.star=float(g("star",0)); s.moon=float(g("moon",0)); s.fg=float(g("fg",0)); s.fx=float(g("fx",0)); s.fy=float(g("fy",.4)); s.fr=float(g("fr",1.2)); s.fc=wp.vec3(*map(float,g("fc",(1.,.30,.07)))); return s
E=(1024,512); L=26.; m=wp.zeros((256,256),dtype=float,device=D); P=wp.zeros((H,W),dtype=wp.vec4,device=D); Q=wp.zeros((E[1],E[0]),dtype=wp.vec4,device=D); N=int(J["steps"]) if "steps" in J.files else 110
for i in range(F):
    s=S(i); wp.launch(sunmap,(256,256),inputs=[m,s,L],device=D); M=wp.mat44(*np.asarray(J["cam"][i],np.float32).ravel().tolist()); n=int(J["idx"][i]); tx,ty=[float(a) for a in J["tan"][i]]
    if W>8: wp.launch(march,(H,W),inputs=[P,M,tx,ty,s,m,L,W,H,0,N,n*3+1],device=D); np.save(f"{O}/p{n:04d}.npy",P.numpy().astype(np.float16))
    if i%int(J["enveach"])==0: wp.launch(march,(E[1],E[0]),inputs=[Q,M,1.,1.,s,m,L,E[0],E[1],1,70,n*3+2],device=D); np.save(f"{O}/e{n:04d}.npy",Q.numpy().astype(np.float16))
    if i%24==0: print("sky",i,"of",F,round(time.time()-T0,1),flush=True)
print("SKYDONE",round(time.time()-T0,1))
