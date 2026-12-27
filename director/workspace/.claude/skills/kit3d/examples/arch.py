"""Facades of the Western mansions; Yuanyingguan (plate 14, Ohlmer 1873); Haiyantang (plate 10)."""
exec(open("/tmp/y/bl/dsf.py").read())
import yk, contextlib
REC=[]
_l0=yk.link
def _link(o,c=None):
    r=_l0(o,c)
    for x in REC: x.append(o)
    return r
yk.link=_link; link=_link
@contextlib.contextmanager
def at(mat):
    L=[]; REC.append(L)
    try: yield
    finally:
        REC.pop()
        for o in L:
            try: o.matrix_basis=mat@o.matrix_basis
            except ReferenceError: pass
def T(x,y,z,az=0): return M.Translation((x,y,z))@M.Rotation(math.radians(az),4,"Z")
CORN=[(-.3,-.62),(.05,-.62),(.05,-.52),(.10,-.50),(.10,-.36),(.14,-.33),(.20,-.25),(.30,-.20),(.44,-.17),(.44,-.08),(.50,-.05),(.55,0),(.55,.05),(-.3,.05)]
DADO=[(-.05,0),(.16,0),(.16,.30),(.12,.34),(.09,.42),(.05,.46),(-.05,.46)]
def lattice(w,h,arch=False):
    """Timber window: leaves with the glazing bars of the plate."""
    L=[]; n=4; m=max(3,round(h/.32)); L.append(box("lf",-w/2,w/2,.0,.03,0,h,DK,0,lib=True))
    for x in(-w/2+.05,0,w/2-.05): L.append(box("lb",x-.045,x+.045,-.05,.02,0,h,WO,.006,lib=True))
    for i in range(1,n):
        if i*2!=n: x=-w/2+w*i/n; L.append(box("lb",x-.016,x+.016,-.03,.02,.5,h,WO,.004,lib=True))
    for j in range(m+1): z=.5+(h-.5)*j/m; L.append(box("lb",-w/2,w/2,-.032,.02,z-.016,z+.016,WO,.004,lib=True))
    for s in(-1,1): L.append(box("lp",s*w/4-w*.17,s*w/4+w*.17,-.035,.02,.08,.42,GO,.02,lib=True))
    return join(L,"lat",True)
def opening(cx,y,z,w,h,kind="arch",deep=.42):
    """Frame, leaves and head of one window; the wall has the hole."""
    r=w/2 if kind=="arch" else 0; la=_lib(f"lat{w}{h}{kind}",lambda:lattice(w,h+(r if r else 0))); inst(la,(cx,y+deep,z))
    if r: P=[(cx-w/2,y,z)]+[(cx-r*math.cos(a*pi/14),y,z+h+r*math.sin(a*pi/14)) for a in range(15)]+[(cx+w/2,y,z)]
    else: P=[(cx-w/2,y,z),(cx-w/2,y,z+h),(cx+w/2,y,z+h),(cx+w/2,y,z)]
    fr=[(-.02,.0),(-.02,-.07),(.05,-.11),(.10,-.09),(.16,-.13),(.22,-.10),(.24,.0)]
    sweep("fr",[(-a,b) for a,b in fr][::-1],P,MA,up=(0,1,0),smooth=50); box("sill",cx-w/2-.3,cx+w/2+.3,y-.20,y+.05,z-.16,z,MA,.03)
    if kind=="arch":
        k=_lib(f"key{w}",lambda:sculpt("doorhead",w=w*1.95,mat=MA)); inst(k,(cx,y-.10,z+h+r*.35))
    elif kind=="ped":
        for s in(-1,1): sweep("pd",[(-.1,-.10),(.10,-.10),(.16,-.02),(.22,.02),(.22,.08),(-.1,.08)],[(cx-s*(w/2+.42),y,z+h+.30),(cx,y,z+h+.86)][::s],MA)
        inst(shell("ps",.26,MA,9,190),(cx,y-.08,z+h+.36)); 
    elif kind=="seg":
        c=[(cx+(w/2+.45)*t,y,z+h+.25+.75*math.sqrt(max(0,1-t*t))) for t in[-1+i/9 for i in range(19)]]; sweep("sg",[(-.1,-.12),(.12,-.12),(.18,-.03),(.26,.02),(.26,.09),(-.1,.09)],c,MA)
        inst(shell("ps2",.42,MA,11,190),(cx,y-.08,z+h+.34)); cl=_lib("cl"+str(w),lambda:cluster("cl",[(-.7,0,.0),(-.4,-.05,.25),(0,-.08,.45),(.4,-.05,.25),(.7,0,.0)],.15,MA,4,46,lib=True)); inst(cl,(cx,y-.04,z+h+.22))
    else: inst(_lib("cart",lambda:join([tf(volute("cq",.17,MA,-1,1.7,.045),(-.22,0,.12)),tf(volute("cq2",.17,MA,1,1.7,.045),(.22,0,.12)),tf(shell("cs",.24,MA,9,190),(0,-.05,.16))],"cart",True)),(cx,y-.08,z+h+.18))
def wall(x0,x1,y,z0,h,ops,mat=None,thick=.6,plinth=.0,corn=True,joints=False):
    ho=[]
    for cx,w,hh,k,sill in ops:
        a,b,c,d=cx-w/2,cx+w/2,z0+sill,z0+sill+hh; ho.append([(a,c)]+([(cx-w/2*math.cos(t*pi/14),d+w/2*math.sin(t*pi/14)) for t in range(15)] if k=="arch" else [(a,d),(b,d)])+[(b,c)])
    extr("wall",[(x0,z0),(x1,z0),(x1,z0+h),(x0,z0+h)],y,y+thick,mat or WL,.01,holes=ho); 
    for cx,w,hh,k,sill in ops: opening(cx,y,z0+sill,w,hh,k)
    if h>4 and corn:
        n=max(1,round((x1-x0)/.62)); q=(x1-x0)/n
        for i in range(n): inst(_lib("gz%d"%(i%3),lambda:join([box("gt",-.25,.25,-.03,.02,-.13,.13,(GB,GG,GY)[i%3],.03,lib=True),tf(flower("gf",.10,(GY,GY,GB)[i%3],8),(0,-.05,0))],"gz",True)),(x0+q*(i+.5),y-.01,z0+h-.36))
def pilaster(x,y,z0,h,w=.52,rust=False,orn=True):
    def mk():
        L=[box("pb",-w*.62,w*.62,-.30,.05,0,.34,MA,.025,lib=True),sweep("pbm",[(.0,.0),(.10,.0),(.12,.05),(.07,.09),(.05,.14),(.0,.16)],[(-w/2,.05,.34),(-w/2,-.18,.34),(w/2,-.18,.34),(w/2,.05,.34)][::1],MA,lib=True),box("ps",-w/2,w/2,-.18,.05,.34,h-.5,MA,.02,lib=True)]
        z1=h-.5; L.append(sweep("pc",[(.0,.0),(.05,.0),(.06,.04),(.02,.07),(.03,.26),(.10,.38),(.14,.44),(.14,.5),(.0,.5)],[(-w/2,.05,z1),(-w/2,-.18,z1),(w/2,-.18,z1),(w/2,.05,z1)],MA,lib=True))
        for s in(-1,1): L.append(tf(volute("pv",.13,MA,s,1.6,.035),(s*w*.42,-.27,z1+.33)))
        L.append(tf(leaf("pl",.40,.34,MA,.8,5),(0,-.22,z1+.02)))
        if rust:
            k=6
            for i in range(k): q=(z1-.34)/k; L.append(box("pr",-w/2-.07,w/2+.07,-.25,.05,.36+q*i+.04,.36+q*(i+.62),MA,.035,lib=True))
        elif orn:
            L.append(extr("pf",[(-w*.34,.6),(w*.34,.6),(w*.34,z1-.25),(-w*.34,z1-.25)],-.22,-.12,MA,.015,holes=[[(-w*.24,.7),(w*.24,.7),(w*.24,z1-.35),(-w*.24,z1-.35)]],lib=True)); L.append(cluster("pg",[(0,-.2,z1-.5),(0,-.22,z1-1.2),(0,-.2,z1-1.9)],.13,MA,6,34,lib=True,spread=.5)); L.append(tf(volute("pgv",.12,MA,1,1.6,.03),(.0,-.21,z1-2.0)))
        return join(L,"pil",True)
    inst(_lib(f"pil{w}{h:.2f}{rust}{orn}",mk),(x,y,z0))
def finial(): return _lib("finial",lambda:join([lathe("fi",[(0,0),(.16,0),(.16,.05),(.07,.10),(.06,.15),(.15,.26),(.19,.38),(.17,.48),(.09,.54),(.12,.58),(.08,.64),(.03,.74),(0,.76)],MA,28,flute=(14,.06,.2,.5),lib=True)],"finial",True))
def stoneball(): return _lib("artich",lambda:join([lathe("ab",[(0,0),(.13,0),(.13,.04),(.05,.08),(.05,.13),(.13,.2),(0,.22)],MA,24,lib=True)]+[tf(leaf("al",.22-.02*k,.13,MA,.35,3),(math.cos(a+k*.4)*(.10-.02*k),math.sin(a+k*.4)*(.10-.02*k),.16+.07*k),(0,0,a+k*.4+pi/2)) for k in range(4) for a in[i*pi/4 for i in range(8)]],"artich",True))
def roofset(name,x0,x1,y0,y1,z,ridge,h,mt,mr,lift=.0,crest=None): hip_roof(name,x0,x1,y0,y1,z,ridge,h,mt,rm=mr,mu=mt,lift=lift,sag=.10)
def soffit(x0,x1,y0,y1,z,mat=None): box("soff",x0,x1,y0,y1,z-.10,z-.02,mat or WO,.02)
def vineleaf():
    """Five-lobed vine leaf with raised veins, root at the origin, tip up Z, face to -Y."""
    n=72; R_=10; v=[];f=[]; lob=[0,62,-62,122,-122]; LL=[1.,.86,.86,.62,.62]
    for j in range(R_+1):
        q=j/R_
        for i in range(n):
            t=360*i/n-180; rr=max(l*math.exp(-((t-c)/33)**2) for c,l in zip(lob,LL)); rr=max(rr,.58)*(1+.055*math.sin(math.radians(t*17)))*(.42 if abs(t)>168 else 1); vein=max(math.exp(-((t-c)/(3.2+5*(1-q)))**2) for c in lob); r=rr*q; a=math.radians(t)
            v.append((r*math.sin(a),-(.055*vein*(1-q**3)+.10*math.sin(q*pi*.8)-.20*q*q*(.6+.4*abs(math.sin(a)))*(1 if j else 0))+.015*math.sin(t*.35)*q,r*math.cos(a)+.30))
    for j in range(R_): f+=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for i in range(n)]
    o=mesh("vlf",v,f,MA,80,lib=True); s=o.modifiers.new("s","SOLIDIFY"); s.thickness=.05; s.offset=1; return join([o,tube("stk",[(0,.02,0),(0,-.03,.15),(0,-.04,.32)],.035,MA,8,lib=True)],"vineleaf",True)
def grapes():
    rd=random.Random(8); L=[]
    for k in range(7):
        m=max(1,round((1,3,6,7,6,4,2)[k])); r=(.05,.10,.15,.165,.14,.10,.05)[k]
        for i in range(m): a=2*pi*i/m+k*.7; L.append(ball("gr",.062*rd.uniform(.92,1.08),MA,(r*math.cos(a),r*math.sin(a)*.75-.05,-.085*k),n=14))
    return join(L,"grapes",True)
def vinecol(h=5.05):
    def mk():
        rd=random.Random(12); sh=.285; L=[lathe("vc",[(0,0),(.46,0),(.46,.12),(.42,.15),(.44,.22),(.40,.29),(.33,.33),(.35,.39),(.31,.44),(sh,.47),(sh,.9),(sh*.99,2.4),(sh*.93,h-.92),(sh*1.1,h-.90),(sh*1.12,h-.84),(sh*.95,h-.80),(sh*.95,h-.55),(sh*1.25,h-.22),(sh*1.45,h-.16),(0,h-.16)],MA,48,lib=True),box("vb",-.48,.48,-.48,.48,-.25,.0,MA,.02,lib=True),box("vab",-.47,.47,-.47,.47,h-.16,h,MA,.03,lib=True)]
        for k in range(4):              # stems winding up
            tw=1 if k%2 else -1; P=[]; n=70
            for i in range(n+1): q=i/n; z=.5+(h-1.45)*q; a=k*pi/2+tw*q*2*pi*1.15+.25*math.sin(q*19+k); r=sh*1.04+.012*math.sin(q*40+k); P.append((r*math.cos(a),r*math.sin(a),z))
            L.append(tube("vs",P,[.030-.010*i/n for i in range(n+1)],MA,8,lib=True))
        lf,gr=vineleaf(),grapes(); pts=[]
        for i in range(210):                      # leaves spread evenly, each turned its own way
            z=.56+(h-1.62)*((i+.5)/210); a=i*2.39996+rd.uniform(-.12,.12); s=rd.uniform(.135,.205); r=sh+rd.uniform(.012,.050); m=M.Translation((r*math.cos(a),r*math.sin(a),z))@M.Rotation(a+pi/2,4,"Z")@M.Rotation(rd.uniform(-1.3,1.3),4,"Y")@M.Rotation(rd.uniform(-.16,.34),4,"X")@M.Scale(s,4); o=lf.copy(); o.data=lf.data.copy(); o.data.transform(m); hidden(o); L.append(o)
        for i in range(30): z=.95+(h-2.0)*((i+.5)/30); a=i*2.39996*1.7+1; r=sh+.055; s=rd.uniform(.60,.80); m=M.Translation((r*math.cos(a),r*math.sin(a),z))@M.Rotation(a+pi/2,4,"Z")@M.Rotation(rd.uniform(-.3,.3),4,"Y")@M.Scale(s,4); o=gr.copy(); o.data=gr.data.copy(); o.data.transform(m); hidden(o); L.append(o)
        ac=leaf("acv",.62,.34,MA,.9,6)
        for k in range(8): a=k*pi/4; L.append(tfr(ac,(0,0,a+pi/2),(0,-sh*.93,h-.80)))
        for k in range(4):
            a=k*pi/2+pi/4
            for s in(-1,1): o=volute("vcv",.17,MA,s,1.9,.036); L.append(tfr(o,(0,0,a+pi/2),(s*.08,-.50,h-.33)))
        return join(L,"vinecol",True)
    return _lib("vinecol",mk)
# ------------------------------------------------------------ Yuanyingguan
def yuanying(Y=20.,Z=4.4):
    CUR[0]="yyg"; box("fl",-17,17,Y-7.2,Y+10,Z-.5,Z+.25,MD,.03); Z+=.25
    H=5.8; c=sculpt("portal",h=10.9,mat=MA,tex=lambda im:marble("m_portal",(.60,.55,.465),.9,img=im,rel=.03)); print("portal w",c["size"]); cutout(c,lambda v:(1.98<abs(v[0]))&(abs(v[0])<3.22)&(v[2]>.30)&(v[2]<4.86)&(v[1]<c["size"][1]*.5-.25)); inst(c,(0,Y-.55,Z)); wd=c["size"][0]/2
    for s in(-1,1): wall(*sorted((s*wd*.80,s*9.2)),Y,Z,H-.5,[(s*5.9,1.35,2.5,"arch",.35)]); pilaster(s*7.9,Y,Z,H-.6,.56)
    for s in(-1,1): inst(vinecol(),(s*PX,Y-1.15,Z+.02),s*.4)
    if os.path.exists("/tmp/y/glb/rose.glb"): inst(sculpt("rose",h=4.75,mat=MA,tex=lambda im:marble("m_rose",(.60,.55,.465),.9,img=im,rel=.03)),(0,Y-1.02,Z+6.35))
    box("ptback",-wd*.85,wd*.85,Y+.35,Y+.9,Z,Z+H,MA,.02)
    for s in(-1,1):
        # wings coming forward: inner side, front, outer side
        with at(T(s*9.2,Y,0,-90*s)): wall(*((0,6.4) if s>0 else (-6.4,0)),0,Z,H-.5,[(s*3.2,1.2,2.4,"arch",.35)]); pilaster(s*.9,0,Z,H-.6); pilaster(s*5.6,0,Z,H-.6)
        a,b=sorted((s*9.2,s*15.6)); wall(a,b,Y-6.4,Z,H-.5,[(s*12.4,1.45,2.7,"arch",.35)]); [pilaster(x,Y-6.4,Z,H-.6,.6) for x in(a+.5,a+1.35,b-1.35,b-.5)]
        with at(T(s*15.6,Y,0,90*s)): wall(*((-6.4,8) if s>0 else (-8,6.4)),0,Z,H-.5,[(s*q,1.3,2.5,"arch",.35) for q in(-3.2,3)])
        P=[(9.2,Y),(9.2,Y-6.4),(15.6,Y-6.4),(15.6,Y+8)]; P=[(s*x,y,Z+H) for x,y in P]; sweep("corn",CORN,P[::1] if s>0 else P[::-1],MA,smooth=30)
        sweep("dado",DADO,([(s*x,y,Z) for x,y in((9.2,Y),(9.2,Y-6.4),(15.6,Y-6.4),(15.6,Y+8))])[::1 if s>0 else -1],MA)
        q=[(s*wd*.80,Y,Z+H),(s*9.2,Y,Z+H)]; sweep("corn2",CORN,q if s>0 else q[::-1],MA)
        for x in(9.7,15.1): inst(finial(),(s*x,Y-6.1,Z+H+.05),0,1.35)
        for x in(4.9,8.3): inst(finial(),(s*x,Y+.3,Z+H+.05),0,1.2)
        roofset("wr",*sorted((s*8.9,s*15.9)),Y-6.7,Y+8.2,Z+H+.12,.01,2.1,GG,GY); inst(sculpt("guard",h=2.15,mat=MA),(s*4.75,Y-2.1,Z))
        # belvedere on the wing
        x=s*12.4; y=Y-3.4; z=Z+H+1.0; box("bl",x-1.6,x+1.6,y-1.6,y+1.6,z,z+2.55,MA,.03); sweep("blc",[(p*.62,q*.62) for p,q in CORN],[(x-1.6,y-1.6,z+2.6),(x+1.6,y-1.6,z+2.6),(x+1.6,y+1.6,z+2.6),(x-1.6,y+1.6,z+2.6)],MA,closed=True); rail([(x-2.1,y-2.1,z-.05),(x+2.1,y-2.1,z-.05),(x+2.1,y+2.1,z-.05),(x-2.1,y+2.1,z-.05)],MA,closed=True,h=.6,gap=.2,post=1.4,w=.09)
        for az in(0,90,180,270):
            with at(T(x,y,0,az)): inst(_lib("oculus",lambda:join([tfr(lathe("oc",[(.92,0),(.92,.10),(.84,.16),(.74,.12),(.68,.05),(.62,.06),(.60,-.08)],MA,48,lib=True),(pi/2,0,0)),tfr(lathe("og",[(.0,.0),(.62,.0),(.62,.01),(0,.01)],DK,32,lib=True),(pi/2,0,0)),tf(flower("ocf",.50,GO,12),(0,-.02,0))],"oculus",True)),(0,-1.6,z+1.45)); [pilaster(q,-1.62,z,2.2,.36,orn=False) for q in(-1.35,1.35)]
        roofset("br",x-2.15,x+2.15,y-2.15,y+2.15,z+2.7,.01,1.75,GY,GG,lift=.12); inst(stoneball(),(x,y,z+4.45),0,2.0)
    # hall roof in three steps
    y0,y1=Y-.1,Y+9; box("k1",-5.6,5.6,Y+1.6,y1-1.2,Z+H-.2,Z+H+2.0,MA,.03); box("k2",-4.3,4.3,Y+2.4,y1-2,Z+H+1.8,Z+H+3.6,WO,.03)
    S1=[Slope((-6.6,y0+.1,Z+H+.35),(6.6,y0+.1,Z+H+.35),(-5.4,Y+1.7,Z+H+1.35),(5.4,Y+1.7,Z+H+1.35),.10)]; tile_roof("s1",S1[0],GG); ridge_bar("sr",[(-5.5,Y+1.6,Z+H+1.35),(5.5,Y+1.6,Z+H+1.35)],GY,.12)
    for s in(-1,1): tile_roof("s1s",Slope(*[V(p) for p in(((6.6,y0+.1,Z+H+.35),(6.6,y1+.4,Z+H+.35),(5.4,Y+1.7,Z+H+1.35),(5.4,y1-1.2,Z+H+1.35)) if s>0 else ((-6.6,y1+.4,Z+H+.35),(-6.6,y0+.1,Z+H+.35),(-5.4,y1-1.2,Z+H+1.35),(-5.4,Y+1.7,Z+H+1.35)))],.10),GG)
    roofset("s2",-6.0,6.0,Y+.9,y1-.4,Z+H+1.75,3.2,2.1,GY,GG,lift=.22); soffit(-5.8,5.8,Y+1.1,y1-.6,Z+H+1.75)
    box("k3",-4.0,4.0,Y+2.7,y1-2.3,Z+H+2.9,Z+H+3.9,WO,.03); roofset("s3",-5.3,5.3,Y+1.5,y1-1.1,Z+H+3.75,2.3,3.1,GG,GY,lift=.42); soffit(-5.0,5.0,Y+1.8,y1-1.4,Z+H+3.75); zc=Z+H+6.85; yc=(Y+1.5+y1-1.1)/2
    box("rb",-1.25,1.25,yc-.45,yc+.45,zc-.2,zc+.55,GY,.06); sweep("rbm",[(0,0),(.14,0),(.18,.06),(.10,.12),(0,.12)],[(-1.25,yc-.45,zc+.5),(1.25,yc-.45,zc+.5),(1.25,yc+.45,zc+.5),(-1.25,yc+.45,zc+.5)],GG,closed=True); box("rb2",-.95,.95,yc-.32,yc+.32,zc+.6,zc+1.5,GG,.10); inst(shell("rs2",.62,GY,11,200),(0,yc-.34,zc+.68))
    # terrace: retaining wall, balustrade, curved flights of steps
    CUR[0]="terrace"; z=4.4; plan("ter",[(-24,5.0),(24,5.0),(24,44),(-24,44)],-.2,z,MD,.03); sweep("tnose",[(-.05,-.30),(.04,-.30),(.10,-.20),(.18,-.12),(.20,-.02),(.16,.03),(-.05,.03)],[(-24,5,z),(24,5,z)],MA); box("tp",-23,23,5.6,Y-7.2,z-.02,z+.02,PV2,0)
    for i in range(-11,12): 
        if i%2==0 and abs(i)>1: box("tpil",i*2-.35,i*2+.35,4.86,5.1,0,z-.3,MA,.03)
    rail([(-9.4,5.35,z),(9.4,5.35,z)],MA,_lib("fv",lambda:tf(finial(),s=.8)))
    for s in(-1,1):
        rail([(s*13.6,5.35,z),(s*23.8,5.35,z)][::s],MA,_lib("fv",None)); n=26; A=[]
        for i in range(n+1): t=i/n; a=t*1.15; A.append((V((s*(11.5+6.5*(1-math.cos(a))),4.9-6.6*math.sin(a),z*(1-t))),V((s*math.sin(a),-math.cos(a),0)).normalized()))
        for i in range(n):
            p,d=A[i]; q=A[i+1][0]; e=V((d.y,-d.x,0)); w=2.0; b=mesh("st",[],[]) if 0 else None; P=[p+e*w,p-e*w,q-A[i+1][1].cross(V((0,0,1)))*-1*w if 0 else q-e*w,q+e*w]; zz=p.z-z/n; v=[(u.x,u.y,-.1) for u in P]+[(u.x,u.y,zz) for u in P]; o=mesh("stair",v,[(0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)],MA,20); recalc(o); bevel(o,.02)
        for w in(-2.15,2.15): L=[p+V((d.y,-d.x,0))*w for p,d in A[::4]+[A[-1]]]; rail(L,MA,_lib("fv",None),post=1.6)
# ------------------------------------------------------------ Haiyantang, west front (viewer in the west looks along +Y; right hand = south)
ORDER_L=["ox","rabbit","snake","goat","rooster","pig"]; ORDER_R=["rat","tiger","dragon","horse","monkey","dog"]      # from the shell outwards: plate 10 and texts agree
def haiyan():
    CUR[0]="hyt"; F=27.; Z=5.; H=4.9
    box("base",-20.5,20.5,F-.5,F+13,-.3,Z,MD,.03)
    # centre: door with twin columns, attic with crest
    wall(-6,6,F-1.0,Z,H-.5,[(0,2.1,3.25,"flat",.0),(-3.95,1.35,2.85,"flat",.35),(3.95,1.35,2.85,"flat",.35)],thick=1.2)
    for s in(-1,1):
        for x in(1.75,2.55): co=_lib("dcol",lambda:lathe("dcol",[(0,0),(.34,0),(.34,.16),(.36,.2),(.34,.26),(.27,.30),(.29,.35),(.25,.40),(.25,1.5),(.235,3.3),(.215,3.62),(.25,3.66),(.25,3.72),(.22,3.76),(.23,3.95),(.30,4.15),(.36,4.25),(.36,4.38),(0,4.38)],MA,40,flute=(20,.045,.5,3.55),lib=True)); inst(co,(s*x,F-1.75,Z)); [inst(volute("cv2",.12,MA,q,1.6,.035),(s*x+q*.2,F-2.0,Z+4.12)) for q in(-1,1)]; inst(leaf("cl2",.36,.30,MA,.8,5),(s*x,F-1.98,Z+3.74))
        box("ent",*sorted((s*1.3,s*3.0)),F-2.2,F-.8,Z+4.38,Z+4.62,MA,.03); [pilaster(s*x,F-1.0,Z,H-.6,.46,rust=True) for x in(5.05,5.7)]
    PC=[(-6,F-1),(-3.0,F-1),(-3.0,F-2.2),(-1.3,F-2.2),(-1.3,F-1),(1.3,F-1),(1.3,F-2.2),(3.0,F-2.2),(3.0,F-1),(6,F-1)]
    sweep("c1",CORN,[(-20,F+12,Z+H),(-20,F-.6,Z+H),(-12.6,F-.6,Z+H),(-12.6,F,Z+H),(-6,F,Z+H)]+[(x,y,Z+H) for x,y in PC]+[(6,F,Z+H),(12.6,F,Z+H),(12.6,F-.6,Z+H),(20,F-.6,Z+H),(20,F+12,Z+H)],MA,smooth=30)
    sweep("d1",DADO,[(-20,F+12,Z),(-20,F-.6,Z),(-12.6,F-.6,Z),(-12.6,F,Z),(-6,F,Z),(-6,F-1,Z),(-1.4,F-1,Z)],MA); sweep("d2",DADO,[(1.4,F-1,Z),(6,F-1,Z),(6,F,Z),(12.6,F,Z),(12.6,F-.6,Z),(20,F-.6,Z),(20,F+12,Z)],MA)
    # attic
    za=Z+H+.05; att=[(-6,0),(6,0),(6,2.0),(2.3,2.0)]+[(x,z) for x,z in bez((2.3,2.05),(1.6,2.1),(1.5,2.9),(.0,3.35),10)]+[(-x,z) for x,z in bez((2.3,2.05),(1.6,2.1),(1.5,2.9),(.0,3.35),10)][::-1]+[(-6,2.0)]
    e=extr("attic",[(x,za+z) for x,z in att],F-.9,F-.2,MA,.02); top=[(6,2.0),(2.3,2.0)]+bez((2.3,2.05),(1.6,2.1),(1.5,2.9),(.0,3.35),10); top=top+[(-x,z) for x,z in top[::-1]]
    sweep("atc",[(-.1,-.16),(.06,-.16),(.12,-.08),(.22,-.03),(.26,.04),(.26,.10),(-.1,.10)],[(x,F-.9,za+z) for x,z in top[::-1]],MA)
    ro=sculpt("rose",h=2.1,mat=MA) if 0 else None; inst(shell("big",.95,MA,15,215),(0,F-1.05,za+1.15)); inst(ball("vz",.34,MA,(0,0,0),(1,.8,1.1)),(0,F-1.15,za+.8)); inst(shell("crest",.62,MA,11,200),(0,F-1.0,za+3.25)); inst(cluster("gar",[(-1.7,0,.15),(-1.1,-.06,.7),(-.75,-.05,1.3)],.17,MA,8,34,lib=True),(0,F-.95,za+.7)); inst(cluster("gar2",[(1.7,0,.15),(1.1,-.06,.7),(.75,-.05,1.3)],.17,MA,9,34,lib=True),(0,F-.95,za+.7))
    for s in(-1,1):
        x=s*4.0; e=extr("af",[(x-.75+a,za+.45+b) for a,b in((0,0),(1.5,0),(1.5,.85),(1.25,1.08),(.75,1.2),(.25,1.08),(0,.85))],F-1.0,F-.86,MA,.03,holes=[[(x-.6+a,za+.57+b) for a,b in((0,0),(1.2,0),(1.2,.68),(1.0,.86),(.6,.95),(.2,.86),(0,.68))]]); inst(relief(.55,.42),(x,F-.88,za+.98)); inst(shell("as",.34,MA,9,190),(x,F-1.0,za+1.95))
        for q in(2.45,5.6): inst(finial(),(s*q,F-.6,za+2.1),0,1.55); box("ap",s*q-.32,s*q+.32,F-1.05,F-.3,za,za+1.98,MA,.03)
        # flanks with arched windows, end pavilions with pediments
        a,b=sorted((s*6,s*12.6)); wall(a,b,F,Z,H-.5,[(s*7.55,1.35,2.75,"seg",.3),(s*10.75,1.35,2.75,"seg",.3)]); pilaster(s*9.15,F,Z,H-.6,.42)
        a,b=sorted((s*12.6,s*20)); wall(a,b,F-.6,Z,H-.5,[(s*14.9,1.3,2.75,"ped",.3),(s*17.7,1.3,2.75,"ped",.3)]); [pilaster(s*q,F-.6,Z,H-.6,.44,rust=True) for q in(12.95,13.6,19.0,19.65)]; pilaster(s*16.3,F-.6,Z,H-.6,.40)
        with at(T(s*20,F,0,90*s)): wall(*((-.6,12) if s>0 else (-12,.6)),0,Z,H-.5,[(s*q,1.3,2.75,"ped",.3) for q in(2.2,5.7,9.2)])
        roofset("pr",*sorted((s*12.2,s*20.5)),F-1.1,F+12.4,Z+H+.12,.01 if 0 else .8,2.7,GB,GY,lift=.0); inst(shell("pc",.75,GY,11,200),(s*16.35,F+5.4,Z+H+2.9)); [inst(finial(),(s*q,F-.4,Z+H+.1),0,1.3) for q in(12.7,20.0)]
        box("bal",*sorted((s*12.4,s*20.4)),F-2.6,F-.5,Z-.35,Z,MA,.03); rail([(s*12.6,F-.7,Z),(s*12.6,F-2.4,Z),(s*20.2,F-2.4,Z),(s*20.2,F-.7,Z)][::s],MA,finial()); [inst(_lib("gc",lambda:lathe("gc",[(0,0),(.36,0),(.36,.3),(.27,.4),(.25,.5),(.22,4.1),(.3,4.25),(.36,4.4),(.36,4.65),(0,4.65)],MA,32,lib=True)),(s*q,F-2.2,0)) for q in(12.8,15.2,17.6,20.0)]
        with at(T(0,0,-Z)): wall(*sorted((s*12.6,s*20)),F-.55,Z,4.6,[(s*14.0,1.5,2.6,"arch",.1),(s*16.4,1.5,2.6,"arch",.1),(s*18.8,1.5,2.6,"arch",.1)],mat=MD)
    tile_roof("fr",Slope((-12.4,F-.4,Z+H+.12),(12.4,F-.4,Z+H+.12),(-12.4,F+6,Z+H+2.35),(12.4,F+6,Z+H+2.35),.08),GB); ridge_bar("frr",[(-12.5,F+6,Z+H+2.35),(12.5,F+6,Z+H+2.35)],GY,.17)
    # landing before the door and its front wall with cartouche and twin fish
    CUR[0]="stairs"; YL=17.; box("land",-4.6,4.6,YL,F-.4,-.3,Z,MD,.03); box("lpav",-4.4,4.4,YL+.4,F-1.0,Z-.01,Z+.02,PV2,0); sweep("lc",[(-.05,-.3),(.06,-.3),(.12,-.2),(.22,-.10),(.24,-.02),(.18,.04),(-.05,.04)],[(-4.6,YL,Z),(4.6,YL,Z)],MA)
    cr=[(-2.6,0),(2.6,0)]+bez((2.6,.55),(1.9,.6),(1.7,1.25),(1.05,1.5),8)+bez((1.0,1.5),(.5,1.75),(-.5,1.75),(-1.0,1.5),10)+bez((-1.05,1.5),(-1.7,1.25),(-1.9,.6),(-2.6,.55),8); extr("par",[(x,Z+z) for x,z in cr],YL-.1,YL+.35,MA,.04); inst(shell("cf",.72,MA,13,210),(0,YL-.18,Z+.55))
    for s in(-1,1): vo=volute("pvv",.42,MA,s,2,.08); inst(vo,(s*2.25,YL-.15,Z+.52)); inst(sculpt("fish",w=1.9,mat=MA),(s*.95,YL+.05,Z+1.45),(0,s*.10,0) ,(1 if s<0 else -1,1,1))
    inst(sculpt("rose",w=2.3,mat=MA),(0,YL-.12,2.35)) if os.path.exists("/tmp/y/glb/rose.glb") else None
def zodiac(J,times=None):
    """V-shaped terraces with the twelve, stairs with running water above, pool with shell, rocks and bowl."""
    CUR[0]="zod"; Z=5.; YL=17.
    A,B=V((3.4,16.2,0)),V((9.6,3.2,0)); pos=[]
    for s in(-1,1):
        a,b=V((s*A.x,A.y,0)),V((s*B.x,B.y,0)); d=(b-a).normalized(); n=V((-d.y,d.x,0))*(1 if s<0 else -1); n=n if n.x*s<0 else -n; L=(b-a).length; az=math.atan2(d.y,d.x)            # n points into the pool
        wh=lambda t:Z*(1-t)+0.*t
        def slab(p0,p1,w0,w1,za,zb,mat,z0=-.3,name="sl"):
            q=[p0+n*w0,p1+n*w0,p1+n*w1,p0+n*w1]; v=[(u.x,u.y,z0) for u in q]+[(q[0].x,q[0].y,za),(q[1].x,q[1].y,zb),(q[2].x,q[2].y,zb),(q[3].x,q[3].y,za)]; o=recalc(mesh(name,v,[(0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)],mat,20)); bevel(o,.02); return o
        # wall under the stairs, stairs behind it in two flights
        w=3.2; N1=14; tl=.47; tr=.10; zl=2.55; e=b+d*1.2
        def prof(t): return Z-(Z-zl)*t/tl if t<tl else (zl if t<tl+tr else max(0,zl*(1-(t-tl-tr)/(1-tl-tr))))
        P=[a.lerp(e,i/40) for i in range(41)]; Q=[prof(i/40) for i in range(41)]
        def ribbon(w0,w1,mat,top=.02):
            v=[]; [v.extend([(*(p+n*w).xy,z) for w,z in((w0,-.3),(w0,q+top),(w1,q+top),(w1,-.3))]) for p,q in zip(P,Q)]; f=[(0,1,2,3),(160,163,162,161)]; [f.extend([(4*k+c,4*k+(c+1)%4,4*k+4+(c+1)%4,4*k+4+c) for c in range(4)]) for k in range(40)]; return recalc(mesh("sw",v,f,mat,20))
        ribbon(-.02,-.45,MA); ribbon(-w,-w-.42,MA)
        for w_,sg in((-.02,1),(-w-.42,-1)):
            C=[p+n*w_+V((0,0,q)) for p,q in zip(P,Q)]; sg2=1 if ((C[1]-C[0]).cross(V((0,0,1))).dot(n)*sg)>0 else -1; sweep("cope",[(-.05,-.34),(.02,-.34),(.05,-.28),(.05,-.20),(.12,-.12),(.15,-.03),(.11,.03),(-.05,.03)],C[::sg2],MA)
        for i in range(40): slab(P[i],P[i+1],-.45,-w,max(Q[i],Q[i+1])-.02 if abs(Q[i]-Q[i+1])<1e-6 else (Q[i]+Q[i+1])/2,(Q[i]+Q[i+1])/2 if abs(Q[i]-Q[i+1])>1e-6 else Q[i]-.02,MD,name="step");
        for off,sg in((-.22,1),(-w-.2,-1)):
            K=[0,.235,.47,.57,.785,1.0]; R_=[a.lerp(e,k)+n*off+V((0,0,prof(k)+.02)) for k in K]; rail(R_[::1 if s*sg>0 else -1],MA,None,h=.86,gap=.22,post=1.45)
            for k in range(17):                              # water stairs: little shells and jets on the rail
                t=(k+.5)/17; p=a.lerp(e,t)+n*off+V((0,0,prof(t)+.92)); inst(_lib("jb",lambda:lathe("jb",[(0,0),(.08,0),(.05,.05),(.05,.09),(.17,.17),(.20,.22),(.15,.21),(0,.14)],MA,24,flute=(12,.1,.1,.25),lib=True)),p); J.jet(p+V((0,0,.16)),(0,0,2.9),46,.0075,.03,end=p.z+.1)
        # plinth of the twelve
        pw=1.55; hp=1.35; slab(a+d*.2,b,pw,-.02,hp,hp,MA,name="plinth"); f0,f1=(a+d*.2+n*pw),(b+n*pw); f0.z=f1.z=0; mp=[(-.02,hp-.26),(.05,hp-.26),(.08,hp-.18),(.18,hp-.10),(.20,hp-.02),(.16,hp+.03),(-.02,hp+.03)]
        flip=(f1-f0).normalized().cross(V((0,0,1))).dot(n)>0; W=[f0,f1,b][::1]; W=W if flip else W[::-1]; W=[V((p.x,p.y,0)) for p in W]; sweep("plm",mp,W,MA); sweep("plb",[(-.02,-.3),(.16,-.3),(.16,.42),(.08,.50),(.05,.56),(-.02,.56)],W,MA)
        for k in range(6):
            t=(k+.55)/6; p=(a+d*.2).lerp(b,t); g=p+n*(pw*.50); g.z=hp; nm=(ORDER_L if s<0 else ORDER_R)[k]; pos.append((nm,g,n.copy(),s))
            m=p+n*(pw+.004); m.z=.93; az2=math.atan2(n.y,n.x)+pi/2; inst(_lib("zpan",lambda:join([extr("zp",octo(.86,.30,0,.10),-.05,.02,MA,.018,holes=[octo(.74,.20,0,.08)],lib=True),tf(relief(1.0,.55),(0,.01,0),s=.38),tf(flower("zf",.13,MA,8),(0,-.05,0))],"zpan",True)),m,az2); box_at("zpp",p+d*(L/12.4)+n*pw+V((0,0,.5)),(.13,.07,.62),MA,az)
    # pool
    zb=.42; lp=[(-9.2,2.6)]+[(-9.2+18.4*i/28,2.6-3.1*math.sin(pi*i/28)) for i in range(1,28)]+[(9.2,2.6)]; inn=[(9.2-1.35,3.6),(3.4-1.0,16.4),(-3.4+1.0,16.4),(-9.2+1.35,3.6)]; bd=lp+[(9.8,3.0),(3.6,17),(-3.6,17),(-9.8,3.0)]
    f=recalc(mesh("water",[(x,y,zb) for x,y in bd],[tuple(range(len(bd)))],water("hw",.34,rings=[(0,6.0,3.6,.10)]),c="water")); mesh("pf",[(x,y,-.5) for x,y in bd],[tuple(range(len(bd)))],flat("pf3",(.10,.15,.12),.7,0,.4,8))
    rm=[(-9.8,3.3,0)]+[(x,y,0) for x,y in lp[1:-1]]+[(9.8,3.3,0)]; sweep("rim",[(-.02,-.4),(-.02,.44),(-.08,.50),(-.08,.58),(.0,.62),(.42,.62),(.50,.56),(.50,.50),(.40,.44),(.36,.36),(.36,.16),(.46,.08),(.52,.03),(.52,-.05)],rm,MA,smooth=50)
    for s in(-1,1):
        for x,y,sc in((2.7,-.18,1.7),(6.0,.95,1.7)): inst(sculpt("fish",w=2.3,mat=MA),(s*x,y+.05,.62),(0,0,s*(.10 if x<4 else .42)),(s*1.,1,1))
        for x in(1.1,4.4): vo=volute("rv2",.33,MA,s,1.9,.07); inst(vo,(s*x,(-.42 if x<2 else .30),.80),(0,0,s*(.05 if x<2 else .25)),(1.25,2,1))
    # shell on its rocks, bowl with the tall jet
    sh=sculpt("shell",w=4.3,mat=MW); inst(sh,(0,14.9,1.35)); box("shp",-.9,.9,14.6,16.8,-.2,1.6,MD,.05)
    for i in range(120): a=R.uniform(-1,1); y=R.uniform(0,1); inst(rocks()[i%3],(a*(3.9-.2*y),12.2+3.6*y,.05+1.25*y*(1-abs(a)*.55)),(R.uniform(-.4,.4),R.uniform(-.4,.4),R.uniform(0,6)),R.uniform(.28,.58))
    bo=sculpt("bowl",h=2.7,mat=MW); inst(bo,(0,4.6,.05)); top=2.75; ps=[]
    J.jet((0,4.6,top),(0,0,8.6),900,.016,.022,end=top-.3); [J.jet((math.cos(a)*.25,4.6+math.sin(a)*.25,top-.1),(math.cos(a)*1.05,math.sin(a)*1.05,3.6),150,.0095,.03,end=1.6) for a in[i*pi/5 for i in range(10)]]
    r=bo["size"][0]/2*.97; zz=2.7*.60; curtain("bc",[(r*math.cos(a),4.6+r*math.sin(a),zz) for a in[-i*2*pi/60 for i in range(61)]],zz-zb,SH,.10,12,wob=.06,c="water"); [J.splash((r*1.06*math.cos(a),4.6+r*1.06*math.sin(a),zb+.02),.12,30,.7,.006) for a in[i*2*pi/30 for i in range(30)]]
    curtain("shc",[(x*.62,13.35-.35*(1-x*x),2.3) for x in[-1+i/8 for i in range(17)]],1.9,SH,.25,14,wob=.07,c="water"); J.jet((0,YL-.3,Z-.2),(0,-2.2,.6),420,.013,.03,end=2.4); [J.splash((R.uniform(-1.4,1.4),R.uniform(11.4,12.9),zb+.02),.2,50,.9,.007) for i in range(26)]
    return pos

def hyt_garden():
    CUR[0]="ground"; box("gr",-75,75,-60,80,-.14,-.06,GR,0); plan("court",[(-27,-26),(27,-26),(27,27),(-27,27)],-.10,.0,PV,.005); sweep("cw",[(-1.6,0),(-1.6,.02),(1.6,.02),(1.6,0)],[(0,-26,0),(0,-1.0,0)],PV2)
    for s in(-1,1): sweep("cp",[(-.2,0),(-.2,.025),(.2,.025),(.2,0)],[(s*1.85,-26,0),(s*1.85,-.9,0)],PB); inst(sculpt("urn",h=5.4,mat=MA),(s*13.2,-3.5,0)); [inst(rocks()[i%3],(s*(13.2+R.uniform(-2.2,2.2)),-3.5+R.uniform(-1.9,1.9),0),R.uniform(0,6),R.uniform(.25,.8)) for i in range(26)]; [plant(V((s*(13.2+R.uniform(-2,2)),-3.5+R.uniform(-1.7,1.7),0)),R.uniform(.4,.9)) for i in range(14)]
    for s in(-1,1):          # low galleries along both sides of the court
        with at(T(s*25,2,0,-90*s)): wall(-22,22,0,0,3.7,[(-19+q*4.2,1.7,2.5,"flat",.2) for q in range(10)],corn=False); sweep("gcn",[(p*.6,q*.6) for p,q in CORN],[(-22,0,3.9),(22,0,3.9)],MA); [pilaster(-21.2+q*4.2,0,0,3.6,.42,orn=False) for q in range(11)]; tile_roof("gr",Slope((-22.3,-.4,3.95),(22.3,-.4,3.95),(-22.3,3,5.5),(22.3,3,5.5),.08),GG); ridge_bar("grr",[(-22.3,3,5.5),(22.3,3,5.5)],GY,.13)
        for y in(-16,-11,-6): tiertree(s*20.5,y,1.5)
        for x,y,h in((17,9,9),(18.5,15,10),(16.6,20,8.5)): tree("tree_small_02",(s*x,y,0),h); CUR[0]="ground"; sweep("tk",[(-.1,0),(-.1,.25),(.1,.25),(.1,0)],[(s*x+1.2*math.cos(a*pi/12),y+1.2*math.sin(a*pi/12),0) for a in range(24)],MA,closed=True)
    for i in range(120):
        x=R.uniform(-75,75); y=R.uniform(-55,85)
        if abs(x)<31 and y<46: continue
        tree(R.choice(("pine_tree_01","fir_tree_01","tree_small_02","tree_small_02","island_tree_02")),(x,y,-.1),R.uniform(8,15))
def cutout(o,fn):
    import numpy as np
    m=o.data; w=np.empty(len(m.vertices)*3); m.vertices.foreach_get("co",w); w=w.reshape(-1,3); k=np.flatnonzero((1.98<abs(w[:,0]))&(abs(w[:,0])<3.22)&(w[:,2]>.30)&(w[:,2]<4.86)&(w[:,1]<o["size"][1]*.5-.25)); b=bmesh.new(); b.from_mesh(m); b.verts.ensure_lookup_table(); bmesh.ops.delete(b,geom=[b.verts[i] for i in k],context="VERTS"); b.to_mesh(m); b.free(); print("INFO2 cut",len(k))
def farhills(dist=900,h=150,span=(-75,75)):
    for j,(d,hh) in enumerate(((620,34),(1000,78),(1600,150),(2600,270))):
        v=[];n=420
        for i in range(n+1):
            g=span[0]+(span[1]-span[0])*i/n; q=math.radians(g); z=hh*(.42+.62*abs(noise.fractal(V((i*.013*(1+j*.2),j*7.3,0)),1,2.1,8)+.42)); x,y=d*math.sin(q),d*math.cos(q); v+=[(x,y,-15),(x,y,z*.45),(x,y,z)]
        m=N("far%d"%j); e=m.a("Emission"); c=((.070,.105,.075),(.105,.145,.150),(.185,.235,.270),(.30,.35,.40))[j]; w=(.42,.47,.52); s=m.a("SeparateXYZ"); m.l(m.pos(),s.inputs[0]); f=m.math("DIVIDE",s.outputs[2],hh*.75,clamp=True); tx=m.noise(.020/(1+j*.6),m.pos(),9,.68,.6); m.l(m.mix(m.math("SUBTRACT",1,f,clamp=True),m.mix(.75,c,m.ramp(tx,(.30,(.45,)*3),(.70,(1.5,)*3)),"MULTIPLY"),w),e.inputs[0]); m.l(e.outputs[0],m.o.inputs[0]); mesh("far",v,[(3*i+a_,3*i+3+a_,3*i+4+a_,3*i+1+a_) for i in range(n) for a_ in(0,1)],m.m,180,c="far")
def forest(n,x0,x1,y0,y1,keep,h=(9,16)):
    for i in range(n):
        x,y=R.uniform(x0,x1),R.uniform(y0,y1)
        if keep(x,y): tree(R.choice(("pine_tree_01","fir_tree_01","tree_small_02","tree_small_02","island_tree_02")),(x,y,-.1),R.uniform(*h))
def finish(blend):
    col("_lib").hide_render=True; bpy.context.view_layer.layer_collection.children["_lib"].exclude=True; bpy.ops.file.make_paths_absolute(); bpy.ops.wm.save_as_mainfile(filepath=blend,compress=False)
HEAD_YAW={}
PX=2.55
MOFF=dict(dragon=(.13,-.10),tiger=(.10,-.095),rooster=(.03,-.03),snake=(.10,-.075),rat=(.09,-.085),pig=(.10,-.075),dog=(.09,-.05),ox=(.10,-.105),rabbit=(.05,-.075),horse=(.09,-.075),goat=(.08,-.075),monkey=(.06,-.05))
YAW=dict(rat=0,ox=0,tiger=0,rabbit=0,dragon=0,snake=0,horse=0,goat=0,monkey=0,rooster=0,dog=0,pig=0); BYAW=dict(YAW); GROW=dict(rat=1.,ox=1.3,tiger=1.05,rabbit=1.0,dragon=1.2,snake=1.28,horse=1.12,goat=1.2,monkey=1.08,rooster=1.22,dog=1.25,pig=1.)
MOUTH={}
exec(open("/tmp/y/bl/yaw.py").read()) if os.path.exists("/tmp/y/bl/yaw.py") else None
def _import(name):
    b=set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f"/tmp/y/glb/{name}.glb"); O=[o for o in bpy.data.objects if o not in b]; bpy.context.view_layer.update(); o=[o for o in O if o.type=="MESH"][0]; m=o.data.copy(); m.transform(M.Rotation(pi,4,"Z")@o.matrix_world); [bpy.data.objects.remove(x) for x in O]; return m
def body(name):
    """Seated figure without its head: the modelled picture has a brown head on white stone, so colour tells them apart. Returns (stone body, head box)."""
    import numpy as np
    m=_import("body_"+name); n=len(m.vertices); co=np.empty(n*3,np.float32); m.vertices.foreach_get("co",co); co=co.reshape(-1,3); img=[x.image for x in m.materials[0].node_tree.nodes if x.type=="TEX_IMAGE" and any(l.to_socket.name=="Base Color" for l in x.outputs[0].links)] or [x.image for x in m.materials[0].node_tree.nodes if x.type=="TEX_IMAGE"]
    im=img[0]; w,h=im.size; px=np.empty(w*h*4,np.float32); im.pixels.foreach_get(px); px=px.reshape(h,w,4)[...,:3]; nl=len(m.loops); uv=np.empty(nl*2,np.float32); m.uv_layers[0].data.foreach_get("uv",uv); uv=uv.reshape(-1,2); vi=np.empty(nl,np.int32); m.loops.foreach_get("vertex_index",vi); lum=np.zeros(n); lum[vi]=px[np.clip((uv[:,1]*h).astype(int),0,h-1),np.clip((uv[:,0]*w).astype(int),0,w-1)].max(1)
    lo,hi=np.percentile(co,.02,0),np.percentile(co,99.98,0); s=1.5/(hi[2]-lo[2]); co=(co-[(lo[0]+hi[0])/2,(lo[1]+hi[1])/2,lo[2]])*s; dark=lum<.30
    m.vertices.foreach_set("co",co.astype(np.float32).ravel()); m.update(); nf=len(m.polygons); fn=np.empty(nf*3,np.float32); m.polygons.foreach_get("normal",fn); fn=fn.reshape(-1,3); fa=np.empty(nf,np.float32); m.polygons.foreach_get("area",fa); fc=np.empty(nf*3,np.float32); m.polygons.foreach_get("center",fc); fc=fc.reshape(-1,3)
    sel=(fn[:,2]<-.75)&(fc[:,2]<.45); d=(fn[sel]*fa[sel][:,None]).sum(0); d/=np.linalg.norm(d); q=V(d).rotation_difference(V((0,0,-1))); Rm=np.array(q.to_matrix()); co=co@Rm.T; co[:,2]-=np.percentile(co[:,2],.02); s=1.5/np.percentile(co[:,2],99.98); co=co*s          # the picture was taken from a little above: set the slab level
    cell=np.floor(co[dark&(co[:,2]>.6)]/.03).astype(int); S=set(map(tuple,cell)); best=[]
    while S:
        st=[S.pop()]; comp=[]
        while st:
            u=st.pop(); comp.append(u)
            for dx in(-1,0,1):
                for dy in(-1,0,1):
                    for dz in(-1,0,1):
                        w_=(u[0]+dx,u[1]+dy,u[2]+dz)
                        if w_ in S: S.remove(w_); st.append(w_)
        if len(comp)>len(best): best=comp
    comp=set(best); idx=np.array([t in comp for t in map(tuple,np.floor(co/.03).astype(int))])&dark&(co[:,2]>.6)
    c=np.median(co[idx],0); idx&=(np.hypot(co[:,0]-c[0],co[:,1]-c[1])<.40)&(co[:,2]>c[2]-.36); neck=np.percentile(co[idx][:,2],2); hd=(dark&(np.hypot(co[:,0]-c[0],co[:,1]-c[1])<.36)&(co[:,2]>neck)); hb=co[idx]; ax=hb[hb[:,2]<neck+.09]; base=np.r_[(np.percentile(ax[:,:2],5,0)+np.percentile(ax[:,:2],95,0))/2,neck]
    m.vertices.foreach_set("co",co.astype(np.float32).ravel()); m.update(); ne=len(m.edges); ed_=np.empty(ne*2,np.int32); m.edges.foreach_get("vertices",ed_); ed_=ed_.reshape(-1,2)
    # weld for the test of connection (the texture seams split the surface), then label the pieces
    _,wl=np.unique(np.round(co*2e4).astype(np.int64)@np.array([1,1<<20,1<<40]),return_inverse=True); ok=~hd; e2=ed_[ok[ed_[:,0]]&ok[ed_[:,1]]]; e2=wl[e2]; lab=np.arange(wl.max()+1)
    for _ in range(400):
        q_=lab.copy(); mn=np.minimum(lab[e2[:,0]],lab[e2[:,1]]); np.minimum.at(q_,e2[:,0],mn); np.minimum.at(q_,e2[:,1],mn); q_=q_[q_]; q_=q_[q_]
        if (q_==lab).all(): break
        lab=q_
    L_=lab[wl]; cnt=np.bincount(L_[ok],minlength=lab.max()+1); bad=ok&(cnt[L_]<3000)
    if name not in("monkey","rat"): bad|=ok&(co[:,2]>c[2])
    if name=="pig": bad|=ok&(np.hypot(co[:,0]-c[0],co[:,1]-c[1])<.46)&(co[:,2]>neck+.24)
    bm=bmesh.new(); bm.from_mesh(m); bm.verts.ensure_lookup_table(); bmesh.ops.delete(bm,geom=[bm.verts[i] for i in np.flatnonzero(hd|bad)],context="VERTS"); bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-5)
    bm.to_mesh(m); bm.free(); m.materials.clear(); m.materials.append(MA); m.shade_smooth(); o=bpy.data.objects.new("body_"+name,m); hidden(o); print("INFO2",name,"neck",base.round(2),"head h",round(float(hb[:,2].max()-neck),2),"faces",len(m.polygons)); return o,V(base),float(hb[:,2].max()-neck)
def figure(name):
    def mk():
        b,base,hh=body(name); H=max(.36,min(.50,hh))*1.12*GROW[name]; h=sculpt(name,h=H,tex=lambda im:bronze('bz_'+name,.5,.95,im),cut=[((0,0,-.19),(0,0,-1))] if name=='rabbit' else None); return b,h,base,H
    return _lib("fig_"+name,mk)
def BZH(): return _lib("BZH",lambda:bronze("bronze_head",.50,.52))
def put_figure(name,p,az,s=1.):
    b,h,base,H=figure(name); R_=M.Translation(p)@M.Rotation(az,4,"Z")@M.Scale(s,4); a=inst(b,(0,0,0)); a.matrix_basis=R_@M.Rotation(BYAW[name],4,"Z"); q=inst(h,(0,0,0)); o=M.Rotation(BYAW[name],4,"Z")@base; q.matrix_basis=R_@M.Translation(o+V((0,0,-.055)))@M.Rotation(YAW[name],4,"Z"); q.name="head_"+name; a.name="stone_"+name
    if name=='monkey': k=tube('neck',[(0,.01,-.10),(0,.012,.02),(0,.012,.12),(0,.0,.20)],[.098,.094,.090,.06],BZH(),28); k.matrix_basis=R_@M.Translation(o); k.data.shade_smooth()
    collar=tube("collar",[(.112*math.cos(t*pi/16),.105*math.sin(t*pi/16)+.004,.018*math.sin(t*pi/16)) for t in range(33)],.030,MA,12,flat=1.5); collar.matrix_basis=R_@M.Translation(o+V((0,0,-.030))); return a,q
def figures(pos):
    CUR[0]="zod"
    import numpy as np,json; out=[]
    for nm,g,n,s in pos:
        a,h=put_figure(nm,g,math.atan2(n.y,n.x)+pi/2); m=h.data; w=np.empty(len(m.vertices)*3); m.vertices.foreach_get("co",w); w=w.reshape(-1,3); X=np.array(h.matrix_basis); w=w@X[:3,:3].T+X[:3,3]; lo,hi=np.percentile(w,.5,0),np.percentile(w,99.5,0); up=w[w[:,2]>lo[2]+.35*(hi[2]-lo[2])]; c=V((*np.median(up[:,:2],0),(lo[2]+hi[2])/2))
        q=w[(w[:,2]>lo[2]+.22*(hi[2]-lo[2]))&(w[:,2]<lo[2]+.62*(hi[2]-lo[2]))]; d=q[:,:2]-np.array(c[:2]); r=np.hypot(*d.T); ok=(d@np.array(n[:2]))>r*.62; k=np.argsort(-r*ok)[:60]; tip=V(q[k].mean(0)); f=V((tip.x-c.x,tip.y-c.y,0)).normalized(); bk,dz=MOFF.get(nm,(.075,-.05)); mo=tip-f*bk+V((0,0,dz)); print("INFO2",nm,"muzzle",round((tip-c).length,2),"turned",round(math.degrees(f.angle(n))))
        out.append((nm,list(g),list(n),s,list(c),list(f),hi[2]-lo[2])); dr=(f+n*.6).normalized(); j=Jets("spout_"+nm,SP,sum(map(ord,nm))); e=j.jet(mo,tuple(dr*3.3+V((0,0,1.5))),420,.0125,.022,end=.44,on=-900); [j.splash(e+V((R.uniform(-.12,.12),R.uniform(-.12,.12),0)),.10,40,.9,.007,on=-899.2) for _ in range(5)]; j.build("water")
    json.dump(out,open("/tmp/y/pos.json","w"))
