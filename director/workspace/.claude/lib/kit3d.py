"""kit3d: modelling, materials, water, planting and light for Blender 4.5, made for reconstructions of buildings, sculpture and gardens.

Metres, Z up, fronts face -Y. Use it by executing it in the scene script, so that all names and the materials are at hand:
    import bpy, os; bpy.ops.wm.read_factory_settings(use_empty=True)
    exec(open(os.environ["PROJECT"] + "/.claude/lib/kit3d.py").read()); MATS()
See .claude/skills/kit3d/SKILL.md for what there is, and .claude/skills/kit3d/examples for complete scenes.
"""
import bpy,bmesh,math,random,os,glob,contextlib,json
from mathutils import Vector as V, Matrix as M, noise
PROJECT=os.environ.get("PROJECT",os.getcwd())
GLB=[os.path.join(PROJECT,"glb"),*sorted(glob.glob("/mnt/work/tools/library/*"))]          # sculptures: of the project, then of the shared library
pi=math.pi; PH=os.environ.get("PH","/mnt/work/tools/ph")
COL={}
def col(n):
    if n not in COL:
        c=bpy.data.collections.new(n); bpy.context.scene.collection.children.link(c); COL[n]=c
    return COL[n]
CUR=["main"]
_T=[]
def evalmesh(o):
    """Mesh of an object with its modifiers, evaluated alone in a scene of its own (the big scene is never re-evaluated)."""
    if o.type=="MESH" and not o.modifiers: return o.data.copy()
    if not _T: _T.append(bpy.data.scenes.new("tmp"))
    s=_T[0]; s.collection.objects.link(o)
    with bpy.context.temp_override(scene=s,view_layer=s.view_layers[0]): dg=bpy.context.evaluated_depsgraph_get(); dg.update(); m=bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    s.collection.objects.unlink(o); return m
def link(o,c=None): col(c or CUR[0]).objects.link(o); return o
def hidden(o): col("_lib").objects.link(o); return o
def mesh(name,v,f,mat=None,smooth=None,c=None,lib=False):
    m=bpy.data.meshes.new(name); m.from_pydata([tuple(x) for x in v],[],f); m.validate(); m.update(); o=bpy.data.objects.new(name,m); (hidden if lib else lambda o: link(o,c))(o)
    if mat: m.materials.append(mat)
    if smooth is not None:
        m.shade_smooth()
        if smooth<180: m.set_sharp_from_angle(angle=math.radians(smooth))
    return o
def inst(src,loc,rot=0,s=1,c=None,name=None):
    o=bpy.data.objects.new(name or src.name+"_i",src.data); o.location=loc; o.rotation_euler=rot if hasattr(rot,"__len__") else (0,0,rot); o.scale=s if hasattr(s,"__len__") else (s,)*3; return link(o,c)
def recalc(o):
    b=bmesh.new(); b.from_mesh(o.data); bmesh.ops.remove_doubles(b,verts=b.verts,dist=1e-5); bmesh.ops.recalc_face_normals(b,faces=b.faces); b.to_mesh(o.data); b.free(); return o
def bevel(o,w=.012,n=2,ang=35):
    m=o.modifiers.new("b","BEVEL"); m.width=w; m.segments=n; m.limit_method="ANGLE"; m.angle_limit=math.radians(ang); m.harden_normals=False; return o
def box(name,x0,x1,y0,y1,z0,z1,mat,bv=.012,c=None,lib=False):
    v=[(x,y,z) for z in(z0,z1) for y in(y0,y1) for x in(x0,x1)]
    o=mesh(name,v,[(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)],mat,30,c,lib)
    if bv: bevel(o,bv)
    return o
def extr(name,poly,y0,y1,mat,bv=.015,c=None,holes=(),lib=False,seg=2):
    """Outline(s) in the XZ plane given a depth in y, with holes."""
    cu=bpy.data.curves.new(name,"CURVE"); cu.dimensions="2D"; cu.fill_mode="BOTH"
    for p in [poly,*holes]:
        s=cu.splines.new("POLY"); s.points.add(len(p)-1); s.use_cyclic_u=True
        for q,a in zip(s.points,p): q.co=(a[0],a[1],0,1)
    t=bpy.data.objects.new("t",cu); cu.extrude=abs(y1-y0)/2-bv; cu.bevel_depth=bv; cu.bevel_resolution=seg; cu.offset=-bv
    m=evalmesh(t); bpy.data.objects.remove(t)
    m.transform(M.Translation((0,(y0+y1)/2,0))@M.Rotation(pi/2,4,"X")); m.materials.clear(); m.materials.append(mat); o=bpy.data.objects.new(name,m); (hidden if lib else lambda o: link(o,c))(o); m.shade_smooth(); m.set_sharp_from_angle(angle=math.radians(38)); return o
def plan(name,poly,z0,z1,mat,bv=.02,c=None,holes=()):
    """Outline in the XY plane given a height."""
    o=extr(name,poly,z0,z1,mat,bv,c,holes); o.data.transform(M.Translation((0,0,z0+z1))@M.Rotation(-pi/2,4,"X").inverted()@M.Identity(4)) if 0 else None
    for v in o.data.vertices: x,y,z=v.co; v.co=(x,z,y)
    o.data.flip_normals(); o.data.update(); return o
def lathe(name,prof,mat,n=48,c=None,lib=False,smooth=40,flute=None,sq=None):
    """prof: (radius,z). flute=(count,depth,z0,z1); sq: number of sides of a prism with moulded profile (4 = square)."""
    if sq: n=sq
    v=[];f=[]
    for r,z in prof:
        for i in range(n):
            a=2*pi*(i+(.5 if sq else 0))/n; q=r/(math.cos(pi/n) if sq else 1)
            if flute and flute[2]<=z<=flute[3]: q*=1-flute[1]*abs(math.sin(flute[0]*a/2))**.6 if flute[1]>0 else 1-flute[1]*abs(math.cos(flute[0]*a/2))
            v.append((q*math.cos(a),q*math.sin(a),z))
    k=len(prof)
    for j in range(k-1):
        for i in range(n): f.append((j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i))
    f+=[tuple(range(n))[::-1],tuple((k-1)*n+i for i in range(n))]
    return mesh(name,v,f,mat,smooth,c,lib)
def sweep(name,prof,path,mat,closed=False,smooth=35,c=None,lib=False,up=(0,0,1),caps=True):
    """Moulding: prof (out,up) carried along the path with mitred corners; out is to the right of the direction of travel."""
    P=[V(p) for p in path]; n=len(P); U=V(up); v=[];f=[];k=len(prof)
    for i,p in enumerate(P):
        a=(p-P[i-1]) if (i or closed) else None; b=(P[(i+1)%n]-p) if (i<n-1 or closed) else None
        a=(a or b).normalized(); b=(b or a).normalized(); na,nb=a.cross(U).normalized(),b.cross(U).normalized(); m=(na+nb); m=m.normalized() if m.length>1e-4 else na; s=1/max(.25,m.dot(na)); m=m*s
        t=(a+b).normalized(); w=m.cross(t).normalized() if abs(t.dot(U))<.999 else U
        w=U if abs(t.dot(U))<.02 else w
        for q,h in prof: v.append(p+m*q+w*h)
    for i in range(n if closed else n-1):
        j=(i+1)%n
        for a in range(k-1): f.append((i*k+a,j*k+a,j*k+a+1,i*k+a+1))
    if caps and not closed: f+=[tuple(range(k)),tuple((n-1)*k+a for a in range(k))[::-1]]
    return mesh(name,v,f,mat,smooth,c,lib)
def arc(cx,cz,r,a0,a1,n=16,rz=None): rz=rz or r; return [(cx+r*math.cos(math.radians(a0+(a1-a0)*i/n)),cz+rz*math.sin(math.radians(a0+(a1-a0)*i/n))) for i in range(n+1)]
def bez(p0,p1,p2,p3,n=12):
    o=[]
    for i in range(n+1):
        t=i/n; u=1-t; o.append(tuple(u**3*a+3*u*u*t*b+3*u*t*t*c+t**3*d for a,b,c,d in zip(p0,p1,p2,p3)))
    return o
def spline(pts,n=8,closed=False):
    o=[];N=len(pts)
    for i in range(N if closed else N-1):
        a,b,c,d=[V((*pts[(i+k)%N if closed else min(max(i+k,0),N-1)],0)[:3]) for k in(-1,0,1,2)]
        for j in range(n):
            t=j/n; q=.5*((2*b)+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3); o.append(tuple(q)[:len(pts[0])])
    if not closed: o.append(tuple(pts[-1]))
    return o
def tube(name,pts,r,mat,n=10,c=None,lib=False,flat=1.,y=None):
    """Round bar along 3D points, r a number or one per point."""
    P=[V(p) for p in pts]; v=[];f=[]; R=r if hasattr(r,"__len__") else [r]*len(P); t0=(P[1]-P[0]).normalized(); u=t0.orthogonal().normalized() if y is None else V(y)
    for i,p in enumerate(P):
        t=(P[min(i+1,len(P)-1)]-P[max(i-1,0)]).normalized(); u=(u-t*u.dot(t)).normalized(); w=t.cross(u)
        for k in range(n): a=2*pi*k/n; v.append(p+(u*math.cos(a)*flat+w*math.sin(a))*R[i])
    for i in range(len(P)-1):
        for k in range(n): f.append((i*n+k,i*n+(k+1)%n,(i+1)*n+(k+1)%n,(i+1)*n+k))
    f+=[tuple(range(n))[::-1],tuple((len(P)-1)*n+k for k in range(n))]
    return mesh(name,v,f,mat,60,c,lib)
def join(obs,name,lib=False,c=None):
    b=bmesh.new(); mats=[]
    for o in obs:
        m=evalmesh(o); m.transform(o.matrix_basis); mp=[]
        for x in m.materials:
            if x not in mats: mats.append(x)
            mp.append(mats.index(x))
        for p in m.polygons: p.material_index=mp[p.material_index] if mp else 0
        b.from_mesh(m); bpy.data.meshes.remove(m)
    m=bpy.data.meshes.new(name); b.to_mesh(m); b.free()
    for x in mats: m.materials.append(x)
    for o in obs: bpy.data.objects.remove(o)
    o=bpy.data.objects.new(name,m); (hidden if lib else lambda o: link(o,c))(o); return o
def shell(name,r,mat,ribs=11,spread=200,depth=.34,lib=True,c=None,scroll=True,n=6,t=.06):
    """Rococo scallop standing in XZ, hinge at the origin, opening upwards and to the front (-Y)."""
    v=[];f=[];NA=ribs*n;NR=22
    for j in range(NR+1):
        q=j/NR
        for i in range(NA+1):
            u=i/NA; a=math.radians(90+spread/2-spread*u); rib=abs(math.sin(pi*ribs*u)); e=1+.085*rib**.7*q; rr=r*(.06+.94*q)*e
            bow=-depth*r*(math.sin(q*pi*.62)**1.1); rz=-.075*r*rib**.8*q**.7
            v.append((rr*math.cos(a),bow+rz+ (.05*r*q**6),rr*math.sin(a)))
    k=NA+1
    for j in range(NR):
        for i in range(NA): f.append((j*k+i,j*k+i+1,(j+1)*k+i+1,(j+1)*k+i))
    o=mesh(name,v,f,mat,70,c,True); s=o.modifiers.new("s","SOLIDIFY"); s.thickness=t*r; s.offset=1; L=[o]
    L.append(tube("rim",[(1.0*r*(1+.085*abs(math.sin(pi*ribs*i/NA))**.7)*math.cos(math.radians(90+spread/2-spread*i/NA)),-depth*r*math.sin(pi*.62)**1.1+.05*r-.075*r*abs(math.sin(pi*ribs*i/NA))**.8,1.0*r*(1+.085*abs(math.sin(pi*ribs*i/NA))**.7)*math.sin(math.radians(90+spread/2-spread*i/NA))) for i in range(NA+1)],.03*r,mat,8,lib=True))
    if scroll:
        for s in(-1,1): L.append(volute("vo",.23*r,mat,s,1.6,.07*r,lib=True)); L[-1].data.transform(M.Translation((s*.2*r,-.13*r,.0)))
        L.append(ball("bead",.12*r,mat,(0,-.22*r,.02*r)))
    return join(L,name,lib,c)
def ball(name,r,mat,loc=(0,0,0),s=(1,1,1),n=20,lib=True):
    b=bmesh.new(); bmesh.ops.create_uvsphere(b,u_segments=n,v_segments=n//2+2,radius=r); m=bpy.data.meshes.new(name); b.to_mesh(m); b.free(); m.transform(M.Translation(loc)@M.Diagonal((*s,1))); m.materials.append(mat); m.shade_smooth(); o=bpy.data.objects.new(name,m); return hidden(o) if lib else link(o)
def volute(name,r,mat,side=1,turns=2,w=.05,depth=None,lib=True,y=0,start=90,c=None,grow=.9):
    """Spiral scroll in XZ, centre at the origin."""
    n=int(turns*26); P=[];R=[]
    for i in range(n+1):
        q=i/n; a=math.radians(start)+side*2*pi*turns*(1-q); rr=r*(.1+grow*q**1.25); P.append((rr*math.cos(a),y,rr*math.sin(a))); R.append(w*(.45+.55*q))
    o=tube(name,P,R,mat,10,lib=True,flat=1.6,y=(0,1,0)); e=ball("eye",w*1.5,mat,(0,y,0),(1,1.3,1)); return join([o,e],name,lib,c)
def leaf(name,L,wd,mat,curl=.5,lobes=5,lib=True,c=None,nx=12,nz=26):
    """Acanthus leaf: root at the origin, growing up Z, curling to -Y."""
    v=[];f=[]
    for j in range(nz+1):
        q=j/nz; env=(math.sin(pi*min(1,q*1.02))**.55)*(1-.25*q); lob=.72+.28*abs(math.sin(pi*lobes*q**.9)); z=L*(q-.18*curl*q**4); y=-L*curl*(q**2.6)*.55
        if q>.86: z-=L*curl*(q-.86)*1.2
        for i in range(nx+1):
            u=2*i/nx-1; x=u*wd/2*env*lob; vein=.05*wd*(1-abs(u))**2+.035*wd*math.cos(u*pi*3)*(1-abs(u)); v.append((x,y-vein+.12*wd*u*u,z+.10*L*abs(u)*(.5 if q<.9 else .1)))
    for j in range(nz):
        for i in range(nx): k=nx+1; f.append((j*k+i,j*k+i+1,(j+1)*k+i+1,(j+1)*k+i))
    o=mesh(name,v,f,mat,80,c,True); s=o.modifiers.new("s","SOLIDIFY"); s.thickness=.05*wd; s.offset=1; return join([o],name,lib,c)
def flower(name,r,mat,p=6,lib=True):
    v=[];f=[];n=p*8;R=9
    for j in range(R+1):
        q=j/R
        for i in range(n): a=2*pi*i/n; pe=.62+.38*abs(math.cos(p*a/2))**.6; rr=r*q*(1-(1-pe)*q); v.append((rr*math.cos(a),-r*.32*math.sin(q*pi*.9)-r*.1*abs(math.cos(p*a/2))*q,rr*math.sin(a)))
    for j in range(R):
        for i in range(n): f.append((j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i))
    return join([mesh("fl",v,f,mat,70,lib=True),ball("c",r*.24,mat,(0,-r*.22,0),(1,.8,1),12)],name,lib)
def cluster(name,path,r,mat,seed=1,n=40,c=None,fl=None,lf=None,spread=.6,lib=False):
    """Carved garland: flowers, leaves and fruit crowded along a path of 3D points."""
    rd=random.Random(seed); L=[]; P=[V(p) for p in path]; fl=fl or [flower("F6",1,mat),flower("F5",1,mat,5)]; lf=lf or leaf("Lf",1,.62,mat,.35,4)
    for i in range(n):
        q=i/(n-1)*(len(P)-1); k=min(int(q),len(P)-2); p=P[k].lerp(P[k+1],q-k)+V((rd.uniform(-1,1),rd.uniform(-.55,.1),rd.uniform(-1,1)))*r*spread; t=rd.random(); s=r*rd.uniform(.45,.75)
        if t<.42: L.append(inst(rd.choice(fl),p,(rd.uniform(-.5,.5),rd.uniform(0,6),rd.uniform(-.6,.6)),s))
        elif t<.8: L.append(inst(lf,p,(rd.uniform(-.5,.4),rd.uniform(0,6.3),rd.uniform(-.7,.7)),s*1.5))
        else: L.append(inst(BALL(mat),p,0,s*.42))
    return join(L,name,lib,c)
_B={}
def BALL(mat):
    if mat.name not in _B: _B[mat.name]=ball("B_"+mat.name,1,mat)
    return _B[mat.name]
BAL=[(.055,0),(.075,0),(.075,.04),(.05,.05),(.045,.08),(.07,.15),(.085,.22),(.078,.29),(.05,.38),(.036,.46),(.034,.50),(.05,.53),(.05,.55),(.036,.57),(.05,.61),(.07,.63),(.07,.66)]
def rail(path,mat,finial=None,h=.95,gap=.24,post=2.4,c=None,closed=False,w=.16):
    """Baroque balustrade with turned balusters along points (may climb)."""
    b=_lib("balu",lambda:lathe("balu",BAL,mat,20,lib=True)); P=[V(p) for p in path]+([V(path[0])] if closed else [])
    sweep("plinth",[(-w,0),(w,0),(w,.10),(w*.8,.14),(-w*.8,.14),(-w,.10),(-w,0)],P,mat,c=c); sweep("hand",[(-w*.8,h-.15),(w*.8,h-.15),(w,h-.11),(w*1.15,h-.03),(w*.95,h),(-w*.95,h),(-w*1.15,h-.03),(-w,h-.11),(-w*.8,h-.15)],P,mat,c=c); s=(h-.15-.14)/.66
    for a,q in zip(P,P[1:]):
        L=(q-a); d=V((L.x,L.y,0)).length; k=max(1,round(d/post)); az=math.atan2(L.y,L.x)
        for i in range(k+1):
            p=a+L*(i/k)
            if i==k and q is not P[-1]: continue
            box_at("post",p,(w*1.35,w*1.35,h+.06),mat,az,c)
            if finial: inst(finial,p+V((0,0,h+.05)),az,1,c)
        for i in range(k):
            m=max(1,round(d/k/gap)-1)
            for j in range(1,m+1): p=a+L*((i+j/(m+1))/k); inst(b,p+V((0,0,.14)),0,(1,1,s),c)
_L={}
def _lib(n,fn):
    if n not in _L: _L[n]=fn()
    return _L[n]
def box_at(name,p,s,mat,az=0,c=None):
    u=_lib("ub"+mat.name,lambda:join([box("ub",-1,1,-1,1,0,1,mat,0,lib=True),sweep("cap",[(0,.0),(1.0,.0),(1.12,.03),(1.12,.10),(1,.13),(1,.88),(1.12,.91),(1.16,.96),(1.05,1),(0,1)],[(-.0,-.0,0)]*0 or [(-.001,-.001,0),(.001,-.001,0),(.001,.001,0),(-.001,.001,0)],mat,closed=True,lib=True)],"ub",True)); return inst(u,p,az,s,c)
def tile_roof(name,edge,mt,mu=None,pitch=.27,r=.085,c=None,drip=True):
    """One slope of a tiled roof. edge(u) -> list of points from eave to ridge for u in metres along the eave; edge.w = width. Round cover tiles, pan tiles between, eave ends with drip plates."""
    mu=mu or mt; n=max(1,round(edge.w/pitch)); p=edge.w/n; v=[];f=[]; L=[]
    for i in range(n+1):
        P=[V(q) for q in edge(min(max(i*p,1e-3),edge.w-1e-3))]
        if (P[-1]-P[0]).length<.12: continue
        S=[P[0]]                       # joints every tile length
        tot=sum((b-a).length for a,b in zip(P,P[1:])); k=max(1,round(tot/.42)); acc=[0]
        for a,b in zip(P,P[1:]): acc.append(acc[-1]+(b-a).length)
        def at(s):
            for a,b,x,y in zip(P,P[1:],acc,acc[1:]):
                if s<=y+1e-9: return a.lerp(b,(s-x)/max(1e-9,y-x))
            return P[-1]
        side=edge.d; m0=len(v)
        rings=[]
        for j in range(k):
            for q,rr in((0,1.10),(.12,1.0),(.98,.97)): rings.append((at(tot*(j+q)/k),rr*r))
        for j,(q,rr) in enumerate(rings):
            a=rings[max(j-1,0)][0]; b=rings[min(j+1,len(rings)-1)][0]; t=(b-a).normalized() if (b-a).length>1e-6 else V((0,0,1)); up=side.cross(t).normalized(); up=up if up.z>0 else -up
            for s in range(9): g=pi*s/8; v.append(q+side*math.cos(g)*rr+up*(math.sin(g)*rr*1.05+.02))
        for j in range(len(rings)-1):
            for s in range(8): a=m0+j*9+s; f.append((a,a+1,a+10,a+9))
        f.append(tuple(m0+s for s in range(9))[::-1])
        if drip: L.append((P[0],up if len(rings)>1 else V((0,0,1)),(P[0]-P[1]).normalized()))
    o=mesh(name+"_t",v,f,mt,50,c); v=[];f=[]            # pan tiles: a stepped surface
    m=0
    for i in range(n+1):
        P=[V(q) for q in edge(min(max(i*p,1e-3),edge.w-1e-3))]; m=len(P); v+=P
    for i in range(n):
        for j in range(m-1): f.append((i*m+j,(i+1)*m+j,(i+1)*m+j+1,i*m+j+1))
    mesh(name+"_p",v,f,mu,60,c)
    if drip:
        d=_lib("disc"+mt.name,lambda:join([lathe("ds",[(0,.0),(.088,0),(.098,.006),(.098,.03),(.086,.035),(.078,.028),(.045,.03),(.03,.042),(0,.045)],mt,24,lib=True)],"disc",True)); g=_lib("drip"+mt.name,lambda:extr("dr",[(-.13,.03),(.13,.03),(.125,-.03),(.08,-.085),(0,-.125),(-.08,-.085),(-.125,-.03)],-.012,.012,mt,.006,lib=True))
        for i,(p0,up,out) in enumerate(L):
            h=V((out.x,out.y,0)).normalized(); az=math.atan2(h.y,h.x)+pi/2; inst(d,p0+up*.03+h*.0,(pi/2,0,az),1,c)
            if i<len(L)-1: inst(g,(p0+L[i+1][0])/2+h*.01+V((0,0,.0)),(0,0,az),1,c)
    return o
class Slope:
    """Eave line A->B, ridge line C->D (A below C), concave like a Chinese roof; lift raises the corners."""
    def __init__(s,A,B,C,D,sag=.10,n=10,lift=0,lw=2.): s.A,s.B,s.C,s.D=map(V,(A,B,C,D)); s.w=(s.B-s.A).length; s.d=(s.B-s.A).normalized(); s.sag=sag; s.n=n; s.lift=lift; s.lw=lw
    def __call__(s,u):
        a=s.A.lerp(s.B,u/s.w); c0=(s.C-s.A).dot(s.d); c1=(s.D-s.A).dot(s.d)
        if u<c0: top=s.A.lerp(s.C,u/max(c0,1e-6))
        elif u>c1: top=s.B.lerp(s.D,(s.w-u)/max(s.w-c1,1e-6))
        else: top=s.C.lerp(s.D,(u-c0)/max(c1-c0,1e-6))
        e=min(u,s.w-u); l=s.lift*max(0,1-e/s.lw)**2; full=max((s.C-s.A-s.d*c0).length,1e-6); h=V((top.x-a.x,top.y-a.y,0)).length; H=V((s.C-s.A-s.d*c0).xy.to_3d()).length or 1e-6; o=[]
        for i in range(s.n+1):
            q=i/s.n; p=a.lerp(top,q); g=q*h/H; p.z-=s.sag*full*math.sin(pi*g)*.9; p.z+=l*(1-q)**2; o.append(p)
        return o
def hip_roof(name,x0,x1,y0,y1,z,ridge,h,mt,ov=0,lift=.0,sag=.09,c=None,rm=None,mu=None):
    """Hipped tile roof; ridge = length of the ridge (0 = pyramid)."""
    cx,cy=(x0+x1)/2,(y0+y1)/2; r0,r1=V((cx-ridge/2,cy,z+h)),V((cx+ridge/2,cy,z+h)); A,B,C,D=V((x0,y0,z)),V((x1,y0,z)),V((x1,y1,z)),V((x0,y1,z)); rm=rm or mt
    S=[Slope(A,B,r0,r1,sag,lift=lift),Slope(B,C,r1,r1,sag,lift=lift),Slope(C,D,r1,r0,sag,lift=lift),Slope(D,A,r0,r0,sag,lift=lift)]
    for i,s in enumerate(S): tile_roof(f"{name}{i}",s,mt,mu,c=c)
    for a in S:                      # hip ridges follow the slope's own edge
        P=a(1e-3); ridge_bar(name+"_h",P,rm,.12,c)
    if ridge>.1: ridge_bar(name+"_r",[r0-V((.1,0,0)),r1+V((.1,0,0))],rm,.17,c)
    return S
def ridge_bar(name,P,mat,s=.14,c=None): return sweep(name,[(-s,-.1),(-s,.5*s),(-.7*s,.6*s),(-.7*s,1.3*s),(-s,1.4*s),(-s,1.7*s),(-.5*s,2.2*s),(0,2.35*s),(.5*s,2.2*s),(s,1.7*s),(s,1.4*s),(.7*s,1.3*s),(.7*s,.6*s),(s,.5*s),(s,-.1)],P,mat,c=c)
# ============================================================ materials, water, plants, light
class N:
    def __init__(s,name):
        s.m=bpy.data.materials.new(name); s.m.use_nodes=True; s.t=s.m.node_tree; s.t.nodes.clear(); s.o=s.a("OutputMaterial"); 
    def a(s,k,**v):
        n=s.t.nodes.new("ShaderNode"+k)
        for a,b in v.items(): setattr(n,a,b)
        return n
    def l(s,a,b): s.t.links.new(a,b); return b.node
    def set(s,n,**v):
        for k,x in v.items():
            i=n.inputs[k.replace("_"," ")] if k.replace("_"," ") in n.inputs else n.inputs[k]
            (s.l(x,i) if hasattr(x,"is_output") else setattr(i,"default_value",x))
        return n
    def noise(s,scale,co=None,detail=6,rough=.55,dist=0,dim="3D",w=None):
        n=s.a("TexNoise",noise_dimensions=dim); s.set(n,Scale=scale,Detail=detail,Roughness=rough,Distortion=dist); co and s.l(co,n.inputs["Vector"]); return n.outputs["Fac"]
    def ramp(s,f,*st):
        n=s.a("ValToRGB"); s.l(f,n.inputs[0]); e=n.color_ramp.elements
        while len(e)<len(st): e.new(.5)
        for q,(p,c) in zip(e,st): q.position=p; q.color=(*c,1) if len(c)==3 else c
        return n.outputs["Color"]
    def mix(s,f,a,b,mode="MIX"):
        n=s.a("Mix",data_type="RGBA",blend_type=mode); n.inputs[0].default_value=f if not hasattr(f,"is_output") else 0
        if hasattr(f,"is_output"): s.l(f,n.inputs[0])
        for i,x in((6,a),(7,b)): s.l(x,n.inputs[i]) if hasattr(x,"is_output") else setattr(n.inputs[i],"default_value",(*x,1))
        return n.outputs[2]
    def math(s,op,a,b=0,c=None,clamp=False):
        n=s.a("Math",operation=op,use_clamp=clamp)
        for i,x in enumerate((a,b,c)):
            if x is None: continue
            s.l(x,n.inputs[i]) if hasattr(x,"is_output") else setattr(n.inputs[i],"default_value",x)
        return n.outputs[0]
    def bump(s,h,st,d=.01,nrm=None):
        n=s.a("Bump"); s.set(n,Strength=st,Distance=d); s.l(h,n.inputs["Height"]); nrm and s.l(nrm,n.inputs["Normal"]); return n.outputs[0]
    def bsdf(s,**v): p=s.a("BsdfPrincipled"); s.set(p,**v); s.l(p.outputs[0],s.o.inputs[0]); return p
    def ao(s,d=.12,smp=6): n=s.a("AmbientOcclusion",samples=smp); n.inputs["Distance"].default_value=d; return n.outputs["AO"]
    def pos(s): return s.a("NewGeometry").outputs["Position"]
def marble(name="marble",tone=(.72,.68,.60),dirt=.55,wet=0,rough=.42,grain=1.,img=None,rel=.03):
    """Hanbaiyu: warm white, faint grey clouds, rain streaks and dust lying in the carving."""
    n=N(name); P=n.pos(); g=n.noise(.9,P,8,.6,1.2); cl=n.ramp(g,(.3,tuple(c*.86 for c in tone)),(.52,tone),(.75,tuple(min(1,c*1.07) for c in tone)))
    vein=n.ramp(n.noise(1.6,P,10,.62,2.6),(.47,(1,1,1)),(.5,(.80,.79,.77)),(.53,(1,1,1))); c=n.mix(.5,cl,vein,"MULTIPLY")
    mp=n.a("Mapping"); n.l(P,mp.inputs[0]); mp.inputs["Scale"].default_value=(5,5,.35); st=n.ramp(n.noise(1.5,mp.outputs[0],6,.6),(.42,(1,1,1)),(.72,(.62,.58,.50))); c=n.mix(.42*dirt*1.4,c,st,"MULTIPLY")
    ao=n.ramp(n.ao(.16),(.25,(1,1,1)),(.92,(0,0,0))); c=n.mix(n.math("MULTIPLY",ao,dirt),c,(.27,.215,.14)); ed=n.a("NewGeometry").outputs["Pointiness"]; c=n.mix(n.math("MULTIPLY",n.ramp(ed,(.515,(0,0,0)),(.60,(1,1,1))),.35),c,(.86,.83,.76))
    h=n.math("ADD",n.math("MULTIPLY",n.noise(55,P,6,.7),.6),n.math("MULTIPLY",n.noise(9,P,5,.6),1.)); r=n.ramp(n.noise(7,P,4),(.3,(rough-.1,)*3),(.7,(rough+.16,)*3))
    if img:                            # chisel work too fine for the mesh, from the picture on the model
        im=n.a("TexImage"); im.image=img; im.interpolation="Cubic"; bw=n.a("RGBToBW"); n.l(im.outputs[0],bw.inputs[0]); h=n.math("ADD",h,n.math("MULTIPLY",bw.outputs[0],rel/.012)); c=n.mix(.6,c,n.ramp(bw.outputs[0],(.25,(.50,.45,.37)),(.62,(1,1,1))),"MULTIPLY")
    if wet: c=n.mix(wet,c,(.40,.36,.29),"MULTIPLY"); r=.12
    n.bsdf(Base_Color=c,Roughness=r,Normal=n.bump(h,.28*grain,.012),Subsurface_Weight=.12,Subsurface_Radius=(.03,.02,.012),Subsurface_Scale=.35,IOR=1.5,**({"Coat Weight":.6,"Coat Roughness":.05} if wet else {})); return n.m
def bronze(name="bronze",patina=.35,dark=1.,img=None):
    """Red bronze as in the museum photographs: brown skin, worn bright copper on the ridges, a trace of green in the hollows."""
    n=N(name); P=n.a("TexCoord").outputs["Object"]; b=n.ramp(n.noise(5,P,8,.65),(.25,(.085*dark,.040*dark,.020*dark)),(.55,(.20*dark,.098*dark,.045*dark)),(.8,(.33*dark,.165*dark,.075*dark)))
    pt=n.a("NewGeometry").outputs["Pointiness"]; e=n.ramp(pt,(.50,(0,0,0)),(.57,(1,1,1))); c=n.mix(n.math("MULTIPLY",e,.75),b,(.62,.34,.17)); ao=n.ramp(n.ao(.05),(.35,(1,1,1)),(.95,(0,0,0))); g=n.math("MULTIPLY",ao,n.ramp(n.noise(11,P,6),(.42,(0,0,0)),(.62,(1,1,1)))); c=n.mix(n.math("MULTIPLY",g,patina),c,(.10,.20,.15))
    r=n.ramp(n.noise(18,P,6,.7),(.3,(.24,)*3),(.75,(.46,)*3)); h=n.math("ADD",n.noise(130,P,4,.7),n.math("MULTIPLY",n.noise(28,P,5),.7))
    if img:                            # the chased hair lines of the originals, taken from the picture on the model
        im=n.a("TexImage"); im.image=img; im.interpolation="Cubic"; bw=n.a("RGBToBW"); n.l(im.outputs[0],bw.inputs[0]); h=n.math("ADD",n.math("MULTIPLY",bw.outputs[0],5.5),n.math("MULTIPLY",h,.35)); c=n.mix(.55,c,n.ramp(bw.outputs[0],(.03,(.35,.33,.31)),(.16,(1,1,1)),(.40,(1.35,1.25,1.1))),"MULTIPLY"); n.bsdf(Base_Color=c,Metallic=.94,Roughness=n.mix(g,r,(.75,)*3),Normal=n.bump(h,.55,.006)); return n.m
    n.bsdf(Base_Color=c,Metallic=.94,Roughness=n.mix(g,r,(.75,)*3),Normal=n.bump(h,.16,.003)); return n.m
def glaze(name,c1,c2,rough=.13):
    n=N(name); P=n.pos(); w=n.a("TexVoronoi"); w.inputs["Scale"].default_value=3.2; n.l(P,w.inputs["Vector"]); v=n.a("SeparateColor"); n.l(w.outputs["Color"],v.inputs[0]); c=n.ramp(v.outputs[0],(0,c1),(1,c2)); c=n.mix(.5,c,n.ramp(n.noise(14,P,5),(.3,(.62,)*3),(.7,(1.1,)*3)),"MULTIPLY"); ao=n.ramp(n.ao(.1),(.3,(1,1,1)),(.9,(0,0,0))); c=n.mix(n.math("MULTIPLY",ao,.55),c,(.05,.045,.035)); n.bsdf(Base_Color=c,Roughness=rough,Normal=n.bump(n.noise(22,P,3),.10,.01),Coat_Weight=.7,Coat_Roughness=.05,IOR=1.5); return n.m
def flat(name,c,rough=.6,metal=0,bump=0,scale=40,var=.15):
    n=N(name); P=n.pos(); k=n.ramp(n.noise(scale/12,P,6),(.3,tuple(x*(1-var) for x in c)),(.7,tuple(min(1,x*(1+var)) for x in c))); a=dict(Base_Color=k,Roughness=rough,Metallic=metal)
    if bump: a["Normal"]=n.bump(n.noise(scale,P,5),bump,.01)
    n.bsdf(**a); return n.m
def paving(name,w,h,tone=(.42,.39,.34),mortar=.012,rot=0,var=.22):
    n=N(name); P=n.pos(); mp=n.a("Mapping"); n.l(P,mp.inputs[0]); mp.inputs["Rotation"].default_value=(0,0,rot); b=n.a("TexBrick"); n.l(mp.outputs[0],b.inputs["Vector"]); n.set(b,Scale=1.,**{"Mortar Size":mortar,"Mortar Smooth":.3,"Brick Width":w,"Row Height":h,"Bias":0.}); b.inputs["Color1"].default_value=(*[c*(1-var) for c in tone],1); b.inputs["Color2"].default_value=(*[c*(1+var) for c in tone],1); b.inputs["Mortar"].default_value=(.12,.105,.08,1)
    c=n.mix(.7,b.outputs["Color"],n.ramp(n.noise(1.3,P,9,.65),(.3,(.62,.62,.6)),(.7,(1.1,1.08,1.02))),"MULTIPLY"); hgt=n.math("ADD",n.math("MULTIPLY",b.outputs["Fac"],-1.),n.math("MULTIPLY",n.noise(26,P,6,.7),.35)); wet=n.ramp(n.noise(.35,P,5),(.45,(.62,)*3),(.65,(.34,)*3)); n.bsdf(Base_Color=c,Roughness=wet,Normal=n.bump(hgt,.6,.012)); return n.m
def pebbles(name="pebble"):
    n=N(name); P=n.pos(); v=n.a("TexVoronoi"); v.inputs["Scale"].default_value=16; n.l(P,v.inputs["Vector"]); s=n.a("SeparateColor"); n.l(v.outputs["Color"],s.inputs[0]); c=n.ramp(s.outputs[0],(.0,(.10,.09,.08)),(.4,(.32,.29,.24)),(.6,(.50,.46,.38)),(1,(.24,.16,.11))); d=n.ramp(v.outputs["Distance"],(.0,(1,)*3),(.62,(.0,)*3)); n.bsdf(Base_Color=n.mix(n.math("SUBTRACT",1,d),c,(.08,.07,.05)),Roughness=.45,Normal=n.bump(d,.9,.025)); return n.m
def water(name="water",amp=.35,tint=(.10,.17,.145),scale=1.,rings=()):
    """Pool surface: ripples running with time, clear green depth."""
    n=N(name); P=n.pos(); t=n.a("Value"); d=t.outputs[0].driver_add("default_value").driver; d.expression="frame/24"; d.type="SCRIPTED"; h=None
    for s,sp,a in((1.4,.35,1.),(4.2,.7,.42),(11,1.3,.16)):
        x=n.a("TexNoise",noise_dimensions="4D"); n.set(x,Scale=s*scale,Detail=3.,Roughness=.5,Distortion=.4); n.l(P,x.inputs["Vector"]); n.l(n.math("MULTIPLY",t.outputs[0],sp),x.inputs["W"]); k=n.math("MULTIPLY",x.outputs["Fac"],a); h=k if h is None else n.math("ADD",h,k)
    for cx,cy,rr,am in rings:         # circles running out from where a jet falls
        q=n.a("VectorMath",operation="DISTANCE"); n.l(P,q.inputs[0]); q.inputs[1].default_value=(cx,cy,0); zz=n.a("VectorMath",operation="MULTIPLY"); n.l(P,zz.inputs[0]); zz.inputs[1].default_value=(1,1,0); n.l(zz.outputs[0],q.inputs[0]); r=q.outputs["Value"]; w=n.math("SINE",n.math("SUBTRACT",n.math("MULTIPLY",r,26),n.math("MULTIPLY",t.outputs[0],15))); f=n.math("POWER",n.math("SUBTRACT",1,n.math("DIVIDE",r,rr),clamp=True),1.4); h=n.math("ADD",h,n.math("MULTIPLY",n.math("MULTIPLY",w,f),am))
    b=n.bump(h,amp,.10); g=n.a("BsdfGlossy"); n.set(g,Roughness=.02,Color=(1,1,1,1)); n.l(b,g.inputs["Normal"]); tr=n.a("BsdfRefraction"); n.set(tr,IOR=1.33,Roughness=.0,Color=(.80,.90,.86,1)); n.l(b,tr.inputs["Normal"]); df=n.a("BsdfDiffuse"); n.set(df,Color=(*tint,1)); m0=n.a("MixShader"); m0.inputs[0].default_value=.34; n.l(tr.outputs[0],m0.inputs[1]); n.l(df.outputs[0],m0.inputs[2]); fr=n.a("Fresnel"); fr.inputs[0].default_value=1.33; n.l(b,fr.inputs["Normal"]); m=n.a("MixShader"); n.l(fr.outputs[0],m.inputs[0]); n.l(m0.outputs[0],m.inputs[1]); n.l(g.outputs[0],m.inputs[2]); lp=n.a("LightPath"); tp=n.a("BsdfTransparent"); n.set(tp,Color=(.75,.86,.82,1)); e=n.a("MixShader"); n.l(lp.outputs["Is Shadow Ray"],e.inputs[0]); n.l(m.outputs[0],e.inputs[1]); n.l(tp.outputs[0],e.inputs[2]); n.l(e.outputs[0],n.o.inputs[0]); return n.m
def spray_mat(name="spray",a=.8):
    """Drops: clear water that bends the light, with some white from the air in it."""
    n=N(name); g=n.a("BsdfRefraction"); n.set(g,IOR=1.33,Roughness=.0,Color=(.97,.99,1,1)); gl=n.a("BsdfGlossy"); n.set(gl,Roughness=.03,Color=(1,1,1,1)); fr=n.a("Fresnel"); fr.inputs[0].default_value=1.33; m=n.a("MixShader"); n.l(n.math("ADD",fr.outputs[0],.06),m.inputs[0]); n.l(g.outputs[0],m.inputs[1]); n.l(gl.outputs[0],m.inputs[2]); df=n.a("BsdfDiffuse"); n.set(df,Color=(.95,.97,.98,1)); tl=n.a("BsdfTranslucent"); n.set(tl,Color=(.95,.97,.98,1)); w=n.a("MixShader"); w.inputs[0].default_value=.6; n.l(df.outputs[0],w.inputs[1]); n.l(tl.outputs[0],w.inputs[2]); q=n.a("MixShader"); q.inputs[0].default_value=.42; n.l(m.outputs[0],q.inputs[1]); n.l(w.outputs[0],q.inputs[2]); tp=n.a("BsdfTransparent"); lp=n.a("LightPath"); e=n.a("MixShader"); n.l(n.math("SUBTRACT",1,n.math("MULTIPLY",lp.outputs["Is Shadow Ray"],.72)),e.inputs[0]); n.l(tp.outputs[0],e.inputs[1]); n.l(q.outputs[0],e.inputs[2]); n.l(e.outputs[0],n.o.inputs[0]); return n.m
def sheet_mat(name="sheet"):
    """Falling film of water: clear with running white streaks."""
    n=N(name); u=n.a("UVMap"); s=n.a("SeparateXYZ"); n.l(u.outputs[0],s.inputs[0]); t=n.a("Value"); d=t.outputs[0].driver_add("default_value").driver; d.type="SCRIPTED"; d.expression="frame/24"; c=n.a("CombineXYZ"); n.l(n.math("MULTIPLY",s.outputs[0],13),c.inputs[0]); n.l(n.math("ADD",n.math("MULTIPLY",s.outputs[1],1.1),n.math("MULTIPLY",t.outputs[0],2.6)),c.inputs[1]); f=n.noise(1.6,c.outputs[0],7,.62,.3); w=n.ramp(f,(.40,(0,0,0)),(.62,(1,1,1))); g=n.a("BsdfGlass"); n.set(g,IOR=1.2,Roughness=.03,Color=(.96,.99,.98,1)); b=n.bump(f,.5,.03); n.l(b,g.inputs["Normal"]); tp=n.a("BsdfTransparent"); m0=n.a("MixShader"); m0.inputs[0].default_value=.35; n.l(tp.outputs[0],m0.inputs[1]); n.l(g.outputs[0],m0.inputs[2]); sp=n.a("BsdfPrincipled"); n.set(sp,Base_Color=(.92,.96,.97,1),Roughness=.2,Transmission_Weight=.3); m=n.a("MixShader"); n.l(n.math("MULTIPLY",w,.50),m.inputs[0]); n.l(m0.outputs[0],m.inputs[1]); n.l(sp.outputs[0],m.inputs[2]); n.l(m.outputs[0],n.o.inputs[0]); return n.m
JT={}
def _jet_tree(mat):
    if mat.name in JT: return JT[mat.name]
    t=bpy.data.node_groups.new("jets","GeometryNodeTree"); t.interface.new_socket("Geometry",in_out="INPUT",socket_type="NodeSocketGeometry"); t.interface.new_socket("Geometry",in_out="OUTPUT",socket_type="NodeSocketGeometry"); A=lambda k,**v:(lambda n:[setattr(n,a,b) for a,b in v.items()] and n or n)(t.nodes.new(k)); L=t.links.new
    gi,go=A("NodeGroupInput"),A("NodeGroupOutput")
    def at(nm,ty):
        n=A("GeometryNodeInputNamedAttribute",data_type=ty); n.inputs[0].default_value=nm; return n.outputs[0]
    def ma(op,a,b=0.,clamp=False):
        n=A("ShaderNodeMath",operation=op,use_clamp=clamp)
        for i,x in enumerate((a,b)): L(x,n.inputs[i]) if hasattr(x,"is_output") else setattr(n.inputs[i],"default_value",x)
        return n.outputs[0]
    tm=A("GeometryNodeInputSceneTime").outputs["Seconds"]; life,ph,sz,on,off=[at(k,"FLOAT") for k in("life","ph","sz","on","off")]; v0=at("v0","FLOAT_VECTOR"); p0=at("p0","FLOAT_VECTOR"); gr=at("g","FLOAT")
    cyc=ma("ADD",ma("DIVIDE",tm,life),ph); q=ma("FRACT",cyc); age=ma("MULTIPLY",q,life); born=ma("SUBTRACT",tm,age)
    alive=ma("MULTIPLY",ma("GREATER_THAN",born,on),ma("LESS_THAN",born,off))
    sc=A("ShaderNodeVectorMath",operation="SCALE"); L(v0,sc.inputs[0]); L(age,sc.inputs["Scale"]); ad=A("ShaderNodeVectorMath",operation="ADD"); L(p0,ad.inputs[0]); L(sc.outputs[0],ad.inputs[1]); fz=A("ShaderNodeCombineXYZ"); L(ma("MULTIPLY",ma("MULTIPLY",age,age),ma("MULTIPLY",gr,-.5)),fz.inputs[2]); a2=A("ShaderNodeVectorMath",operation="ADD"); L(ad.outputs[0],a2.inputs[0]); L(fz.outputs[0],a2.inputs[1])
    sp=A("GeometryNodeSetPosition"); L(gi.outputs[0],sp.inputs[0]); L(a2.outputs[0],sp.inputs["Position"])
    ve=A("ShaderNodeCombineXYZ"); L(ma("MULTIPLY",age,ma("MULTIPLY",gr,-1)),ve.inputs[2]); a3=A("ShaderNodeVectorMath",operation="ADD"); L(v0,a3.inputs[0]); L(ve.outputs[0],a3.inputs[1]); ln=A("ShaderNodeVectorMath",operation="LENGTH"); L(a3.outputs[0],ln.inputs[0]); al=A("FunctionNodeAlignEulerToVector",axis="Z"); L(a3.outputs[0],al.inputs["Vector"])
    ic=A("GeometryNodeMeshIcoSphere"); ic.inputs["Radius"].default_value=1; ic.inputs["Subdivisions"].default_value=2; ss=A("GeometryNodeSetShadeSmooth"); L(ic.outputs[0],ss.inputs[0]); sm=A("GeometryNodeSetMaterial"); L(ss.outputs[0],sm.inputs[0]); sm.inputs["Material"].default_value=mat
    grow=ma("ADD",.75,ma("MULTIPLY",q,1.1)); fade=ma("MULTIPLY",ma("LESS_THAN",q,.985),alive); s=ma("MULTIPLY",ma("MULTIPLY",sz,grow),fade); cs=A("ShaderNodeCombineXYZ"); L(s,cs.inputs[0]); L(s,cs.inputs[1]); L(ma("MULTIPLY",s,ma("ADD",1.,ma("MULTIPLY",ln.outputs["Value"],.45))),cs.inputs[2])
    ip=A("GeometryNodeInstanceOnPoints"); L(sp.outputs[0],ip.inputs["Points"]); L(sm.outputs[0],ip.inputs["Instance"]); L(al.outputs[0],ip.inputs["Rotation"]); L(cs.outputs[0],ip.inputs["Scale"]); L(ip.outputs[0],go.inputs[0]); JT[mat.name]=t; return t
_S=[]
def SHT():
    if not _S: _S.append(sheet_mat('thread'))
    return _S[0]
class Jets:
    """Collects droplets of many jets into one point cloud."""
    def __init__(s,name,mat,seed=1): s.n=name; s.m=mat; s.r=random.Random(seed); s.d=[]
    def jet(s,p,v,n=260,size=.012,spread=.035,end=0,g=9.81,on=-999,off=999,core=.35):
        """From p with velocity v, until it falls to height end. on/off: seconds."""
        p=V(p);v=V(v); a=v.z; n=int(n*4.2); size=size*.40; D=a*a+2*g*(p.z-end); T=(a+math.sqrt(max(D,0)))/g if g>0 else 1; L=v.length; R=s.r
        for i in range(n):
            k=R.gauss(0,1)*(.3 if R.random()<core else 1); d=V((R.gauss(0,1),R.gauss(0,1),R.gauss(0,.6)))*L*spread*abs(k)**.7*.6; s.d.append((p+V((R.gauss(0,1),R.gauss(0,1),R.gauss(0,1)))*size*.7,v+d,T*R.uniform(.97,1.03),R.random(),size*R.lognormvariate(-.25,.5),on,off,g))
        if on<0 and L>1.2:                  # the unbroken thread of water close to the nozzle
            Q=[p+v*(T*.62*k/18)+V((0,0,-.5*g*(T*.62*k/18)**2)) for k in range(19)]; o=tube("core_"+s.n,Q,[size*(1.25-.045*k) for k in range(19)],SHT(),7,c="water"); u=o.data.uv_layers.new(name="UVMap"); nv=len(o.data.vertices)
            for l in o.data.loops: vi=l.vertex_index; u.data[l.index].uv=((vi%7)/7*.4,(vi//7)/18*T*L*.4)
        return p+v*T+V((0,0,-.5*g*T*T))
    def splash(s,p,r=.12,n=70,h=1.1,size=.008,on=-999,off=999):
        R=s.r
        for i in range(n*2): a=R.uniform(0,6.283); q=R.uniform(.2,1); vz=h*R.uniform(.4,1.4); s.d.append((V(p)+V((math.cos(a),math.sin(a),0))*r*q,V((math.cos(a)*.6*q,math.sin(a)*.6*q,vz)),2*vz/9.81,R.random(),size*.62*R.lognormvariate(-.2,.5),on,off,9.81))
    def build(s,c=None):
        m=bpy.data.meshes.new(s.n); m.vertices.add(len(s.d)); D=s.d
        for nm,ty,ix in(("p0","FLOAT_VECTOR",0),("v0","FLOAT_VECTOR",1),("life","FLOAT",2),("ph","FLOAT",3),("sz","FLOAT",4),("on","FLOAT",5),("off","FLOAT",6),("g","FLOAT",7)):
            a=m.attributes.new(nm,ty,"POINT"); a.data.foreach_set("vector" if "VEC" in ty else "value",[y for d in D for y in d[ix]] if "VEC" in ty else [d[ix] for d in D])
        o=bpy.data.objects.new(s.n,m); link(o,c); x=o.modifiers.new("j","NODES"); x.node_group=_jet_tree(s.m); m.materials.append(s.m); print(s.n,len(D),"drops"); return o
def curtain(name,path,h,mat,out=.12,n=14,c=None,wob=.02,seed=0):
    """Sheet of water over an edge (points at the lip), falling h."""
    v=[];f=[];uv=[]; P=[V(p) for p in path]; k=len(P); acc=0
    for i,p in enumerate(P):
        t=(P[min(i+1,k-1)]-P[max(i-1,0)]).normalized(); o=t.cross(V((0,0,1))); acc+=(p-P[i-1]).length if i else 0
        for j in range(n+1): q=j/n; w=noise.noise(V((acc*3,q*2+seed,seed)))*wob*q*3; v.append(p+o*(out*math.sqrt(q)+w)+V((0,0,-h*q*q if q>0 else .0))); uv.append((acc,h*q*q))
    for i in range(k-1):
        for j in range(n): a=i*(n+1)+j; f.append((a,a+1,a+n+2,a+n+1))
    o=mesh(name,v,f,mat,70,c); u=o.data.uv_layers.new(name="UVMap")
    for l in o.data.loops: u.data[l.index].uv=uv[l.vertex_index]
    return o
def load_ph(name,parts=None):
    """Append a scanned plant as hidden library objects joined per root; returns list of objects standing on the origin."""
    def go():
        before=set(bpy.data.objects); p=f"{PH}/{name}/{name}.blend"
        with bpy.data.libraries.load(p) as (a,b): b.objects=a.objects
        O=[o for o in bpy.data.objects if o not in before and o.type=="MESH"]; G=[]
        for o in O: hidden(o)
        bpy.context.view_layer.update(); dm=lambda o:max(o.dimensions); O=[o for o in O if "geometry_nodes" not in o.name and "trunk" not in o.name and not o.modifiers]; mx=max(map(dm,O)); O=[o for o in O if dm(o)>.45*mx]; L=[o for o in O if "LOD1" in o.name] or [o for o in O if "LOD0" in o.name] or O
        for o in L: o.data.transform(M.Diagonal((*o.scale,1))); o.scale=(1,1,1)
        return L
    return _lib("ph_"+name,go)
def scatter_leaves(name,surf,leafob,n,size,seed=1,tilt=.6,c=None):
    """Clipped topiary: dense small leaves over a surface (geometry nodes)."""
    t=bpy.data.node_groups.new("lv","GeometryNodeTree"); t.interface.new_socket("Geometry",in_out="INPUT",socket_type="NodeSocketGeometry"); t.interface.new_socket("Geometry",in_out="OUTPUT",socket_type="NodeSocketGeometry"); A=t.nodes.new; L=t.links.new; gi,go=A("NodeGroupInput"),A("NodeGroupOutput"); d=A("GeometryNodeDistributePointsOnFaces"); d.inputs["Density"].default_value=n; d.inputs["Seed"].default_value=seed; L(gi.outputs[0],d.inputs[0]); oi=A("GeometryNodeObjectInfo"); oi.inputs[0].default_value=leafob; ip=A("GeometryNodeInstanceOnPoints"); L(d.outputs[0],ip.inputs[0]); L(oi.outputs["Geometry"],ip.inputs["Instance"]); r=A("FunctionNodeRandomValue"); r.data_type="FLOAT_VECTOR"; r.inputs[0].default_value=(-tilt,-tilt,-3.14); r.inputs[1].default_value=(tilt,tilt,3.14); ro=A("FunctionNodeRotateEuler"); ro.space="LOCAL"; L(d.outputs["Rotation"],ro.inputs[0]); L(r.outputs[0],ro.inputs[1]); L(ro.outputs[0],ip.inputs["Rotation"]); s=A("FunctionNodeRandomValue"); s.inputs[2].default_value=size*.6; s.inputs[3].default_value=size*1.35; L(s.outputs[1],ip.inputs["Scale"]); j=A("GeometryNodeJoinGeometry"); L(gi.outputs[0],j.inputs[0]); L(ip.outputs[0],j.inputs[0]); L(j.outputs[0],go.inputs[0]); m=surf.modifiers.new("lv","NODES"); m.node_group=t; return surf
def leaf_mat(name,c,c2,tr=.45):
    n=N(name); r=n.a("ObjectInfo").outputs["Random"]; P=n.pos(); k=n.ramp(n.noise(2.5,P,4),(.3,c),(.7,c2)); df=n.bsdf(Base_Color=k,Roughness=.42,Specular_IOR_Level=.4); tl=n.a("BsdfTranslucent"); n.l(n.mix(.5,k,(.35,.42,.05)),tl.inputs[0]); m=n.a("MixShader"); m.inputs[0].default_value=tr; n.l(df.outputs[0],m.inputs[1]); n.l(tl.outputs[0],m.inputs[2]); n.l(m.outputs[0],n.o.inputs[0]); return n.m
def sprig(mat,name="sprig",k=9,L=.05,wd=.022,seed=3):
    """A little bunch of leaves."""
    R=random.Random(seed); v=[];f=[]
    for i in range(k):
        a=R.uniform(0,6.28); e=R.uniform(.3,1.3); d=V((math.cos(a)*math.cos(e),math.sin(a)*math.cos(e),math.sin(e))); s=d.cross(V((0,0,1))).normalized()*wd/2; b=len(v); u=s.cross(d).normalized()*L*.1; v+=[d*L*.15,d*L*.55+s+u,d*L*1.1,d*L*.55-s+u,d*L*.55-u*.6]; f+=[(b,b+1,b+4),(b+1,b+2,b+4),(b+2,b+3,b+4),(b+3,b,b+4)]
    return mesh(name,v,f,mat,180,lib=True)
def sky(sun_el=28,sun_az=215,strength=.12,sun=4.0,turb=1.4,ang=.6,hdri=None,rot=0,col=(1,.86,.68)):
    """sun_az: compass direction the light comes FROM, 0 = +Y, clockwise."""
    w=bpy.data.worlds.new("w"); bpy.context.scene.world=w; w.use_nodes=True; t=w.node_tree; bg=t.nodes["Background"]
    if hdri: e=t.nodes.new("ShaderNodeTexEnvironment"); e.image=bpy.data.images.load(glob.glob(f"/opt/assets3d/hdris/{hdri}*")[0]); m=t.nodes.new("ShaderNodeMapping"); c=t.nodes.new("ShaderNodeTexCoord"); t.links.new(c.outputs["Generated"],m.inputs[0]); t.links.new(m.outputs[0],e.inputs[0]); m.inputs["Rotation"].default_value=(0,0,math.radians(rot)); t.links.new(e.outputs[0],bg.inputs[0])
    else: s=t.nodes.new("ShaderNodeTexSky"); s.sky_type="NISHITA"; s.sun_disc=False; s.sun_elevation=math.radians(sun_el); s.sun_rotation=math.radians(sun_az); s.dust_density=turb; s.air_density=1.1; s.ozone_density=2.2; t.links.new(s.outputs[0],bg.inputs[0])
    bg.inputs[1].default_value=strength
    if sun:
        l=bpy.data.lights.new("sun","SUN"); l.energy=sun; l.angle=math.radians(ang); l.color=col; o=bpy.data.objects.new("sun",l); a,e=math.radians(sun_az),math.radians(sun_el); d=V((math.sin(a)*math.cos(e),math.cos(a)*math.cos(e),math.sin(e))); o.rotation_euler=(-d).to_track_quat("-Z","Y").to_euler(); bpy.context.scene.collection.objects.link(o); return o
def camera(p,tgt,lens=35,fstop=None,focus=None,roll=0):
    c=bpy.data.cameras.new("cam"); o=bpy.data.objects.new("cam",c); bpy.context.scene.collection.objects.link(o); bpy.context.scene.camera=o; aim(o,p,tgt,roll); c.lens=lens; c.clip_end=3000; c.clip_start=.02
    if fstop: c.dof.use_dof=True; c.dof.aperture_fstop=fstop; c.dof.focus_distance=focus or (V(tgt)-V(p)).length
    return o
def aim(o,p,tgt,roll=0):
    from mathutils import Quaternion
    o.location=p; q=(V(tgt)-V(p)).to_track_quat("-Z","Y"); o.rotation_mode="QUATERNION"; o.rotation_quaternion=q@Quaternion((0,0,1),math.radians(roll))
def haze(size=300,dens=.0016,z=0,h=60,col=(1,.93,.82)):
    o=box("haze",-size,size,-size,size,z-1,h,None,0); m=N("haze"); v=m.a("VolumePrincipled"); v.inputs["Density"].default_value=dens; v.inputs["Color"].default_value=(*col,1); v.inputs["Anisotropy"].default_value=.45; m.l(v.outputs[0],m.o.inputs[1]); o.data.materials.append(m.m); return o
# ============================================================ sculpture, garden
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
    file=next((f"{d}/{name}.glb" for d in GLB if os.path.exists(f"{d}/{name}.glb")),None)
    if not file:
        print("STEP MISSING",name); H=h or w*.6; o=lathe(name,[(0,0),(.25*H,0),(.25*H,.1*H),(.1*H,.2*H),(.3*H,.6*H),(.2*H,.9*H),(.28*H,H),(0,H)],mat,24,lib=True); o["size"]=[w or .6*H,.6*H,H]; SC[k]=o; return o
    b=set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=file); O=[o for o in bpy.data.objects if o not in b]; ms=[o for o in O if o.type=="MESH"]; bpy.context.view_layer.update(); o=ms[0]; m=o.data.copy(); mat=tex(texof(m)) if tex else mat; m.transform(o.matrix_world); [bpy.data.objects.remove(x) for x in O]
    m.transform(M.Rotation(up,4,"X")@M.Rotation(rot,4,"Z")); m.materials.clear(); m.materials.append(mat); bm=bmesh.new(); bm.from_mesh(m); bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=2e-5)
    if cut: [bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],plane_co=c,plane_no=n,clear_outer=True) for c,n in cut]
    bm.to_mesh(m); bm.free(); import numpy as np; a=np.empty(len(m.vertices)*3); m.vertices.foreach_get("co",a); a=a.reshape(-1,3); lo,hi=np.percentile(a,.02,0),np.percentile(a,99.98,0); s=h/(hi[2]-lo[2]) if h else w/(hi[0]-lo[0]); m.transform(M.Scale(s,4)@M.Translation((-(lo[0]+hi[0])/2,-(lo[1]+hi[1])/2,-lo[2]))); m.shade_smooth(); m.update(); q=bpy.data.objects.new(name,m); hidden(q); SC[k]=q; q["size"]=[float(x*s) for x in hi-lo]; print(name,"size",[round(x,2) for x in q["size"]],len(m.polygons)); return q
def tf(o,loc=(0,0,0),rot=(0,0,0),s=1):
    from mathutils import Euler
    q=o.copy(); q.data=o.data.copy(); q.data.transform(M.LocRotScale(V(loc),Euler(rot),V((s,)*3))); hidden(q); return q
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
def dome(p,r,h,n=1500,c="topiary",full=False,mat=None):
    v=[];f=[];k=28;m=12
    for j in range(m+1):
        t=(-1 if full else 0)*pi/2+j/m*(pi/2)*(2 if full else 1)
        for i in range(k): a=2*pi*i/k; q=1+.05*noise.noise(V((math.cos(a)*2+p[0],math.sin(a)*2,t*2+p[2]))); v.append((r*math.cos(t)*math.cos(a)*q,r*math.cos(t)*math.sin(a)*q,h*math.sin(t)*q))
    for j in range(m): f+=[(j*k+i,j*k+(i+1)%k,(j+1)*k+(i+1)%k,(j+1)*k+i) for i in range(k)]
    f.append(tuple(range(k))[::-1]); o=mesh("dome",v,f,mat or LV,60,c); o.location=p; sp=_lib("sp"+(mat or LV).name,lambda:sprig(mat or LV,"sp",11,.075,.026)); return scatter_leaves("d",o,sp,n,1.15,R.randint(0,999))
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
# ============================================================ European architecture
REC=[]
_l0=link
def link(o,c=None):
    r=_l0(o,c)
    for x in REC: x.append(o)
    return r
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
HEADS="doorhead"
def opening(cx,y,z,w,h,kind="arch",deep=.42):
    """Frame, leaves and head of one window; the wall has the hole."""
    r=w/2 if kind=="arch" else 0; la=_lib(f"lat{w}{h}{kind}",lambda:lattice(w,h+(r if r else 0))); inst(la,(cx,y+deep,z))
    if r: P=[(cx-w/2,y,z)]+[(cx-r*math.cos(a*pi/14),y,z+h+r*math.sin(a*pi/14)) for a in range(15)]+[(cx+w/2,y,z)]
    else: P=[(cx-w/2,y,z),(cx-w/2,y,z+h),(cx+w/2,y,z+h),(cx+w/2,y,z)]
    fr=[(-.02,.0),(-.02,-.07),(.05,-.11),(.10,-.09),(.16,-.13),(.22,-.10),(.24,.0)]
    sweep("fr",[(-a,b) for a,b in fr][::-1],P,MA,up=(0,1,0),smooth=50); box("sill",cx-w/2-.3,cx+w/2+.3,y-.20,y+.05,z-.16,z,MA,.03)
    if kind=="arch":
        if HEADS and any(os.path.exists(f"{d}/{HEADS}.glb") for d in GLB): k=_lib(f"key{w}",lambda:sculpt(HEADS,w=w*1.95,mat=MA)); inst(k,(cx,y-.10,z+h+r*.35))          # a sculpted head over the window
        else: inst(_lib("cartA",lambda:tf(shell("csA",.30,MA,9,190),(0,-.05,0))),(cx,y-.08,z+h+r))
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
# ============================================================ Chinese timber architecture (Qing official style)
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