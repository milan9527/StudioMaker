"""mats.py : surfaces of the sets (procedural). M=Mats(lod); M('hull') -> Mat.  Everything wooden or of cloth can burn: object property "burnt" 0..1 (on the object or on the instancer),
"fire0" = where it starts in metres of the object; "lit" 0..1 lights lanterns and lamps. Needs the attributes g, pid, edge of geo.py."""
import bpy,numpy as np; from bk import Mat
class Mats:
    def __init__(s,lod=0,side="cao",tag=""): s.c={}; s.lod=lod; s.side=side; s.tag=tag
    def __call__(s,k):
        if k not in s.c: s.c[k]=getattr(s,k)(Mat(f"{k}.{s.side}{s.lod}{s.tag}"))
        return s.c[k]
    # ------------------------------------------------ helpers
    def prop(s,m,n,o=2):
        a=m.n("Attribute",o,attribute_name=n,attribute_type="OBJECT"); b=m.n("Attribute",o,attribute_name=n,attribute_type="INSTANCER"); return m.ma("MAXIMUM",a,b) if o==2 else m.vm("ADD",a,b)
    def P(s,m): return m.n("TexCoord",3)
    def finish(s,m,col,rough,h=None,dist=.001,burn=True,st=1.,metal=None,wet=True,shine=.5):
        """waterline, drips, char and embers over the surface"""
        P=s.P(m); z=m.n("SeparateXYZ",2,i_0=P)
        if wet:
            n=m.noise(P,2.1,3.); q=m.ramp(m.ma("ADD",z,m.ma("MULTIPLY",n,.34)),.34,.72,1.,0.); col=m.mix(m.ma("MULTIPLY",q,.72),col,m.mix(1.,col,(.34,.33,.27),"MULTIPLY")); rough=m.ma("MULTIPLY",rough,m.ma("SUBTRACT",1.,m.ma("MULTIPLY",q,.62))); al=m.ma("MULTIPLY",m.ramp(z,-.02,.22,1.,0.),m.ramp(m.noise(P,7.,4.),.38,.62)); col=m.mix(m.ma("MULTIPLY",al,.75),col,(.020,.026,.010))
        if burn:
            B=s.prop(m,"burnt"); F=s.prop(m,"fire0",1); d=m.ma("DIVIDE",m.vm("DISTANCE",P,F,out=1),30.); n1=m.noise(P,.55,5.,.6); f=m.ma("SUBTRACT",m.ma("SUBTRACT",m.ma("MULTIPLY",B,1.95),d),m.ma("MULTIPLY",n1,.42)); ch=m.ramp(f,-.02,.10); rim=m.ma("MULTIPLY",m.ramp(f,-.06,.02),m.ramp(f,.05,.17,1.,0.))
            pv=m.vm("MULTIPLY",m.at("g",1),(11.,34.,34.)); c1=m.n("TexVoronoi",0,i_0=pv,feature="DISTANCE_TO_EDGE"); cr=m.ramp(c1,.0,.10); ash=m.ramp(m.noise(P,5.,7.,.7),.56,.74); cc=m.mix(ash,m.mix(cr,(.0015,.0014,.0013),(.010,.0095,.009)),(.055,.058,.056)); col=m.mix(ch,col,cc); rough=m.ma("ADD",m.ma("MULTIPLY",rough,m.ma("SUBTRACT",1.,ch)),m.ma("MULTIPLY",ch,.62)); em=m.ma("MULTIPLY",rim,m.ma("MULTIPLY",m.ramp(m.noise(P,7.,6.,.7),.47,.66),m.ramp(c1,.0,.13,1.,.03))); m.set("Emission Color",(1.,.17,.022)); m.set("Emission Strength",m.ma("MULTIPLY",em,8.))
            if h is not None: h=m.ma("ADD",m.ma("MULTIPLY",h,m.ma("SUBTRACT",1.,ch)),m.ma("MULTIPLY",m.ma("MULTIPLY",cr,ch),3.))
        m.set("Base Color",col); m.set("Roughness",rough); m.set("Specular IOR Level",shine)
        if h is not None: m.set("Normal",m.bump(h,dist,st))
        return m
    def grain(s,m,dark,light,fine=1.,knots=True,rings=46.,cup=True):
        """colour and height of a plank"""
        g=m.at("g",1); pid=m.at("pid"); gx,gy,gz=[m.n("SeparateXYZ",i,i_0=g) for i in range(3)]; w=m.noise(m.vm("MULTIPLY",g,(.55,3.2,3.2)),1.,3.); rc=m.ma("ADD",m.ma("MULTIPLY",m.ma("ADD",gy,m.ma("MULTIPLY",gz,.7)),rings),m.ma("MULTIPLY",w,13.)); kn=None
        if knots and s.lod<2: v=m.n("TexVoronoi",0,i_0=m.vm("MULTIPLY",g,(.75,3.1,3.1)),i_Scale=1.,i_Randomness=1.); kn=m.ramp(v,.03,.26,1.,0.); rc=m.ma("ADD",rc,m.ma("MULTIPLY",kn,9.)); core=m.ramp(v,.030,.062,1.,0.)
        r=m.ma("ADD",m.ma("MULTIPLY",m.ma("SINE",rc),.5),.5); fb=m.noise(m.vm("MULTIPLY",g,(3.,75.,75.)),1.,4.,.62); t=m.ma("ADD",m.ma("MULTIPLY",r,.42),m.ma("MULTIPLY",fb,.58)); c=m.mix(m.ramp(t,.18,.82),dark,light); tone=m.ma("ADD",.72,m.ma("MULTIPLY",pid,.55)); c=m.mix(1.,c,m.n("CombineXYZ",0,i_0=tone,i_1=m.ma("MULTIPLY",tone,.985),i_2=m.ma("MULTIPLY",tone,.96)),"MULTIPLY"); ck=m.noise(m.vm("MULTIPLY",g,(.8,34.,34.)),1.,5.,.55); crack=m.ma("MULTIPLY",m.ramp(m.ma("ABSOLUTE",m.ma("SUBTRACT",ck,.5)),.004,.022,1.,0.),m.ramp(m.noise(m.vm("MULTIPLY",g,(1.3,5.,5.)),1.,2.),.50,.64)); c=m.mix(m.ma("MULTIPLY",crack,.85),c,(.010,.007,.005))
        if kn is not None: c=m.mix(m.ma("MULTIPLY",core,.8),c,(.028,.014,.007))
        h=m.ma("SUBTRACT",m.ma("ADD",m.ma("MULTIPLY",fb,.45),m.ma("MULTIPLY",r,.30)),m.ma("MULTIPLY",crack,1.5)); return c,h,fb,g,pid
    def weather(s,m,c,k=.5,top=.35,grey=(.19,.175,.155)):
        """grey of sun and rain, darker in the corners, streaks running down"""
        P=s.P(m); nz=m.n("SeparateXYZ",2,i_0=m.n("NewGeometry",1)); up=m.ramp(nz,.3,.9); n=m.noise(P,1.3,5.,.62); a=m.ma("MULTIPLY",m.ramp(n,.36,.70),m.ma("ADD",k,m.ma("MULTIPLY",up,top))); c=m.mix(a,c,m.mix(.35,grey,c)); st=m.noise(m.vm("MULTIPLY",P,(5.,5.,.32)),1.,5.,.6); c=m.mix(m.ma("MULTIPLY",m.ma("MULTIPLY",m.ramp(st,.52,.72),m.ma("SUBTRACT",1.,up)),.62),c,m.mix(1.,c,(.30,.26,.22),"MULTIPLY"))
        d=m.noise(P,.42,4.); return m.mix(m.ma("MULTIPLY",m.ramp(d,.50,.72),.45),c,m.mix(1.,c,(.42,.37,.32),"MULTIPLY"))
    def ao(s,m,c,d=.12,k=.75):
        if s.lod>0: return c
        a=m.n("AmbientOcclusion",1,samples=4,i_Distance=d); return m.mix(m.ma("MULTIPLY",m.ramp(a,.35,.95,1.,0.),k),c,m.mix(1.,c,(.20,.16,.13),"MULTIPLY"))
    def wood(s,m,dark,light,k=.5,top=.35,rough=.62,dist=.0012,wet=True,knots=True,grey=(.19,.175,.155),shine=.35,rings=46.):
        c,h,fb,g,pid=s.grain(m,dark,light,knots=knots,rings=rings); c=s.ao(m,s.weather(m,c,k,top,grey)); return s.finish(m,c,m.ma("ADD",rough-.12,m.ma("MULTIPLY",fb,.26)),h,dist,wet=wet,shine=shine)
    def paint(s,m,colr,dark=(.07,.038,.018),light=(.20,.115,.055),wear=.5,rough=.36,wet=True,shine=.5,dirt=.5):
        """lacquer or paint over wood, worn through on the edges"""
        c,h,fb,g,pid=s.grain(m,dark,light,knots=False); P=s.P(m); n=m.noise(P,5.,7.,.66); n2=m.noise(m.vm("MULTIPLY",g,(2.5,22.,22.)),1.,5.,.6); e=m.at("edge"); off=m.ramp(m.ma("ADD",m.ma("ADD",m.ma("MULTIPLY",n,.62),m.ma("MULTIPLY",n2,.38)),m.ma("MULTIPLY",e,.13)),.60-.10*wear,.625-.10*wear); q=m.noise(P,1.7,4.); pc=m.mix(m.ma("MULTIPLY",m.ramp(q,.35,.72),.55),colr,m.mix(1.,colr,(.48,.42,.40),"MULTIPLY")); c=m.mix(off,pc,c); c=s.ao(m,s.weather(m,c,.16*dirt*2,.25*dirt*2)); ht=m.ma("ADD",m.ma("MULTIPLY",h,.35),m.ma("MULTIPLY",m.ma("SUBTRACT",1.,off),.5)); r=m.ma("ADD",rough,m.ma("ADD",m.ma("MULTIPLY",off,.30),m.ma("MULTIPLY",m.ma("SUBTRACT",q,.5),.35))); return s.finish(m,c,r,ht,.0009,wet=wet,shine=shine)
    # ------------------------------------------------ ship
    def hull(s,m): return s.wood(m,(.040,.022,.011),(.165,.092,.045),.42,.3)
    def wale(s,m): return s.wood(m,(.026,.015,.008),(.100,.056,.028),.35,.3)
    def deck(s,m): return s.wood(m,(.070,.045,.026),(.235,.165,.105),.72,.25,.66,grey=(.255,.235,.205))
    def beamw(s,m): return s.wood(m,(.045,.025,.012),(.170,.098,.050),.45,.3)
    def newwood(s,m): return s.wood(m,(.120,.074,.036),(.330,.220,.122),.42,.15,.64,grey=(.30,.265,.22))
    def round(s,m): return s.wood(m,(.060,.036,.018),(.215,.135,.072),.5,.1,rings=14.)
    def tar(s,m): return s.finish(m,m.mix(m.noise(s.P(m),6.,4.),(.006,.005,.004),(.020,.016,.012)),.46,m.noise(s.P(m),22.,4.),.002)
    def red(s,m): return s.paint(m,(.165,.016,.010) if s.side=="cao" else (.215,.030,.011),wear=.5)
    def black(s,m): return s.paint(m,(.011,.0095,.009),wear=.42,rough=.30)
    def ochre(s,m): return s.paint(m,(.36,.175,.045),wear=.6,rough=.45)
    def _rope(s,m,tw):
        g=m.at("g",1); x,y=[m.n("SeparateXYZ",i,i_0=g) for i in(0,1)]; P=s.P(m); f=m.noise(m.vm("MULTIPLY",g,(40.,9.,1.)),1.,5.,.7); a=m.ma("SINE",m.ma("MULTIPLY",m.ma("ADD",m.ma("MULTIPLY",x,tw),m.ma("MULTIPLY",y,3.)),6.28318)); h=m.ma("ADD",m.ma("MULTIPLY",m.ma("ABSOLUTE",a),.8),m.ma("MULTIPLY",f,.5)); c=m.mix(f,(.085,.056,.030),(.30,.215,.120)); c=m.mix(m.ma("MULTIPLY",m.ramp(m.noise(P,1.5,4.),.4,.7),.6),c,m.mix(1.,c,(.42,.40,.38),"MULTIPLY")); c=m.mix(m.ramp(m.ma("ABSOLUTE",a),.0,.45,.75,0.),c,(.018,.012,.007)); return s.finish(m,c,.82,h,.0035 if tw<20 else .0012,shine=.25)
    def rope(s,m): return s._rope(m,42.)
    def rope1(s,m): return s._rope(m,9.)
    def iron(s,m,rust=.5,wet=False,burn=True,dist=.0016):
        """forged iron: hammer marks, scale, rust in the hollows, bare metal on the edges"""
        P=s.P(m); g=m.at("g",1); v=m.n("TexVoronoi",0,i_0=P,i_Scale=34.,feature="SMOOTH_F1",i_Smoothness=.55); ham=m.ramp(v,.0,.62); n=m.noise(P,11.,7.,.68); n2=m.noise(P,62.,5.,.7); r=m.ramp(m.ma("ADD",m.ma("MULTIPLY",n,.7),m.ma("MULTIPLY",n2,.3)),.50-.20*rust,.76-.20*rust); e=m.ma("MULTIPLY",m.at("edge"),m.ramp(n,.35,.6)); r=m.ma("MULTIPLY",r,m.ma("SUBTRACT",1.,m.ma("MULTIPLY",e,.7))); bc=m.mix(n2,(.055,.052,.050),(.16,.155,.15)); bc=m.mix(e,bc,(.38,.37,.36)); rc=m.mix(n2,(.034,.013,.007),(.140,.056,.024)); c=m.mix(r,bc,rc); m.set("Metallic",m.ma("SUBTRACT",1.,m.ma("MULTIPLY",r,.92))); return s.finish(m,c,m.ma("ADD",m.ma("MULTIPLY",r,.40),m.ma("ADD",.34,m.ma("MULTIPLY",n,.2))),m.ma("ADD",m.ma("MULTIPLY",ham,1.),m.ma("MULTIPLY",m.ma("MULTIPLY",n2,r),.55)),dist,burn=False,wet=wet)
    def nail(s,m): return s.iron(m,.75,True,dist=.0006)
    def blade(s,m): P=s.P(m); g=m.at("g",1); n=m.noise(m.vm("MULTIPLY",g,(6.,90.,90.)),1.,4.); q=m.noise(P,9.,6.,.65); st=m.ramp(q,.56,.70); m.set("Metallic",1.); return s.finish(m,m.mix(m.ma("MULTIPLY",st,.7),m.mix(n,(.36,.36,.37),(.52,.52,.53)),(.13,.075,.045)),m.ma("ADD",.22,m.ma("ADD",m.ma("MULTIPLY",n,.12),m.ma("MULTIPLY",st,.3))),n,.0002,burn=False,wet=False)
    def bronze(s,m,pat=.58,pol=(.34,.195,.080)):
        P=s.P(m); n=m.noise(P,7.,7.,.68); n2=m.noise(P,46.,5.,.7); a=m.n("AmbientOcclusion",1,samples=4,i_Distance=.018) if s.lod<1 else .8; hol=m.ramp(a,.45,.95,1.,0.); p=m.ramp(m.ma("ADD",m.ma("ADD",m.ma("MULTIPLY",n,.62),m.ma("MULTIPLY",n2,.30)),m.ma("MULTIPLY",hol,.35)),.66-.22*pat,.80-.22*pat); c=m.mix(n2,tuple(x*.55 for x in pol),pol); c=m.mix(m.ma("MULTIPLY",hol,.8),c,(.045,.024,.010)); c=m.mix(p,c,m.mix(n2,(.030,.062,.046),(.085,.165,.120))); m.set("Metallic",m.ma("SUBTRACT",1.,m.ma("MULTIPLY",p,.9))); return s.finish(m,c,m.ma("ADD",.27,m.ma("ADD",m.ma("MULTIPLY",p,.42),m.ma("MULTIPLY",n,.14))),m.ma("ADD",m.ma("MULTIPLY",n2,.4),m.ma("MULTIPLY",p,.5)),.0005,burn=False,wet=False)
    def gilt(s,m): return s.bronze(m,.05,(.80,.50,.17))
    def hide(s,m,c0=(.060,.034,.018),c1=(.215,.135,.075)):
        """raw oxhide: blotches of hair colour, pores, creases, darker round the edge"""
        P=s.P(m); g=m.at("g",1); n=m.noise(P,1.9,6.,.62,di=.6); n2=m.noise(P,13.,6.,.7); w=m.n("TexVoronoi",0,i_0=P,i_Scale=190.,feature="DISTANCE_TO_EDGE"); pr=m.ramp(w,.0,.09); cr=m.noise(P,6.,5.,.6,di=1.6); cf=m.ramp(m.ma("ABSOLUTE",m.ma("SUBTRACT",cr,.5)),.0,.045,1.,0.); c=m.mix(m.ramp(n,.34,.66),c0,c1); c=m.mix(m.ma("MULTIPLY",m.ramp(n2,.5,.72),.5),c,(.30,.215,.14)); c=m.mix(m.ma("MULTIPLY",cf,.6),c,tuple(x*.4 for x in c0)); c=s.weather(m,c,.12,.18); return s.finish(m,c,m.ma("ADD",.44,m.ma("MULTIPLY",n2,.24)),m.ma("ADD",m.ma("MULTIPLY",pr,.35),m.ma("SUBTRACT",m.ma("MULTIPLY",n2,.9),m.ma("MULTIPLY",cf,1.2))),.0016,shine=.4)
    def hidered(s,m): return s.hide(m,(.060,.010,.006),(.20,.035,.018))
    def _weave(s,m,c0,c1,sx,sy,dist=.002,tr=.25,rough=.72,tilt=0.,out=True):
        """plaited strips (bamboo, reed): over and under"""
        g=m.at("g",1); pid=m.at("pid"); gx,gy=[m.n("SeparateXYZ",i,i_0=g) for i in(0,1)]
        if tilt: k=.7071; gx,gy=m.ma("MULTIPLY",m.ma("ADD",gx,gy),k),m.ma("MULTIPLY",m.ma("SUBTRACT",gx,gy),k)
        u,v=m.ma("MULTIPLY",gx,sx),m.ma("MULTIPLY",gy,sy); iu,iv=m.ma("FLOOR",u),m.ma("FLOOR",v); fu,fv=m.ma("FRACT",u),m.ma("FRACT",v); par=m.ma("MODULO",m.ma("ADD",m.ma("ADD",iu,iv),40000.),2.); wa=lambda a,b:m.ma("MULTIPLY",m.ma("SINE",m.ma("MULTIPLY",a,3.14159)),m.ma("POWER",m.ma("SINE",m.ma("MULTIPLY",b,3.14159)),.35)); h=m.ma("ADD",m.ma("MULTIPLY",par,wa(fu,fv)),m.ma("MULTIPLY",m.ma("SUBTRACT",1.,par),wa(fv,fu))); rn=m.n("TexWhiteNoise",0,noise_dimensions="2D",i_Vector=m.n("CombineXYZ",0,i_0=m.ma("MULTIPLY",par,iv),i_1=m.ma("ADD",m.ma("MULTIPLY",m.ma("SUBTRACT",1.,par),iu),m.ma("MULTIPLY",par,7.3)))); P=s.P(m); n=m.noise(P,1.6,5.,.6); f=m.noise(m.vm("MULTIPLY",g,(90.,90.,90.)),1.,3.); c=m.mix(m.ma("ADD",m.ma("MULTIPLY",rn,.55),m.ma("MULTIPLY",f,.45)),c0,c1); c=m.mix(m.ramp(h,.0,.42,.85,0.),c,tuple(x*.14 for x in c0)); c=m.mix(m.ma("MULTIPLY",m.ramp(n,.42,.70),.55),c,m.mix(1.,c,(.45,.42,.38),"MULTIPLY")); c=s.weather(m,c,.10,.20,(.27,.25,.215)) if out else c; s.finish(m,c,rough,m.ma("ADD",h,m.ma("MULTIPLY",f,.2)),dist,shine=.3)
        if tr: m.set("Transmission Weight",0.); b=m.n("BsdfTranslucent",0,i_Color=c); x=m.n("MixShader",0,i_0=tr); q=x.node; m.link(m.b.outputs[0],q.inputs[1]); m.link(b,q.inputs[2]); m.out(x)
        return m
    def sail(s,m): return s._weave(m,(.155,.105,.055),(.36,.265,.150),34.,34.,.003,.18,tilt=1)
    def matting(s,m): return s._weave(m,(.120,.088,.050),(.315,.245,.150),30.,46.,.003,0.)
    def finemat(s,m): return s._weave(m,(.230,.170,.085),(.46,.365,.205),105.,210.,.0009,0.,.58,out=False)
    def bamboo(s,m):
        g=m.at("g",1); x=m.n("SeparateXYZ",0,i_0=g); pid=m.at("pid"); nd=m.ramp(m.ma("PINGPONG",m.ma("ADD",x,pid),.19),.0,.011,1.,0.); f=m.noise(m.vm("MULTIPLY",g,(2.,120.,120.)),1.,3.); c=m.mix(f,(.20,.135,.055),(.39,.285,.135)); c=m.mix(m.ma("MULTIPLY",pid,.5),c,(.17,.15,.075)); c=m.mix(nd,c,(.085,.055,.028)); return s.finish(m,s.weather(m,c,.25,.2),.48,m.ma("ADD",nd,m.ma("MULTIPLY",f,.15)),.003)
    def reed(s,m): g=m.at("g",1); pid=m.at("pid"); f=m.noise(m.vm("MULTIPLY",g,(5.,80.,80.)),1.,3.); c=m.mix(pid,(.16,.100,.042),(.47,.35,.185)); c=m.mix(m.ma("MULTIPLY",f,.4),c,(.11,.075,.035)); return s.finish(m,c,.66,f,.0006,shine=.3)
    def twig(s,m): return s.wood(m,(.030,.019,.012),(.120,.080,.050),.3,.2,.75,knots=False,rings=20.)
    def cloth(s,m,c0=(.135,.0075,.006),c1=(.275,.018,.011),thr=520.,tr=.30,sheen=.12,dirt=.75):
        """plain woven cloth"""
        g=m.at("g",1); gx,gy=[m.n("SeparateXYZ",i,i_0=g) for i in(0,1)]; w=m.ma("MULTIPLY",m.ma("SINE",m.ma("MULTIPLY",gx,thr*3.14159)),m.ma("SINE",m.ma("MULTIPLY",gy,thr*3.14159))); sl=m.noise(m.vm("MULTIPLY",g,(3.,160.,1.)),1.,4.); sl2=m.noise(m.vm("MULTIPLY",g,(160.,3.,1.)),1.,4.); t=m.ma("ADD",m.ma("MULTIPLY",sl,.5),m.ma("MULTIPLY",sl2,.5)); P=s.P(m); n=m.noise(P,1.4,6.,.6); c=m.mix(m.ramp(t,.3,.7),c0,c1); c=m.mix(m.ma("MULTIPLY",m.ramp(n,.40,.70),dirt),c,m.mix(1.,c,(.42,.34,.30),"MULTIPLY")); fd=m.ramp(m.noise(P,.9,6.,.65,di=.8),.50,.72); c=m.mix(m.ma("MULTIPLY",fd,dirt*.45),c,m.mix(1.,c,(1.25,2.3,2.6),"MULTIPLY")); m.set("Sheen Weight",sheen); m.set("Sheen Roughness",.4); m.set("Sheen Tint",(1.,.8,.75)); s.finish(m,c,.78,m.ma("ADD",m.ma("MULTIPLY",w,.4),m.ma("MULTIPLY",t,.8)),.0008,shine=.25); b=m.n("BsdfTranslucent",0,i_Color=c); x=m.n("MixShader",0,i_0=tr); q=x.node; m.link(m.b.outputs[0],q.inputs[1]); m.link(b,q.inputs[2]); m.out(x); return m
    def hemp(s,m): return s.cloth(m,(.20,.155,.105),(.36,.29,.205),300.,.2,.1)
    def silkred(s,m): return s.cloth(m,(.150,.010,.007),(.205,.016,.010),1400.,.12,.15,.3)
    def paper(s,m):
        """oiled silk of a lantern, lit from inside by "lit" """
        P=s.P(m); g=m.at("g",1); f=m.noise(m.vm("MULTIPLY",g,(60.,60.,60.)),1.,4.); L=s.prop(m,"lit"); m.set("Base Color",m.mix(f,(.42,.27,.13),(.60,.43,.24))); m.set("Roughness",.6); m.set("Emission Color",m.mix(f,(1.,.40,.105),(1.,.50,.16))); m.set("Emission Strength",m.ma("MULTIPLY",L,m.ma("MULTIPLY",m.ma("ADD",.8,m.ma("MULTIPLY",f,.9)),m.ramp(m.noise(P,1.5,3.),.25,.75,.45,1.9)))); return m
    def flame(s,m):
        """g.x = height in the flame 0..1, g.y = distance from the wick axis"""
        g=m.at("g",1); x=m.n("SeparateXYZ",0,i_0=g); L=s.prop(m,"lit"); fac=m.n("LayerWeight",1,i_Blend=.35); em=m.n("Emission",0,i_Color=m.mix(m.ramp(x,.0,.75),(1.,.50,.14),(1.,.34,.06)),i_Strength=m.ma("MULTIPLY",L,m.ma("MULTIPLY",m.ramp(x,-.02,.30,.10,1.),38.))); tr=m.n("BsdfTransparent",0); q=m.n("MixShader",0,i_0=m.ma("ADD",m.ma("MULTIPLY",m.ma("POWER",fac,1.6),.9),m.ramp(x,.0,.22,.35,0.),clamp=True)).node; m.link(em,q.inputs[1]); m.link(tr,q.inputs[2]); m.out(q.outputs[0]); return m
    def ember(s,m): P=s.P(m); n=m.noise(P,38.,5.,.7); c=m.n("TexVoronoi",0,i_0=P,i_Scale=55.,feature="DISTANCE_TO_EDGE"); L=s.prop(m,"lit"); m.set("Base Color",m.mix(n,(.008,.007,.006),(.10,.095,.09))); m.set("Roughness",.9); m.set("Emission Color",(1.,.15,.02)); m.set("Emission Strength",m.ma("MULTIPLY",L,m.ma("MULTIPLY",m.ramp(n,.42,.66),m.ramp(c,.0,.22,11.,.3)))); return m
    def tile(s,m): P=s.P(m); pid=m.at("pid"); n=m.noise(P,6.,6.,.65); n2=m.noise(P,60.,4.); c=m.mix(pid,(.052,.054,.056),(.135,.135,.130)); c=m.mix(m.ramp(n,.52,.70,0.,.75),c,(.060,.070,.030)); c=m.mix(m.ma("MULTIPLY",n2,.4),c,(.17,.165,.155)); return s.finish(m,c,.74,m.ma("ADD",n2,m.ma("MULTIPLY",n,.6)),.0015,wet=False)
    def stone(s,m): P=s.P(m); n=m.noise(P,3.,8.,.66); n2=m.noise(P,50.,5.,.7); v=m.n("TexVoronoi",0,i_0=P,i_Scale=90.); c=m.mix(n,(.11,.105,.095),(.27,.255,.23)); c=m.mix(m.ramp(v,.05,.20,.5,0.),c,(.06,.055,.05)); return s.finish(m,c,.8,m.ma("ADD",n2,n),.004,burn=False)
    def hair(s,m): m.set("Base Color",m.mix(m.at("pid"),(.10,.012,.008),(.26,.030,.016))); m.set("Roughness",.6); return m
    # ------------------------------------------------ small things
    def _clouds(s,m,P,sc=1.,w=.16):
        """drawn cloud scrolls: lines of equal height of a bent noise"""
        q=m.noise(P,sc*5.,2.2,.45,di=1.9); f=m.ma("ABSOLUTE",m.ma("SUBTRACT",m.ma("FRACT",m.ma("MULTIPLY",q,5.5)),.5)); return m.ma("MULTIPLY",m.ramp(f,w*.35,w*.75,1.,0.),m.ramp(m.noise(P,sc*2.,1.),.36,.44))
    def lacq(s,m,base=(.0085,.0065,.006),ink=(.165,.015,.008),sc=1.7,wear=.3):
        """deep polished lacquer with painted clouds, hair cracks, rubbed edges"""
        g=m.at("g",1); P=s.P(m); ln=s._clouds(m,P,sc,.12); n=m.noise(P,9.,6.,.65); e=m.at("edge"); rb=m.ramp(m.ma("ADD",n,m.ma("MULTIPLY",e,.14)),.70-.08*wear,.76-.08*wear); c=m.mix(m.ma("MULTIPLY",ln,.92),base,ink); c=m.mix(rb,c,(.085,.040,.020)); v=m.n("TexVoronoi",0,i_0=P,i_Scale=70.,feature="DISTANCE_TO_EDGE"); ck=m.ramp(v,.0,.012,1.,0.); c=m.mix(m.ma("MULTIPLY",ck,.35),c,(.03,.02,.015)); d=m.noise(P,3.,5.,.6); m.set("Coat Weight",.55); m.set("Coat Roughness",.10); return s.finish(m,c,m.ma("ADD",.20,m.ma("ADD",m.ma("MULTIPLY",d,.22),m.ma("MULTIPLY",rb,.3))),m.ma("ADD",m.ma("MULTIPLY",ln,.4),m.ma("MULTIPLY",ck,-.5)),.00025,burn=False,wet=False)
    def lacqred(s,m): return s.lacq(m,(.20,.014,.008),(.010,.007,.006),1.3)
    def lacqplain(s,m): return s.lacq(m,(.0085,.0065,.006),(.012,.008,.007))
    def lacqredplain(s,m): return s.lacq(m,(.21,.015,.008),(.18,.012,.007))
    def screen(s,m):
        """silk of the folding screen: dark ground, clouds and peaks in ochre and red"""
        P=s.P(m); g=m.at("g",1); a=m.ma("MULTIPLY",s._clouds(m,P,.8,.13),m.ramp(m.noise(P,1.1,2.),.44,.60)); b=m.ma("MULTIPLY",s._clouds(m,m.vm("ADD",P,(5.,3.,9.)),1.5,.10),.7); f=m.noise(m.vm("MULTIPLY",g,(300.,300.,1.)),1.,2.); n=m.noise(P,2.,6.,.6); c=m.mix(a,(.020,.009,.007),(.215,.105,.034)); c=m.mix(m.ma("MULTIPLY",b,.8),c,(.105,.012,.007)); c=m.mix(m.ma("MULTIPLY",n,.55),c,m.mix(1.,c,(.45,.42,.40),"MULTIPLY")); m.set("Sheen Weight",.15); return s.finish(m,c,.62,f,.0003,burn=False,wet=False,shine=.3)
    def jade(s,m): P=s.P(m); n=m.noise(P,16.,5.,.6,di=.5); m.set("Subsurface Weight",.35); m.set("Subsurface Radius",(.006,.010,.007)); return s.finish(m,m.mix(n,(.28,.36,.26),(.58,.62,.50)),.22,n,.0002,burn=False,wet=False)
    def feather(s,m): a=m.n("Attribute",2,attribute_name="tip"); q=m.n("Attribute",2,attribute_name="var"); c=m.mix(a,m.mix(q,(.56,.53,.47),(.80,.78,.73)),(.018,.016,.016)); m.set("Base Color",c); m.set("Roughness",.55); m.set("Sheen Weight",.2); m.set("Specular IOR Level",.3); b=m.n("BsdfTranslucent",0,i_Color=c); x=m.n("MixShader",0,i_0=.28); k=x.node; m.link(m.b.outputs[0],k.inputs[1]); m.link(b,k.inputs[2]); m.out(x); return m
    def cock(s,m): a=m.n("Attribute",2,attribute_name="tip"); q=m.n("Attribute",2,attribute_name="var"); c=m.mix(a,m.mix(q,(.23,.055,.012),(.34,.13,.03)),(.010,.016,.014)); m.set("Base Color",c); m.set("Roughness",.35); return m
    def quill(s,m): return s.finish(m,(.62,.56,.44),.35,None,burn=False,wet=False)
    def water(s,m): m.set("Base Color",(.9,.95,.95)); m.set("Transmission Weight",1.); m.set("Roughness",.0); m.set("IOR",1.333); m.set("Normal",m.bump(m.noise(s.P(m),16.,2.),.0016)); return m
    def wine(s,m): m.set("Base Color",(.55,.30,.08)); m.set("Transmission Weight",.9); m.set("Roughness",.02); m.set("IOR",1.34); return m
    def skin(s,m):
        """drum hide: taut, pale, darker where it is struck"""
        P=s.P(m); g=m.at("g",1); r=m.n("SeparateXYZ",0,i_0=g); n=m.noise(P,4.,6.,.62); c=m.mix(n,(.17,.115,.060),(.36,.27,.165)); v=m.noise(P,1.7,7.,.68,di=.8); c=m.mix(m.ma("MULTIPLY",m.ramp(v,.46,.62),.6),c,(.105,.066,.034)); c=m.mix(m.ramp(r,.05,.34,.7,0.),c,(.085,.052,.030)); b=m.n("BsdfTranslucent",0,i_Color=c); s.finish(m,c,.5,n,.0008,burn=False,wet=False); return m
    def cord(s,m): return s._rope(m,160.)
    def silkband(s,m): return s.cloth(m,(.009,.011,.022),(.014,.017,.032),1400.,.05,.06,.1)
    def silkgold(s,m): return s.cloth(m,(.24,.135,.030),(.31,.18,.045),1400.,.05,.4,.2)
    def clay(s,m): P=s.P(m); n=m.noise(P,7.,6.,.6); return s.finish(m,m.mix(n,(.10,.075,.055),(.19,.145,.10)),.68,m.noise(P,80.,3.),.0006,burn=False,wet=False)
    def slip(s,m): return s.wood(m,(.25,.17,.075),(.44,.33,.17),.1,.05,.5,.0004,wet=False,knots=False)
    def ink(s,m): return s.finish(m,(.008,.007,.007),.5,None,burn=False,wet=False)
    def copperlam(s,m): return s.bronze(m,.15,(.50,.26,.10))
    def lam(s,m): return s.iron(m,.22,False,dist=.0007)
