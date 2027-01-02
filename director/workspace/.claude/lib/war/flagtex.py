"""flagtex.py [out dir] : painted silk for the flags (PIL + numpy, on the host) -> tex/flag_NAME.png (RGBA, colour linear-ish sRGB, alpha = cloth)"""
import sys,os,numpy as np; from PIL import Image,ImageDraw,ImageFont,ImageFilter; from scipy import ndimage as nd
H_=os.path.dirname(os.path.abspath(__file__)); OUT=sys.argv[1] if len(sys.argv)>1 else H_+"/tex"; os.makedirs(OUT,exist_ok=True); LI=H_+"/font/wt021.ttf"
COL=dict(red=(128,20,16),black=(26,25,29),indigo=(22,31,52),yellow=(186,132,38),azure=(26,88,84),white=(206,198,180),cream=(222,210,182),gold=(190,146,66),ink=(20,17,16),darkred=(84,14,12))
def nz(w,h,s,seed,o=4):
    r=np.random.default_rng(seed); a=np.zeros((h,w)); k=1.
    for q in range(o): sg=s/2**q; n=nd.zoom(r.normal(size=(int(h/sg)+4,int(w/sg)+4)),(sg,sg),order=3)[:h,:w]; a+=n*k; k*=.55
    return a/a.std()
def text(w,h,t,box,seed,f=LI,wd=1.16):          # brush written sign: a little broader, edges dry, ink uneven
    x0,y0,x1,y1=box; S=512; I=Image.new("L",(S*2,S*2),0); d=ImageDraw.Draw(I); ft=ImageFont.truetype(f,S); b=d.textbbox((0,0),t,font=ft,stroke_width=7); d.text((60-b[0],60-b[1]),t,font=ft,fill=255,stroke_width=7); I=I.crop((60,60,60+b[2]-b[0],60+b[3]-b[1])).resize((x1-x0,y1-y0),3); M=np.zeros((h,w)); M[y0:y1,x0:x1]=np.asarray(I,float)/255; M=nd.gaussian_filter(M,1.6); n=nz(w,h,9,seed,3); g=nz(w,h,70,seed+1,3); st=nd.gaussian_filter(np.random.default_rng(seed+2).normal(size=(h,w)),(.8,14)); st/=st.std(); e=M+.055*n+.035*st; K=np.clip((e-.5)*9+.5,0,1)*(M>.02); dry=np.clip(.96-.10*np.clip(g,0,2)-.16*np.clip(st-1.1,0,2),0,1); return K*dry
def make(name,w,h,field,border=None,sign=None,signcol="cream",box=None,teeth=None,bw=.07,disc=None,stars=0,seed=1,taper=False,streaks=None,frayed=1.):
    """u to the right = away from the pole, v down"""
    yy,xx=np.mgrid[0:h,0:w]; c=np.array(COL[field],float)/255; X=np.ones((h,w,3))*c; al=np.ones((h,w)); px=min(w,h)
    if border:          # border on the three free sides, toothed
        b=bw*px; d=np.minimum(np.minimum(w-1-xx,yy),h-1-yy).astype(float); p=b*.0
        if taper: d=np.minimum(yy,h-1-yy)/h*px*(1-.95*xx/w)*.9; d=np.minimum(d,(w-xx)*.9)
        if teeth:
            s=np.where((w-1-xx)<np.minimum(yy,h-1-yy),yy,xx)
            if taper: s=xx
            tr=np.abs((s/teeth)%1-.5)*2; al=np.clip((d-b*.75*tr)*.8,0,1); edge=d<b*1.55
        else: edge=d<b
        X[edge]=np.array(COL[border],float)/255; sm=np.exp(-((d-(b*1.55 if teeth else b))/1.6)**2); X*=(1-.45*sm)[...,None]
    if disc: cx,cy,r=disc; q=np.hypot(xx/w-cx,(yy/h-cy)*h/w); k=np.clip((r-q)*w*.5,0,1); X=X*(1-k[...,None])+np.array(COL["cream"])/255*k[...,None]
    if streaks:
        for a,cl in streaks: k=np.clip((.5*bw*w-np.abs(xx-a*w))*.6,0,1)[...,None]; X=X*(1-k)+np.array(COL[cl])/255*k
    if sign:
        L=sign if len(sign)>1 else [sign]; n=len(L); x0,y0,x1,y1=box; hh=(y1-y0)/n
        for i,t in enumerate(L): k=text(w,h,t,(int(x0*w),int((y0+hh*(i+.04))*h),int(x1*w),int((y0+hh*(i+.96))*h)),seed*10+i)[...,None]; X=X*(1-k)+np.array(COL[signcol])/255*k
    if stars:          # a lodge of the heaven: stars joined by lines
        r=np.random.default_rng(seed+stars); I=Image.new("L",(w*2,h*2),0); d=ImageDraw.Draw(I); n=int(r.integers(4,8)); q=np.stack([np.linspace(.18,.82,n)+r.uniform(-.05,.05,n),.5+r.uniform(-.26,.26,n)],1)*[2*w,2*h]; d.line([tuple(a) for a in q],fill=190,width=int(px*.018)); R=px*.085
        for a in q: d.ellipse([a[0]-R,a[1]-R,a[0]+R,a[1]+R],fill=255)
        k=np.asarray(I.resize((w,h),3),float)[...,None]/255*.93; X=X*(1-k)+np.array(COL[signcol])/255*k
    # dye, sun, rain, folds of the chest it lay in
    X*=(1+.055*nz(w,h,px*.5,seed+5)+.035*nz(w,h,24,seed+6,3))[...,None]; fade=np.clip(.10*(xx/w)+.06*nz(w,h,px*.7,seed+7),0,.3)[...,None]; g=X.mean(-1,keepdims=True); X=X*(1-fade)+(g*.55+X*.45+.02)*fade; stn=np.clip(nz(w,h,px*.3,seed+8)-1.3,0,1)[...,None]; X*=1-.22*stn; X*=(1-.20*np.clip((yy/h-.86)/.14,0,1)*np.clip(1+.5*nz(w,h,40,seed+9),0,2))[...,None]; th=(1+.035*np.sin(yy*np.pi/1.5)*1)*(1+.03*np.sin(xx*np.pi/1.5)); X*=th[...,None]
    # worn edges: threads hang out, small holes and slits at the free end
    e=np.minimum(np.minimum((w-1-xx),yy),h-1-yy)/px; fr=nd.gaussian_filter(np.random.default_rng(seed+11).normal(size=(h,w)),(.7,9)); fr/=fr.std(); bite=np.clip(nz(w,h,38,seed+12,4)-.9,0,3)*.012*frayed
    if not(teeth and taper): al*=np.clip((e-bite-.004*frayed*np.abs(fr)*(xx>w*.5))*px*.9+.5,0,1)
    ho=nz(w,h,26,seed+13,2)+1.1*(xx/w)-4.15; al*=np.clip(1-np.clip(ho*6,0,1)*frayed,0,1)
    Image.fromarray((np.clip(np.concatenate([X,al[...,None]],-1),0,1)*255).astype(np.uint8),"RGBA").save(f"{OUT}/flag_{name}.png")
B=dict(w=768,h=1536,box=(.15,.28,.87,.66),teeth=64,bw=.085)
def all_():
    for i,(n,f,b,s,sc) in enumerate((("banner_cao","indigo","cream","曹","cream"),("banner_zhou","red","cream","周","cream"),("banner_huang","azure","cream","黃","cream"),("banner_shuai","yellow","darkred","帥","ink"),("banner_cao_red","darkred","gold","曹","gold"))): make(n,field=f,border=b,sign=s,signcol=sc,seed=20+i,**B)
    T=dict(w=1152,h=768,teeth=70,bw=.09,taper=True,box=(.07,.30,.33,.70))
    for i,(n,f,b,s,sc) in enumerate((("tri_huang","azure","cream","黃","cream"),("tri_cao","indigo","cream","曹","cream"),("tri_zhou","red","cream","周","cream"),("tri_red","red","gold",None,"gold"),("tri_black","black","cream",None,"gold"),("tri_ling","yellow","darkred","令","ink"))): make(n,field=f,border=b,sign=s,signcol=sc,seed=40+i,**T)
    for i,(f,a) in enumerate((("red","gold"),("indigo","cream"),("azure","gold"),("yellow","darkred"))): make("streamer_"+f,w=256,h=2432,field=f,border=None,streaks=((.10,a),(.90,a)),bw=.07,seed=60+i,frayed=1.2)
    for i,(n,f,b,sc) in enumerate((("altar_azure","azure","cream","cream"),("altar_black","black","cream","cream"),("altar_white","white","ink","ink"),("altar_red","red","cream","cream"))):
        for k in range(3): make(f"{n}{k}",w=720,h=504,field=f,border=b,signcol=sc,stars=k+1,teeth=48,bw=.085,seed=80+i*5+k)
    for k,s in enumerate("乾坤震巽"): make(f"altar_yellow{k}",w=720,h=504,field="yellow",border="darkred",sign=s,signcol="ink",box=(.28,.20,.66,.80),teeth=48,bw=.085,seed=110+k)
if __name__=="__main__":
    all_(); F=sorted(os.listdir(OUT)); im=Image.new("RGB",(960,620),(90,110,130)); x=y=0
    for f in F:
        i=Image.open(f"{OUT}/{f}"); i.thumbnail((118,150)); 
        if x+i.width>955: x=0; y+=154
        im.paste(i,(x,y),i); x+=i.width+4
    im.save("/tmp/n3.jpg",quality=88); print(len(F),sum(os.path.getsize(f"{OUT}/{f}") for f in F)/1e6)
