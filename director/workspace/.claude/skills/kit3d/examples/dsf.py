"""Dashuifa and Yuanyingguan as in plates 15 and 14 of 1786. Viewer in the south looking north (+Y). Origin: middle of the great niche, court level z=0."""
import sys; sys.path.insert(0,"/tmp/y/bl")
from yk import *; from yk import _lib; from ym import *
import yk
R=random.Random(5)
def MATS():
    g=globals(); g["MA"]=marble("marble",(.60,.55,.465),.75); g["MD"]=marble("marble_d",(.47,.43,.36),.9,rough=.55); g["MW"]=marble("marble_w",(.50,.47,.40),.85,wet=.5); g["BZ"]=bronze("bronze",.55,.42); g["WL"]=flat("wallplaster",(.50,.355,.245),.82,0,.35,26,.12); g["GY"]=glaze("g_yellow",(.34,.17,.026),(.47,.26,.050)); g["GG"]=glaze("g_green",(.012,.10,.050),(.03,.17,.085)); g["GB"]=glaze("g_blue",(.008,.075,.125),(.018,.13,.19)); g["WO"]=flat("red wood",(.24,.045,.028),.34); g["GO"]=flat("gold",(.75,.47,.16),.28,1.,.2,60); g["PV"]=paving("paving",.95,.62,(.46,.43,.37)); g["PV2"]=paving("paving2",1.3,1.3,(.52,.49,.42)); g["PB"]=pebbles(); g["BR"]=paving("brick",.42,.11,(.36,.34,.31),.008); g["SO"]=flat("soil",(.09,.065,.04),.95,0,.8,30); g["RK"]=flat("taihu",(.19,.185,.16),.85,0,.9,9,.35); g["SP"]=spray_mat(); g["SH"]=sheet_mat(); g["LV"]=leaf_mat("cypress",(.022,.050,.014),(.045,.085,.022),.25); g["LV2"]=leaf_mat("boxwood",(.030,.075,.015),(.075,.13,.028),.35); g["BK"]=flat("bark",(.12,.085,.055),.9,0,.8,30); g["GR"]=flat("grass",(.055,.095,.025),.9,0,.6,60,.35); g["PL"]=flat("plaster",(.60,.55,.46),.8,0,.25,30); g["DK"]=flat("dark",(.015,.013,.012),.4)
SC={}
def texof(m):
    T=[x for x in m.materials[0].node_tree.nodes if x.type=="TEX_IMAGE"]; B=[x for x in T if any("Base" in l.to_socket.name or l.to_socket.name in("A","Color1") for l in x.outputs[0].links)]; return (B or T)[0].image
def sculpt(name,h=None,w=None,mat=None,rot=pi,up=0,cut=None,tex=None):
    """A modelled sculpture as library object: standing on z=0, centred, facing -Y."""
    k=(name,h,w,mat and mat.name,rot,up)
    if k in SC: return SC[k]
    if not os.path.exists(f"/tmp/y/glb/{name}.glb"):
        print("STEP MISSING",name); H=h or w*.6; o=lathe(name,[(0,0),(.25*H,0),(.25*H,.1*H),(.1*H,.2*H),(.3*H,.6*H),(.2*H,.9*H),(.28*H,H),(0,H)],mat,24,lib=True); o["size"]=[w or .6*H,.6*H,H]; SC[k]=o; return o
    b=set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f"/tmp/y/glb/{name}.glb"); O=[o for o in bpy.data.objects if o not in b]; ms=[o for o in O if o.type=="MESH"]; bpy.context.view_layer.update(); o=ms[0]; m=o.data.copy(); mat=tex(texof(m)) if tex else mat; m.transform(o.matrix_world); [bpy.data.objects.remove(x) for x in O]
    m.transform(M.Rotation(up,4,"X")@M.Rotation(rot,4,"Z")); m.materials.clear(); m.materials.append(mat); bm=bmesh.new(); bm.from_mesh(m); bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=2e-5)
    if cut: [bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],plane_co=c,plane_no=n,clear_outer=True) for c,n in cut]
    bm.to_mesh(m); bm.free(); import numpy as np; a=np.empty(len(m.vertices)*3); m.vertices.foreach_get("co",a); a=a.reshape(-1,3); lo,hi=np.percentile(a,.02,0),np.percentile(a,99.98,0); s=h/(hi[2]-lo[2]) if h else w/(hi[0]-lo[0]); m.transform(M.Scale(s,4)@M.Translation((-(lo[0]+hi[0])/2,-(lo[1]+hi[1])/2,-lo[2]))); m.shade_smooth(); m.update(); q=bpy.data.objects.new(name,m); hidden(q); SC[k]=q; q["size"]=[float(x*s) for x in hi-lo]; print(name,"size",[round(x,2) for x in q["size"]],len(m.polygons)); return q
def bbz(o): return max(v.co.z for v in o.data.vertices)
# ------------------------------------------------------------ the niche and its wings (plate 15)
ZN=1.9
def niche():
    CUR[0]="niche"; n=sculpt("niche",h=8.9,mat=MA,tex=lambda im:marble("m_niche",(.60,.55,.465),.9,img=im,rel=.03)); w=n["size"][0]; d=n["size"][1]; o=inst(n,(0,-.1,ZN)); print("niche w",w)
    box("back",-w*.40,w*.40,d*.25,d*.25+1.1,ZN,ZN+5.2,MD,.03)
    p=sculpt("pier",h=6.9,mat=MA,tex=lambda im:marble("m_pier",(.60,.55,.465),.9,img=im,rel=.03)); X=5.0
    for s in(-1,1): q=inst(p,(s*X,-.05,ZN),0,(s,1,1))
    prof=[(-.35,0),(.55,0),(.55,.10),(.50,.16),(.42,.22),(.42,.30),(.36,.34),(-.35,.34)]       # base course running below everything
    sweep("base",prof,[(-9.4,0,ZN-.34),(9.4,0,ZN-.34)],MA); 
    for s in(-1,1):                       # low concave links with shells between niche and piers
        x0,x1=s*2.15,s*3.95; a,b=min(x0,x1),max(x0,x1); po=[(a,0),(b,0),(b,1.25)]+[(b+(a-b)*t,1.25-.62*math.sin(pi*t)) for t in[i/14 for i in range(1,14)]]+[(a,1.25)]; e=extr("link",po,-.28,.42,MA,.03); e.location=(0,0,ZN)
        sw=[(b+(a-b)*t,-.02,ZN+1.25-.62*math.sin(pi*t)) for t in[i/18 for i in range(19)]]; sweep("lm",[(-.4,0),(.34,0),(.40,.05),(.40,.11),(.32,.16),(-.4,.16)],sw,MA)
        inst(shell("sh1",.62,MA,11,190),(s*3.05,-.34,ZN+.06)); v=sculpt("vase",h=1.55,mat=MA); inst(v,(s*3.05,.05,ZN+.80))
        # the great scroll buttress: an arch of stone with ribs, volute at both ends (ruin: 3.6 m long)
        c=[(s*x,ZN+z) for x,z in bez((6.15,2.05),(7.6,2.15),(8.9,1.2),(9.6,.12),22)]; low=[(s*x,ZN+z) for x,z in bez((6.35,1.35),(7.3,1.35),(8.3,.75),(8.9,.02),22)]
        po=c+low[::-1]; e=extr("butt",[(x,z) for x,z in po],-.30,.38,MA,.035); P=[(x,-.0,z) for x,z in c]
        for r,y,q in((.085,-.33,0),(.05,-.36,-.17)): tube("bm",[(x,y,z+q*.9) for x,z in c],r,MA,10)
        tube("bm2",[(x,-.33,z) for x,z in low],.06,MA,10); vo=volute("bvo",.42,MA,s,1.9,.075); inst(vo,(s*6.32,-.33,ZN+1.80),0,(1,2.2,1)); inst(vo,(s*9.42,-.33,ZN+.33),0,(.7,1.6,.7))
        for i in range(2,20,2):
            (x,z),(u,t)=c[i],low[i]; tube("rib",[(x*.98+u*.02,-.34,z*.96+t*.04-.05),((x+u)/2,-.40,(z+t)/2),(u,-.34,t+.05)],[.03,.055,.03],MA,8)
        inst(shell("sh2",.95,MA,13,235),(s*6.75,-.30,ZN+.18),(0,s*.42,0)); 
    # seven falling basins and the lion's head in the recess
    l=sculpt("lionmask",h=.95,mat=MA); yb=.10; inst(l,(0,yb-.18,ZN+4.15)); pr=[]
    for i in range(7):
        r=.26+.105*i; z=ZN+3.75-.50*i; yk.CUR[0]="niche"; bas=lathe("basin",[(.05,-.16),(r*.45,-.15),(r*.8,-.07),(r*.98,-.01),(r,.03),(r*.93,.03),(r*.86,-.02),(.02,-.03)],MW,40,flute=(26,.10,-.14,0.0)); bas.location=(0,yb,z); pr.append((r,z))
    return pr
def cascade(pr):
    CUR[0]="water"; yb=.10; r0,z0=pr[0]; curtain("c0",[(x*.10,yb-.42-.02*(1-x*x),ZN+4.42) for x in(-1,-.5,0,.5,1)],.68,SH,.10,seed=9)
    for i,(r,z) in enumerate(pr):
        h=.50-.03 if i<6 else z-1.28; a=[math.radians(180+q*180/26) for q in range(27)]; curtain(f"c{i}",[(r*math.cos(t),yb+r*math.sin(t),z+.03) for t in a],h,SH,.05,10,seed=i,wob=.03)
# ------------------------------------------------------------ steps, pool, deer hunt
POOL=None
def pool():
    global POOL; CUR[0]="pool"
    half=[(0,-9.1),(1.4,-9.2),(2.7,-9.75),(3.9,-10.35),(5.2,-10.3),(6.3,-9.5),(7.2,-8.2),(7.5,-6.6),(7.0,-5.1),(5.6,-4.2),(3.6,-3.75),(1.6,-3.55),(0,-3.5)]
    pts=spline(half+[(-x,y) for x,y in half[-2:0:-1]],6,True); POOL=pts; f=mesh("water",[(x,y,.52) for x,y in pts],[tuple(range(len(pts)))],water("poolwater",.32,rings=[(0,-6.4,3.2,.10)]),c="water"); f=recalc(f)
    if f.data.polygons[0].normal.z<0: f.data.flip_normals()
    b=mesh("floor",[(x,y,-.35) for x,y in pts],[tuple(range(len(pts)))],flat("poolfloor",(.10,.15,.12),.7,0,.4,8)); 
    P=[(x,y,0) for x,y in pts]; sweep("rim",[(-.02,-.4),(-.02,.56),(-.08,.62),(-.08,.70),(.0,.74),(.34,.74),(.42,.70),(.42,.64),(.34,.60),(.30,.52),(.30,.22),(.38,.14),(.44,.10),(.44,-.05)],P,MA,closed=True,smooth=50)
    seg=[p for p in P if p[1]<-4.3]; L=[V(p) for p in P]; acc=0; n=0
    for a,b in zip(L,L[1:]+L[:1]):                       # carved panels round the rim, as fence-like blocks in the plate
        acc+=(b-a).length
        if acc>.62 and a.y<-4.5: acc=0; d=(b-a).normalized(); o=d.cross(V((0,0,1))); az=math.atan2(o.y,o.x)+pi/2; inst(_lib("rp",lambda:join([box("rp1",-.20,.20,-.05,.02,-.13,.13,MA,.02,lib=True),tf(flower("F8",.10,MA,8),(0,-.055,0))],"rp",True)),a+o*.33+V((0,0,.37)),az)
    # terraces between pool and niche (ruin: four courses of steps)
    for i,(y0,z0,hw) in enumerate(((-3.35,.98,9.6),(-2.5,1.36,9.3),(-1.55,1.70,9.0))):
        po=[(-hw,y0+.8),(-hw*.72,y0+.35),(-hw*.42,y0),(hw*.42,y0),(hw*.72,y0+.35),(hw,y0+.8),(hw,1.4),(-hw,1.4)]; plan(f"step{i}",po,-.3 if i==0 else z0-.6,z0,MD,.03); sweep("nose",[(-.05,-.14),(.0,-.14),(.05,-.10),(.10,-.04),(.10,.0),(.06,.03),(-.05,.03)],[(x,y,z0) for x,y in po[:6]],MA)
    plan("ntop",[(-9.6,-.75),(9.6,-.75),(9.6,3.2),(-9.6,3.2)],.6,ZN-.34,MD,.03)
    sp=[]
    for s in(-1,1):                                       # shell bowls on the steps with jets, vases with plants
        for x,y,z in((1.55,-2.0,1.70),(3.6,-2.9,1.36)):
            o=inst(_lib("bw",lambda:lathe("bw",[(.0,0),(.30,0),(.30,.05),(.16,.10),(.13,.24),(.22,.30),(.46,.40),(.56,.50),(.58,.56),(.52,.56),(.44,.48),(.0,.40)],MA,48,flute=(18,.08,.30,.5),lib=True)),(s*x,y,z)); sp.append(V((s*x,y,z+.5)))
        for x,y,z in((5.4,-2.5,1.36),(7.3,-1.7,1.36)): inst(sculpt("vase",h=.95,mat=MA),(s*x,y,z)); plant(V((s*x,y,z+.92)),.42)
    return sp
def tf(o,loc=(0,0,0),rot=(0,0,0),s=1):
    from mathutils import Euler
    q=o.copy(); q.data=o.data.copy(); q.data.transform(M.LocRotScale(V(loc),Euler(rot),V((s,)*3))); hidden(q); return q
def hunt(J,on=-999):
    CUR[0]="hunt"; st=sculpt("stag",h=2.35,mat=BZ); c=V((0,-6.4,.62)); rock=(lambda p,s,r:inst(rocks()[r%3],p,r*1.7,s)); inst(st,c+V((0,0,.26)),.30)
    for i in range(9): a=i*.7; rock((math.cos(a)*.75,-6.4+math.sin(a)*.6,.40),.34+.1*R.random(),i)
    H=[sculpt("hound",w=1.75,mat=BZ),sculpt("hound2",w=1.65,mat=BZ)]; tgt=c+V((0,0,1.9)); D=[(1.9,-7.9,.0),(3.1,-8.7,.3),(3.4,-7.0,-.15),(4.7,-7.9,.1),(4.6,-6.0,-.3)]
    for s in(-1,1):
        for i,(x,y,t) in enumerate(D):
            h=H[(i+(s>0))%2]; face=1 if h is H[0] else -1          # hound runs to +x in its picture, hound2 to -x
            p=V((s*x,y,.70+.1*(i%2))); d=(c-p); az=math.atan2(d.y,d.x)+(0 if face>0 else pi)+t*.4; o=inst(h,p,(0,-.12*face,az),1); mu=p+V((math.cos(math.atan2(d.y,d.x)),math.sin(math.atan2(d.y,d.x)),0))*.80+V((0,0,.86))
            for k in range(3): a=k*2.1+i; inst(rocks()[(k+i)%3],p+V((math.cos(a)*.3,math.sin(a)*.22,-.28)),a,.26)
            e=tgt+V((R.uniform(-.2,.2),R.uniform(-.2,.2),R.uniform(-.7,.1))); T=.62+.06*x*.6; v=(e-mu)/T+V((0,0,.5*9.81*T)); v.z=(e.z-mu.z)/T+.5*9.81*T; J.jet(mu,v,330,.0105,.020,end=e.z-.35,on=on+.12*i)
    for a in range(6): t=a*pi/3+.3; J.jet(c+V((0,.0,1.95)),V((math.cos(t)*.9,math.sin(t)*.9,5.2+.4*(a%2))),230,.0095,.03,end=.52,on=on)
    for k in range(30): t=R.uniform(0,6.28); r=R.uniform(.5,1.7); J.splash((math.cos(t)*r,-6.4+math.sin(t)*r,.54),.16,46,.9,.007,on=on+.5)
def rocks():
    def mk():
        o=[]
        for s in range(3):
            b=bmesh.new(); bmesh.ops.create_icosphere(b,subdivisions=5,radius=1)
            for v in b.verts: p=v.co.copy(); q=noise.fractal(p*1.1+V((s*9,0,0)),.9,2.1,6); w=noise.voronoi(p*1.5+V((s*5,1,0)))[0]; v.co=p*(.78+.34*q-.30*max(0,.35-w[0])*2)*(1 if p.z>0 else .7); v.co.z*=1.25
            m=bpy.data.meshes.new("rk"); b.to_mesh(m); b.free(); m.materials.append(RK); m.shade_smooth(); o.append(hidden(bpy.data.objects.new("rk",m)))
        return o
    return _lib("rocks",mk)
def plant(p,s=.5,c="plants"): n=R.choice(("shrub_02","shrub_03","shrub_04","shrub_01")); [inst(o,p,R.uniform(0,6),s/max(.2,max(o.dimensions)),c) for o in load_ph(n)[:1]]
# ------------------------------------------------------------ water towers of thirteen storeys
def tower(X,Y,J,on=-999):
    CUR[0]="tower"; ref="towerlib"
    def mk():
        yk.CUR[0]="_lib"; L=[]; a=L.append; hw=1.42
        a(lathe("tb",[(0,-.3),(1.75,-.3),(1.75,.45),(1.66,.55),(1.55,.60),(1.55,.95),(1.62,1.02),(1.70,1.10),(1.70,1.20),(1.50,1.30),(hw,1.36),(hw,3.05),(1.50,3.12),(1.60,3.2),(1.74,3.30),(1.74,3.42),(1.60,3.50),(1.2,3.55),(0,3.55)],MA,sq=4,smooth=30,lib=True))
        for i in range(4):
            r=(0,0,i*pi/2); t=lambda o:a(tfr(o,r)); t(extr("fr",[(-1.15,1.52),(1.15,1.52),(1.15,2.9),(-1.15,2.9)],-hw-.05,-hw+.05,MA,.03,holes=[octo(1.02,.56,2.21,.16)],lib=True)); L.append(tfr(relief(1.0,.55),r,(0,-hw-.0,2.21)))
            for s in(-1,1): t(tfr(leaf("ac",.75,.5,MA,.8,5),(0,0,0),(s*.95,-1.5,3.5))); t(tfr(volute("cv",.26,MA,s,1.6,.06),(0,0,0),(s*.62,-1.52,3.74)))
            t(tfr(shell("ts",.42,MA,9,180),(0,0,0),(0,-1.52,3.55)))
        n=12; z=3.55; w=1.16
        for k in range(n):
            h=.76-.012*k; w1=w-.058; pr=[(w,0),(w,.05),(w-.035,.09),(w-.05,.10),(w1-.03,h-.14),(w1+.03,h-.12),(w1+.10,h-.07),(w1+.13,h-.03),(w1+.13,h),(w1,h+.01),(0,h+.01)]
            o=lathe("st",[(0,0)]+pr,MA,sq=4,smooth=30,lib=True); o.data.transform(M.Translation((0,0,z))); a(o)
            for i in range(4):
                m=(w+w1)/2-.04; o=extr("sf",octo(m*.80,h*.33,0,.07),-.022,.022,MA,.01,holes=[octo(m*.70,h*.25,0,.05)],lib=True); a(tfr(o,(math.atan2(.058,h*.8)*-1*0,0,i*pi/2),(0,-m-.005,z+h*.45),pre=True)); q=fret(m*.68,h*.24); a(tfr(q,(0,0,i*pi/2),(0,-m+.005,z+h*.45),pre=True))
            z+=h; w=w1-.0
            if k==n-1: a(tf(lathe("tp",[(w,0),(w*.7,.12),(.18,.2),(.14,.36),(.26,.5),(.33,.62),(.30,.70),(0,.66)],MA,32,lib=True),(0,0,z)))
        L.append(None); L.pop(); o=join(L,"towerlib",True); o["top"]=z+.7; return o
    t=_lib(ref,mk); CUR[0]="tower"; inst(t,(X,Y,0)); top=t["top"]
    n=16; pts=[]
    for i in range(n*6): a=2*pi*i/(n*6); r=4.75+.28*math.cos(8*a); pts.append((X+r*math.cos(a),Y+r*math.sin(a)))
    w=recalc(mesh("tw",[(x,y,.46) for x,y in pts],[tuple(range(len(pts)))],water("towerwater",.4,scale=1.3),c="water")); mesh("tf",[(x,y,-.3) for x,y in pts],[tuple(range(len(pts)))],flat("pf2",(.10,.15,.12),.7)); sweep("trim",[(-.02,-.4),(-.02,.50),(-.07,.56),(-.07,.64),(.0,.68),(.32,.68),(.40,.62),(.36,.54),(.28,.48),(.28,.20),(.38,.10),(.42,.04),(.42,-.05)],[(x,y,0) for x,y in pts],MA,closed=True,smooth=50)
    noz=_lib("noz",lambda:join([box("nb",-.15,.15,-.15,.15,-.6,.34,MA,.02,lib=True)]+[lathe("nz",[(.0,.34),(.17,.34),(.17,.39),(.10,.43),(.08,.50),(.15,.58),(.17,.66),(.12,.72),(.05,.80),(.045,.98),(.0,.98)],BZ,20,lib=True)],"noz",True))
    for i in range(32): a=2*pi*(i+.5)/32; p=V((X+3.9*math.cos(a),Y+3.9*math.sin(a),.46)); inst(noz,p,a); hh=1.5; J.jet(p+V((0,0,.95)),V((R.uniform(-.04,.04),R.uniform(-.04,.04),math.sqrt(2*9.81*hh))),150,.0105,.012,end=.5,on=on+i*.03)
    for i in range(12): a=2*pi*(i+.5)/12; p=V((X+2.75*math.cos(a),Y+2.75*math.sin(a),.46)); inst(noz,p,a); J.jet(p+V((0,0,.95)),V((0,0,math.sqrt(2*9.81*3.3))),300,.0125,.013,end=.5,on=on+.4+i*.03)
    for i in range(16): a=2*pi*i/16; J.jet((X,Y,top),(math.cos(a)*(1.0+.3*(i%2)),math.sin(a)*(1.0+.3*(i%2)),4.6+.8*(i%2)),240,.011,.02,end=9,on=on+.2)
    CUR[0]="water"; z=3.55; w=1.16
    for k in range(12):
        h=.76-.012*k; z+=h; w-=.058; e=w+.14; curtain("tc",[(X+x,Y+y,z) for x,y in((-e,-e),(-e*.5,-e),(0,-e),(e*.5,-e),(e,-e),(e,-e*.5),(e,0),(e,e*.5),(e,e),(e*.5,e),(0,e),(-e*.5,e),(-e,e),(-e,.5*e),(-e,0),(-e,-.5*e),(-e,-e))],h-.03,SH,.07,6,seed=k,wob=.04)
def tfr(o,rot,loc=(0,0,0),pre=False):
    from mathutils import Euler
    q=o.copy(); q.data=o.data.copy(); q.modifiers.clear()
    if o.modifiers: q.data=evalmesh(o)
    m=Euler(rot).to_matrix().to_4x4(); q.data.transform(m@M.Translation(loc)); return hidden(q)
def octo(w,h,z,c): return [(-w+c,z-h),(w-c,z-h),(w,z-h+c),(w,z+h-c),(w-c,z+h),(-w+c,z+h),(-w,z+h-c),(-w,z-h+c)]
def fret(w,h):
    """Coin-pattern lattice of the storeys."""
    r=.075; L=[]; c=_lib("ring",lambda:tube("rg",[(r*math.cos(a*pi/8),0,r*math.sin(a*pi/8)) for a in range(17)],.013,MA,6,lib=True)); n=max(1,int(w/r)); m=max(1,int(h/r))
    for i in range(-n+1,n):
        for j in range(-m+1,m): L.append(inst(c,(i*r,0,j*r),0,1,"_lib"))
    return join(L or [inst(c,(0,0,0),0,1,"_lib")],"fret",True)
def relief(w,h):
    """Panel with waves, shell and foliage in relief."""
    def mk():
        L=[box("rp",-w,w,-.0,.05,-h,h,MD,0,lib=True)]; rd=random.Random(3); lf=leaf("rl",.34,.24,MA,.5,5); 
        for s in(-1,1):
            for k in range(3): L.append(tf(volute("rv",.20-.03*k,MA,s,1.5,.035),(s*(.28+.27*k),-.03,(.12,-.16,.14)[k])))
            for k in range(9): L.append(tf(lf,(s*rd.uniform(.12,.9),-.02,rd.uniform(-.42,.2)),(0,rd.uniform(-2,2),0),rd.uniform(.7,1.2)))
        L.append(tf(shell("rs",.30,MA,9,190),(0,-.05,-.12))); [L.append(tf(flower("F6r",.10,MA,6),(rd.uniform(-.9,.9),-.03,rd.uniform(-.42,.42)))) for i in range(10)]; return join(L,"relief",True)
    return _lib("relief%.2f"%w,mk)
# ------------------------------------------------------------ garden court
def court():
    CUR[0]="ground"; box("gr",-60,60,-46,14,-.12,-.02,GR,0); box("pave",-26,26,-27,4,-.06,.0,PV,0)
    def bed(x0,x1,y0,y1):
        P=[(x0,y0,0),(x1,y0,0),(x1,y1,0),(x0,y1,0)]; box("soil",x0,x1,y0,y1,-.05,.05,SO,0); sweep("kerb",[(-.06,-.02),(-.06,.12),(-.02,.15),(.08,.15),(.12,.12),(.12,-.02)],P,MA,closed=True); sweep("peb",[(.12,-.01),(.12,.012),(.62,.012),(.62,-.01)],P,PB,closed=True)
        for i in range(int((x1-x0)*(y1-y0)*.9)): p=V((R.uniform(x0+.4,x1-.4),R.uniform(y0+.4,y1-.4),.04)); plant(p,R.uniform(.35,.8))
        for i in range(int((x1-x0)*(y1-y0)*.30)): inst(R.choice(rocks()),(R.uniform(x0+.6,x1-.6),R.uniform(y0+.6,y1-.6),.05),R.uniform(0,6),R.uniform(.22,.62),"ground")
    for s in(-1,1): bed(*sorted((s*1.9,s*9.6)),-20.5,-14.2); bed(*sorted((s*9.6,s*13)),-9.4,-4)
    sweep("path",[(-1.2,.0),(-1.2,.015),(1.2,.015),(1.2,.0)],[(0,-27,0),(0,-10.6,0)],PV2)
    for s in(-1,1): sweep("pp",[(-.18,.0),(-.18,.02),(.18,.02),(.18,.0)],[(s*1.45,-27,0),(s*1.45,-11,0)],PB)
def dome(p,r,h,n=1500,c="topiary",full=False,mat=None):
    v=[];f=[];k=28;m=12
    for j in range(m+1):
        t=(-1 if full else 0)*pi/2+j/m*(pi/2)*(2 if full else 1)
        for i in range(k): a=2*pi*i/k; q=1+.05*noise.noise(V((math.cos(a)*2+p[0],math.sin(a)*2,t*2+p[2]))); v.append((r*math.cos(t)*math.cos(a)*q,r*math.cos(t)*math.sin(a)*q,h*math.sin(t)*q))
    for j in range(m): f+=[(j*k+i,j*k+(i+1)%k,(j+1)*k+(i+1)%k,(j+1)*k+i) for i in range(k)]
    f.append(tuple(range(k))[::-1]); o=mesh("dome",v,f,mat or LV,60,c); o.location=p; sp=_lib("sp"+(mat or LV).name,lambda:sprig(mat or LV,"sp",11,.075,.026)); return scatter_leaves("d",o,sp,n,1.15,R.randint(0,999))
def poletree(X,Y):
    CUR[0]="topiary"; tube("trunk",[(X,Y,0),(X+.02,Y,5),(X-.02,Y,10),(X,Y,16)],[.13,.10,.07,.035],BK,12)
    dome((X,Y,1.0),1.6,1.25,1300)
    for z,r in((3.9,.92),(5.7,.82),(7.4,.76),(9.1,.70),(10.8,.64),(12.4,.58),(13.9,.52)): dome((X,Y,z),r,r*.62,1500)
    dome((X,Y,15.7),.36,.55,1600,full=True)
def tiertree(X,Y,s=1.):
    CUR[0]="topiary"; inst(sculpt("vase",h=.8*s,mat=MA),(X,Y,0)); tube("tk",[(X,Y,.6*s),(X,Y,2.2*s)],.03,BK,8); [dome((X,Y,z*s),r*s,h*s,1700,mat=LV2) for z,r,h in((.95,.46,.24),(1.35,.42,.22))]; dome((X,Y,1.95*s),.34*s,.5*s,1700,full=True,mat=LV2)
def cone(X,Y,h=4.2,r=1.):
    CUR[0]="topiary"; v=[];f=[];k=30;m=16
    for j in range(m+1):
        t=j/m
        for i in range(k): a=2*pi*i/k; q=r*(1-t)**.75*(1+.07*noise.noise(V((math.cos(a)*2+X,math.sin(a)*2+Y,t*5)))); v.append((q*math.cos(a),q*math.sin(a),h*t))
    for j in range(m): f+=[(j*k+i,j*k+(i+1)%k,(j+1)*k+(i+1)%k,(j+1)*k+i) for i in range(k)]
    o=mesh("cone",v,f,LV,60); o.location=(X,Y,.1); scatter_leaves("c",o,_lib("sp"+LV.name,lambda:sprig(LV,"sp",11,.075,.026)),900,1.4,R.randint(0,999))
def hedge(P,h=3.4,w=1.1,dens=520):
    CUR[0]="topiary"; o=sweep("hedge",[(-w/2,0),(-w/2,h-.1),(-w/2+.12,h),(w/2-.12,h),(w/2,h-.1),(w/2,0)][::-1],P,LV2,smooth=60); scatter_leaves("h",o,_lib("sp"+LV2.name,lambda:sprig(LV2,"sp",11,.075,.026)),dens,1.5,3); CUR[0]="ground"; rail2(P,w/2+.35)
def rail2(P,off):
    for s in(1,):
        sweep("fence",[(off,0),(off,.10),(off+.1,.10),(off+.1,0)],P,MA); sweep("fence2",[(off,.42),(off,.50),(off+.1,.50),(off+.1,.42)],P,MA)
        for a,b in zip(P,P[1:]):
            a,b=V(a),V(b); d=(b-a).normalized(); o=d.cross(V((0,0,1))); n=int((b-a).length/.26); [inst(_lib("fp",lambda:box("fp",-.05,.05,-.05,.05,0,.62,MA,.012,lib=True)),a.lerp(b,(i+.5)/n)+o*(off+.05)) for i in range(n)]
def tree(name,p,h,c="trees"):
    O=load_ph(name); o=R.choice(O); H=_lib("h_"+o.name,lambda:max((o.matrix_basis@V(b)).z for b in o.bound_box)-min(0,min((o.matrix_basis@V(b)).z for b in o.bound_box))); q=inst(o,p,R.uniform(0,6.28),h/max(.1,H),c); return q
def woods(n=95,near=True):
    for i in range(n):
        s=R.choice((-1,1)); x=s*R.uniform(20,58); y=R.uniform(-30,60)
        if abs(x)<27 and y<9: continue
        if abs(x)<26 and y<40: continue
        tree(R.choice(("pine_tree_01","fir_tree_01","tree_small_02","island_tree_02","island_tree_03","pine_tree_01")),(x,y,-.1),R.uniform(7.5,13))
    for i in range(60): tree(R.choice(("pine_tree_01","fir_tree_01","tree_small_02")),(R.uniform(-70,70),R.uniform(46,85),0),R.uniform(9,15))
if __name__=="__main__": pass
