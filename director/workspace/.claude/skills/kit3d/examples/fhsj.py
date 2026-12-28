"""Fanghu Shengjing after the silk painting of 1744 and the engraving in Le Tour du monde 1864. Lake in the south (-Y)."""
exec(open("/tmp/y/bl/arch.py").read())
def CMATS():
    g=globals(); g["RL"]=flat("red lacquer",(.30,.035,.018),.28,0,.05,40,.1); g["RD"]=flat("red wall",(.26,.035,.020),.6); g["GN"]=flat("green paint",(.018,.13,.075),.4); g["BL"]=flat("blue paint",(.012,.055,.20),.4); g["GD"]=flat("gilt",(.80,.50,.15),.25,1.,.15,60); g["YE"]=GY; g["PU"]=glaze("g_purple",(.075,.02,.09),(.12,.035,.13))
class RE:
    """Edge generator for one side of a hipped / hip-and-gable roof. a: how far the end slopes climb before the gable."""
    def __init__(s,o,ex,inw,w,D,h,a,lift,lw,front,sag=.42): s.o=V(o); s.ex=V(ex); s.inn=V(inw); s.w=w; s.d=s.ex; s.D=D; s.h=h; s.a=a; s.lift=lift; s.lw=lw; s.front=front; s.sag=sag
    def z(s,d,u,w):
        t=d/(s.D/2); e=min(u,w-u); l=s.lift*max(0,1-e/s.lw)**2.2*max(0,1-t*1.6)**1.5; return s.h*((1-s.sag)*t+s.sag*t*t)+l
    def pt(s,u,d):
        e=min(u,s.w-u); k=s.lift*.55*max(0,1-e/s.lw)**2.2*max(0,1-d/(s.D/2)*1.6); return s.o+s.ex*u+s.inn*(d-k)+V((0,0,s.z(d,u,s.w)))
    def __call__(s,u):
        e=min(u,s.w-u); m=(s.D/2 if e>=s.a-1e-6 else e) if s.front else min(e,s.a); return [s.pt(u,m*i/12) for i in range(13)]
def beast(mat): return _lib("beast"+mat.name,lambda:join([ball("b1",.10,mat,(0,0,.12),(1.5,.8,1)),ball("b2",.07,mat,(.10,0,.24)),tube("b3",[(-.1,0,.12),(-.16,0,.26),(-.10,0,.36)],.025,mat,6,lib=True),box("b4",-.09,.09,-.05,.05,0,.07,mat,.01,lib=True)],"beast",True))
def chiwen(mat): return _lib("chi"+mat.name,lambda:join([extr("cw",spline([(0,0),(.62,0),(.66,.25),(.52,.42),(.60,.70),(.42,1.02),(.12,1.10),(-.05,.92),(.10,.86),(.24,.88),(.30,.72),(.14,.55),(-.06,.40)],5,True),-.11,.11,mat,.03,lib=True),tf(volute("cwv",.15,mat,1,1.6,.035),(.34,-.12,.32)),tf(volute("cwv",.15,mat,1,1.6,.035),(.34,.12,.32))],"chi",True))
def croof(cx,cy,z,w,d,h,mt,mr,kind="xs",lift=.75,az=0,a=None):
    """z = eave height. kind xs = hip and gable, cj = pyramid, skirt = lower eave round a storey (a = its depth)."""
    with at(T(cx,cy,0,az)):
        D=d if kind!="cj" else min(w,d); x0,y0=-w/2,-d/2; A=a or (d/2 if kind=="cj" else d*.24)
        sides=[((x0,y0,z),(1,0,0),(0,1,0),w,d,1),((-x0,y0,z),(0,1,0),(-1,0,0),d,w,0),((-x0,-y0,z),(-1,0,0),(0,-1,0),w,d,1),((x0,-y0,z),(0,-1,0),(1,0,0),d,w,0)]
        for i,(o,e,n,ww,dd,fr) in enumerate(sides):
            r=RE(o,e,n,ww,d,h,A,lift,min(2.6,ww*.3),bool(fr) and kind!="skirt"); tile_roof(f"cr{i}",r,mt,pitch=.30,r=.095)
            hp=[r.pt(A*k/12,A*k/12) for k in range(13)]; ridge_bar("hip",[p+V((0,0,.04)) for p in hp],mr,.13)                     # hip ridge with its row of beasts
            q=hp[0]; dr=(hp[0]-hp[4]).normalized(); azz=math.atan2(dr.y,dr.x)
            for k in range(4 if min(w,d)>6 else 3): p=r.pt(.35+.30*k,.35+.30*k); inst(beast(mr),p+V((0,0,.36)),azz,1.05)
            # rafters under the eave
            m=max(3,int(ww/.26)); ra=_lib("raf",lambda:join([box("r1",-.045,.045,-.05,1.15,-.045,.045,GN,.01,lib=True),box("r2",-.04,.04,-.056,-.045,-.04,.04,GD,0,lib=True)],"raf",True)); aa=math.atan2(n[1],n[0])-pi/2
            for k in range(m+1): u=ww*k/m; u=min(max(u,.12),ww-.12); p=r.pt(u,.05); inst(ra,p+V((0,0,-.13)),(math.radians(16),0,aa),1)
        if kind=="xs":
            R0=RE(*sides[0][:4],d,h,A,lift,2.6,True); T0=h+z
            for s in(-1,1):
                gx=s*(w/2-A); G=[(gx,-d/2+A+(d/2-A)*k/10) for k in range(11)]; zz=lambda y:z+R0.z(min(y+d/2,d/2-y),w/2,w); L=[(y,zz(y)) for x,y in G]+[(-y,zz(y)) for x,y in G[::-1][1:]]; po=[(L[0][0],L[0][1]-.0)]+L[1:-1]+[(L[-1][0],L[-1][1])]
                gm=mesh("gable",[(gx-s*.12,y,q-.05) for y,q in po],[tuple(range(len(po)))],RD); sweep("gt",[(-.05,-.42),(.05,-.42),(.05,.0),(-.05,.0)],[(gx+s*.02,y,q) for y,q in po][::s],GD if 0 else RL); ridge_bar("vr",[(gx-s*.05,y,q+.05) for y,q in po],mr,.13); fo=flower("gf2",.5,GD,8); inst(fo,(gx+s*.0,0,z+h*.72),(0,0,s*pi/2))
                inst(chiwen(mr),(gx-s*.12,0,T0+.1),0 if s<0 else pi,1.15 if d>7 else .8); [inst(beast(mr),(gx-s*.05,y,q+.36),pi/2 if y>0 else -pi/2,1.2) for y,q in(po[1],po[-2])]
            ridge_bar("mr",[(-w/2+A,0,T0+.06),(w/2-A,0,T0+.06)],mr,.22)
        if kind=="cj": inst(_lib("bd",lambda:lathe("bd",[(0,0),(.42,0),(.42,.12),(.30,.2),(.24,.32),(.34,.42),(.36,.5),(.22,.6),(.16,.75),(.34,.95),(.42,1.2),(.36,1.45),(.18,1.65),(.06,1.85),(0,1.95)],GD,32,lib=True)),(0,0,z+h),0,min(1,w/9)+.15)
def dougong():
    def mk():
        L=[box("d0",-.09,.09,-.09,.09,0,.09,BL,.01,lib=True)]
        for k,(l,f,m) in enumerate(((.26,.16,GN),(.36,.32,BL),(.28,.46,GN))):
            z=.09+k*.13; L+=[box("d1",-l,l,-f*.7-.04,-f*.7+.04,z,z+.09,m,.012,lib=True),box("d2",-.045,.045,-f-.08,.05,z,z+.09,(BL,GN,BL)[k],.012,lib=True)]
            for s in(-1,1): L+=[box("d3",s*l-.055,s*l+.055,-f*.7-.055,-f*.7+.055,z+.09,z+.15,(GN,BL,GN)[k],.008,lib=True)]
            L.append(box("d4",-l-.006,l+.006,-f*.7-.046,-f*.7-.038,z+.0,z+.014,GD,0,lib=True))
        return join(L,"dougong",True)
    return _lib("dougong",mk)
def painted(L_,h=.42):
    """Architrave with the xuanzi pattern: green and blue fields divided by gilt lines, a gilt flower in the middle."""
    def mk():
        O=[box("p0",-L_/2,L_/2,-.11,.11,0,h,GN,.01,lib=True)]
        for s in(-1,1): O+=[box("p1",*sorted((s*L_*.18,s*L_*.33)),-.118,.118,.03,h-.03,BL,.004,lib=True)]; O+=[box("p2",s*L_*q-.012,s*L_*q+.012,-.124,.124,.02,h-.02,GD,.002,lib=True) for q in(.18,.33,.36,.46)]; O.append(tf(flower("pf",.13,GD,8),(s*L_*.255,-.12,h/2)))
        O+=[box("p3",-L_/2,L_/2,-.121,.121,z,z+.014,GD,0,lib=True) for z in(.015,h-.03)]; O+=[tf(flower("pf2",.11,GD,6),(q*L_,-.115,h/2)) for q in(-.07,0,.07)]; return join(O,"painted",True)
    return _lib(f"pa{L_:.2f}{h}",mk)
def panel(w,h):
    """Lattice leaves between the columns."""
    def mk():
        O=[box("q0",-w/2,w/2,.02,.05,0,h,flat("paper",(.50,.42,.28),.7) if 0 else WO,0,lib=True)]; k=4 if w>2 else 2
        for i in range(k):
            a=-w/2+w*i/k; b=a+w/k; O+=[box("q1",x-.03,x+.03,-.05,.05,0,h,RL,.006,lib=True) for x in(a+.03,b-.03)]+[box("q2",a,b,-.05,.05,z-.03,z+.03,RL,.006,lib=True) for z in(.05,h*.36,h*.42,h-.05)]+[box("q3",a+.10,b-.10,-.03,.03,.14,h*.36-.08,GD,.02,lib=True)]
            n=max(2,int((w/k-.12)/.10)); m=int(h*.55/.10)
            for j in range(1,n): x=a+.06+(w/k-.12)*j/n; O.append(box("q4",x-.007,x+.007,-.03,.0,h*.44,h-.07,GD if 0 else RL,0,lib=True))
            for j in range(1,m): z=h*.44+(h*.54)*j/m; O.append(box("q5",a+.05,b-.05,-.03,.0,z-.007,z+.007,RL,0,lib=True))
        return join(O,"panel",True)
    return _lib(f"pn{w:.2f}{h:.2f}",mk)
def storey(w,d,z,h,nx,ny,inset=0,dg=True,open_=False):
    """Columns, architrave, brackets and lattice of one floor (inset: gallery depth between columns and leaves)."""
    co=_lib(f"cc{h:.2f}",lambda:join([lathe("cc",[(.17,0),(.165,h)],RL,20,lib=True),lathe("cb",[(0,0),(.30,0),(.30,.06),(.20,.12),(0,.12)],MA,20,lib=True)],"cc",True)); X=[-w/2+w*i/nx for i in range(nx+1)]; Y=[-d/2+d*i/ny for i in range(ny+1)]
    for x in X: [inst(co,(x,y,z)) for y in(-d/2,d/2)]
    for y in Y[1:-1]: [inst(co,(x,y,z)) for x in(-w/2,w/2)]
    for az,L_,n,off in((0,w,nx,d/2),(180,w,nx,d/2),(90,d,ny,w/2),(270,d,ny,w/2)):
        with at(T(0,0,z,az)):
            b=L_/n
            for i in range(n):
                cx=-L_/2+b*(i+.5); inst(painted(b),(cx,-off,h-.45)); 
                if not open_: inst(panel(b-.34 if not inset else b-.05,h-.55),(cx,-off+inset+.02,.0)) if (not inset or L_-2*inset>0) else None
                sweep("gua",[(-.02,-.22),(.02,-.22),(.02,0),(-.02,0)],[(cx-b/2+.17,-off,h-.46),(cx+b/2-.17,-off,h-.46)],GN)
                if dg:
                    k=max(2,round(b/.75))
                    for j in range(k): inst(dougong(),(cx-b/2+b*(j+.5)/k,-off,h))
            if dg: box("pb",-L_/2,L_/2,-off-.10,-off+.10,h+.46,h+.58,BL,.01); box("pb2",-L_/2-.1,L_/2+.1,-off-.02,-off+.05,h,h+.5,RL,0)
def wrail(P,z,h=.95,mat=None):
    """Timber gallery rail."""
    for a,b in zip(P,P[1:]):
        a,b=V((*a,z)),V((*b,z)); L_=(b-a).length; az=math.atan2((b-a).y,(b-a).x); n=max(1,round(L_/1.6)); u=_lib(f"wr{L_/n:.2f}",lambda:join([box("w1",0,L_/n,-.03,.03,q-.03,q+.03,RL,.006,lib=True) for q in(.10,.55,h)]+[box("w2",-.05,.05,-.05,.05,0,h+.1,RL,.01,lib=True)]+[box("w3",L_/n*k/6-.012,L_/n*k/6+.012,-.015,.015,.1,.55,RL,0,lib=True) for k in range(1,6)]+[box("w4",.12,L_/n-.12,-.012,.012,.62,h-.08,GD,.01,lib=True)],"wr",True)); [inst(u,a.lerp(b,i/n),az) for i in range(n)]
def crail(P,z=None,closed=False,h=1.0):
    """White marble rail of the Qing palaces: posts with cloud heads, pierced panels."""
    P=[V((*p,z)) if z is not None else V(p) for p in P]; P=P+[P[0]] if closed else P
    po=_lib("cpo",lambda:join([box("c1",-.11,.11,-.11,.11,-.05,1.02,MA,.015,lib=True),lathe("c2",[(0,1.02),(.07,1.02),(.07,1.06),(.12,1.10),(.125,1.34),(.10,1.42),(.04,1.46),(0,1.47)],MA,20,flute=(10,.10,1.1,1.36),lib=True)],"cpo",True))
    for a,b in zip(P,P[1:]):
        L_=(b-a).length; n=max(1,round(L_/1.55)); q=(b-a)/n; hl=V((q.x,q.y,0)).length; az=math.atan2(q.y,q.x); sl=q.z
        def mk():
            O=[extr("p1",[(.10,.0),(hl-.10,.0),(hl-.10,.52),(.10,.52)],-.045,.045,MA,.01,holes=[octo(hl*.34,.17,.27,.06)] and [[(x+hl/2,zz) for x,zz in octo(hl*.34,.17,.27,.06)]],lib=True),box("p2",.1,hl-.1,-.07,.07,.76,.90,MA,.03,lib=True),box("p3",.1,hl-.1,-.02,.02,.05,.5,MD,0,lib=True)]+[tf(volute("pv",.10,MA,s,1.4,.03),(hl*k,-.0,.63)) for k in(.3,.7) for s in(-1,1)]
            o=join(O,"cpan",True)
            for v in o.data.vertices: v.co.z+=v.co.x/hl*sl
            return o
        u=_lib(f"cp{hl:.2f}{sl:.2f}",mk)
        for i in range(n): inst(u,a+q*i,az); inst(po,a+q*i,az)
    if not closed: inst(po,P[-1],0)
def base(x0,x1,y0,y1,z,z0=-1.5,rails=True,gaps=()):
    """Sumeru base of white marble standing in the lake; gaps: (side, from, to) left open for stairs."""
    box("bs",x0+.18,x1-.18,y0+.18,y1-.18,z0,z,MD,.03); pr=[(-.18,0),(.0,0),(.0,-.16),(-.06,-.24),(-.18,-.30),(-.22,-.42),(-.22,-.92),(-.18,-1.02),(-.04,-1.10),(.04,-1.2),(.04,-1.5),(.10,-1.6),(.10,-3.4),(-.22,-3.4)][::-1]
    sweep("sum",pr,[(x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z)],MA,closed=True); box("bt",x0+.2,x1-.2,y0+.2,y1-.2,z-.01,z+.012,PV2,0)
    n=int((x1-x0)/1.5); [inst(_lib("chi_s",lambda:sculpt("lionmask",h=.42,mat=MA)),(x0+(i+.5)*(x1-x0)/n,y0-.05,z-.40)) for i in range(n)]
    if rails:
        for sd,(a,b) in dict(S=((x0,y0),(x1,y0)),E=((x1,y0),(x1,y1)),N=((x1,y1),(x0,y1)),W=((x0,y1),(x0,y0))).items():
            g=sorted((q[1],q[2]) for q in gaps if q[0]==sd); A,B=V((*a,z)),V((*b,z)); L_=(B-A).length; c=.0; d=(B-A)/L_; I=.2; nn=V((-d.y,d.x,0))*I
            for u,v in g+[(L_,None)]:
                if u-c>.6: crail([A+d*c+nn,A+d*u+nn])
                c=v if v else c
def cstairs(x,y,z,w,run,az=0,z1=.15):
    with at(T(x,y,0,az)):
        n=max(3,int((z-z1)/.16)); [box("cs",-w/2,w/2,-run*(i+1)/n,-run*i/n+.02,-1.2,z-(z-z1)*(i+1)/n,MA if i%2 else MD,.012) for i in range(n)]
        for s in(-1,1): crail([(s*(w/2+.1),0,z),(s*(w/2+.1),-run,z1+.05)])
def tower2(cx,cy,z,w,d,nx,ny,h1,h2,mt,mr,az=0,mid=None,roofh=None,kind="xs",ov=1.35,balcony=True):
    """Two-storeyed hall: ground floor, lower eave or gallery, upper floor, main roof."""
    with at(T(cx,cy,0,az)):
        box("pl",-w/2-1.0,w/2+1.0,-d/2-1.0,d/2+1.0,z-.5,z+.35,MA,.03); z+=.35; storey(w,d,z,h1,nx,ny,.0); zt=z+h1+.62
        croof(0,0,zt-.10,w+2*ov,d+2*ov,(d+2*ov)*.36,mid or mt,mr,"skirt",.5,a=1.85)
        w2,d2=w-1.1,d-1.1; z2=zt+.62; box("fl2",-w2/2-.55,w2/2+.55,-d2/2-.55,d2/2+.55,z2-.22,z2,RL,.02)
        if balcony: wrail([(-w2/2-.5,-d2/2-.5),(w2/2+.5,-d2/2-.5),(w2/2+.5,d2/2+.5),(-w2/2-.5,d2/2+.5),(-w2/2-.5,-d2/2-.5)],z2)
        storey(w2,d2,z2,h2,nx,ny,.0); croof(0,0,z2+h2+.55,w2+2*ov+.5,d2+2*ov+.5,roofh or (d2+2*ov)*.44,mt,mr,kind,.85); plaque=box("plq",-.65,.65,-d2/2-1.15,-d2/2-1.05,z2+h2+.05,z2+h2+.9,BL,.03); sweep("plf",[(-.06,-.04),(.06,-.04),(.06,.04),(-.06,.04)],[(-.65,-d2/2-1.12,z2+h2+.05),(.65,-d2/2-1.12,z2+h2+.05),(.65,-d2/2-1.12,z2+h2+.9),(-.65,-d2/2-1.12,z2+h2+.9)],GD,closed=True,up=(0,1,0))
def gallery(x0,y0,x1,y1,z,w=3.0,h=3.2):
    a,b=V((x0,y0,0)),V((x1,y1,0)); L_=(b-a).length; az=math.degrees(math.atan2((b-a).y,(b-a).x)); m=(a+b)/2; n=max(1,round(L_/2.7))
    with at(T(m.x,m.y,0,az)):
        storey(L_,w,z,h,n,1,open_=True,dg=False); box("gf",-L_/2,L_/2,-w/2-.4,w/2+.4,z+h-.04,z+h+.24,RL,.02); box("gf2",-L_/2,L_/2,-w/2-.44,w/2+.44,z+h+.04,z+h+.15,GN,.01); [wrail([(-L_/2,s*(w/2+.32)),(L_/2,s*(w/2+.32))],z+h+.24) for s in(-1,1)]; [wrail([(-L_/2,s*w/2),(L_/2,s*w/2)],z,.75) for s in(-1,1)]; box("gt",-L_/2,L_/2,-w/2-.3,w/2+.3,z+h+.24,z+h+.27,PV2,0)
def pavilion(cx,cy,z,w,mt,mr,h=3.6,cross=False):
    with at(T(cx,cy,0)):
        box("pp",-w/2-.9,w/2+.9,-w/2-.9,w/2+.9,z-.3,z+.3,MA,.03); z+=.3; storey(w,w,z,h,3,3,open_=not cross); croof(0,0,z+h+.5,w+2.7,w+2.7,(w+2.7)*.38,mt,mr,"skirt",.65,a=2.0); w2=w-1.5; z2=z+h+1.65; box("pn",-w2/2,w2/2,-w2/2,w2/2,z2-.5,z2+.7,RL,.02)
        for az in(0,90,180,270):
            with at(T(0,0,0,az)): inst(painted(w2),(0,-w2/2,z2+.25)); [inst(dougong(),(-w2/2+w2*(j+.5)/7,-w2/2,z2+.68)) for j in range(7)]
        croof(0,0,z2+1.2,w2+2.6,w2+2.6,(w2+2.6)*.42,mt,mr,"cj",.75)
        if cross:
            for az in(0,90,180,270):
                with at(T(0,0,0,az)): storey(w*.55,1.7,z,h-.5,1,1,open_=True) if 0 else croof(0,-w/2-.9,z+h-.25,w*.72,3.0,1.35,mt,mr,"xs",.4,a=.7); [inst(_lib(f"cc{h:.2f}",None),(s*w*.24,-w/2-1.5,z),0,(1,1,.88)) for s in(-1,1)]
def hills():
    """Man-made hills west and north, the Western Hills far away."""
    CUR[0]="hills"
    def ter(name,x0,x1,y0,y1,f,mat,n=150):
        v=[(x0+(x1-x0)*i/n,y0+(y1-y0)*j/n,f(x0+(x1-x0)*i/n,y0+(y1-y0)*j/n)) for j in range(n+1) for i in range(n+1)]; return mesh(name,v,[(j*(n+1)+i,j*(n+1)+i+1,(j+1)*(n+1)+i+1,(j+1)*(n+1)+i) for j in range(n) for i in range(n)],mat,80)
    def near(x,y):
        a=max(0,1-((x+58)/26)**2-((y-34)/40)**2)*15*(1+.55*noise.fractal(V((x*.06,y*.06,3)),1,2,5))
        b=max(0,1-((x-5)/110)**2-((y-112)/24)**2)*15*(1+.5*noise.fractal(V((x*.05,y*.05,8)),1,2,5)); c=max(0,1-((x-70)/22)**2-((y-46)/44)**2)*8*(1+.5*noise.fractal(V((x*.07,y*.07,5)),1,2,5)); e=1.1 if ((y>24 and abs(x)<200) or (x<-46+4*math.sin(y*.2) and y>2) or (x>44+3*math.sin(y*.17) and y>4)) else -2.2; return max(a,b,c)+e
    ter("land",-160,160,-6,190,near,flat("hillgrass",(.045,.075,.020),.95,0,.8,14,.4),220); [tree(R.choice(("pine_tree_01","pine_tree_01","fir_tree_01","tree_small_02","island_tree_02")),(x,y,near(x,y)-.2),R.uniform(6,12)) for x,y in[(R.uniform(-150,150),R.uniform(4,180)) for i in range(560)] if near(x,y)>.5 and not(abs(x)<43 and y<86)]
    for i in range(46): x,y=R.uniform(-75,-42),R.uniform(6,60); z=near(x,y); inst(rocks()[i%3],(x,y,z),R.uniform(0,6),(R.uniform(.6,1.4),R.uniform(.6,1.2),R.uniform(1.2,3.6))) if z>.5 else None
    farhills(); mesh('plain',[(-1500,165,.9),(1500,165,.9),(1500,1500,.9),(-1500,1500,.9)],[(0,1,2,3)],GR)
def fanghu():
    CUR[0]="fh"; Z=2.3
    # front row on its marble platform: middle hall, two side towers, galleries, arms reaching into the lake
    base(-14,14,3.5,22,Z,gaps=[("S",11,17),("E",6,18.5),("W",0,12.5)]); [base(*sorted((s*14,s*37)),9,17.5,Z-.004,gaps=[("W",0,9),("E",0,9)]) for s in(-1,1)]; [base(s*20.5-5.5,s*20.5+5.5,5.2,9.2,Z-.008,gaps=[("N",0,11)]) for s in(-1,1)]; [base(s*34-3,s*34+3,-6,9.2,Z-.006,gaps=[("N",0,6),("S",0,6)]) for s in(-1,1)]; [base(s*34-5.6,s*34+5.6,-16.5,-5.8,Z-.01,gaps=[("N",2.6,8.6),("S",4,7.2)]) for s in(-1,1)]
    tower2(0,13,Z,17.5,8.5,5,3,4.0,3.3,GY,GG); [tower2(s*20.5,12.6,Z,7,7,3,3,3.8,3.1,GY,GG,az=90) for s in(-1,1)]
    for s in(-1,1): gallery(*((9.2,13.2,16.8,13.2) if s>0 else (-16.8,13.2,-9.2,13.2)),Z,2.8,4.2); gallery(*((24.2,13.2,35.4,13.2) if s>0 else (-35.4,13.2,-24.2,13.2)),Z,2.8,4.2); gallery(s*34,-5.6,s*34,11.8,Z,2.8,4.2); pavilion(s*34,-11,Z,5.6,GB,GY,3.4,True); cstairs(s*34,-16.5,Z,2.8,3.0); cstairs(s*20.5,5.2,Z,3.0,3.0)
    cstairs(0,3.5,Z,0.01,.1) if 0 else None
    # pavilion in the water before it, joined by a bridge
    base(-8,8,-27,-12.5,Z,gaps=[("S",1.6,4.4),("S",6.4,9.6),("S",11.6,14.4),("N",6,10),("E",5.6,8.8),("W",5.6,8.8)]); pavilion(0,-19.5,Z,6.4,GY,GG,3.7); [cstairs(x,-27,Z,2.6,3.2) for x in(-5,0,5)]; cstairs(8,-19.8,Z,2.6,3.0,90); cstairs(-8,-19.8,Z,2.6,3.0,-90)
    n=24; w=1.9; v=[]; dz=lambda t:Z+1.5*math.sin(pi*t); und=lambda t:-1.5+(Z+.35)*math.sin(pi*min(max((t-.18)/.64,0),1))**.6*1.55 if .18<t<.82 else -1.5
    for i in range(n+1): t=i/n; y=-12.7+16.4*t; v+=[(-w,y,und(t)),(w,y,und(t)),(w,y,dz(t)),(-w,y,dz(t))]
    f=[]; [f.extend([(4*i+a,4*i+(a+1)%4,4*i+4+(a+1)%4,4*i+4+a) for a in range(4)]) for i in range(n)]; recalc(mesh("bridge",v,f+[(0,1,2,3)],MA,25)); [crail([(s*(w-.12),-12.7+16.4*t,dz(t)) for t in[i/8 for i in range(9)]]) for s in(-1,1)]
    # upper terrace with the second and third rows
    zu=4.2; box("ut",-34,34,27,78,-2,zu,MD,.03); sweep("utm",[(-.05,-.4),(.05,-.4),(.12,-.28),(.22,-.15),(.22,-.02),(-.05,.03)],[(-34,78,zu),(-34,27,zu),(34,27,zu),(34,78,zu)],MA); box("utp",-33.6,33.6,27.3,77.6,zu-.01,zu+.012,PV2,0); crail([(-33.7,77,zu),(-33.7,27.3,zu),(-3,27.3,zu)]); crail([(3,27.3,zu),(33.7,27.3,zu),(33.7,77,zu)]); box("lt",-40,40,17,27.2,-2,1.6,MD,.03); cstairs(0,27,zu,5,4.0,0,1.65)
    tower2(0,46,zu,18.5,9.5,5,3,4.3,3.5,GY,PU); [tower2(s*20,45,zu,11,8,3,3,4.0,3.3,GG,PU) for s in(-1,1)]; [gallery(*((10,45.5,14,45.5) if s>0 else (-14,45.5,-10,45.5)),zu,2.8,4.6) for s in(-1,1)]
    tower2(0,66,zu,18.5,10,5,3,4.8,3.9,GB,GY,roofh=6.0); [tower2(s*21,66,zu,11,8.5,3,3,4.3,3.5,GG,GB) for s in(-1,1)]; [gallery(*((10,66,15,66) if s>0 else (-15,66,-10,66)),zu,2.8,5.0) for s in(-1,1)]
    for s in(-1,1):
        for x,y in((6,33),(14,33),(27,34)): tree("tree_small_02",(s*x,y,zu),5.5)
        for x in(3.4,8.8): inst(_lib("ding",lambda:join([lathe("dg",[(0,.5),(.45,.55),(.62,.8),(.66,1.1),(.58,1.25),(.68,1.3),(.66,1.36),(.5,1.36),(0,1.0)],BZ,32,lib=True)]+[lathe("dl",[(.09,0),(.12,.08),(.08,.3),(.12,.6),(0,.6)],BZ,12,lib=True)]*0+[tube("dl2",[(math.cos(a)*.42,math.sin(a)*.42,0),(math.cos(a)*.40,math.sin(a)*.40,.6)],.08,BZ,10,lib=True) for a in(.5,2.6,4.7)],"ding",True)),(s*x,30.5,zu),0,1.2)
        inst(sculpt("guard",h=1.7,mat=BZ),(s*5.5,-25.6,Z),0) if 0 else None
    w=mesh("lake",[(-400,-400,0),(400,-400,0),(400,170,0),(-400,170,0)],[(0,1,2,3)],water("lake",.16,(.035,.065,.060),.35),c="water"); mesh("bed",[(-400,-400,-2.6),(400,-400,-2.6),(400,300,-2.6),(-400,300,-2.6)],[(0,1,2,3)],flat("bed",(.05,.075,.05),.9)); hills()
