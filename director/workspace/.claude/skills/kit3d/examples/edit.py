"""Cut, captions, sound. python edit.py [preview]"""
import sys,os,subprocess,glob,wave; os.environ.setdefault("MEDIA_BUCKET","x"); import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter; from multiprocessing import Pool; import imageio_ffmpeg
from studiomaker import music,synth
FF=imageio_ffmpeg.get_ffmpeg_exe(); FPS=24; W,H=1920,1080; RATE=48000; SR="/usr/share/fonts/google-noto-cjk/"
def font(sz,b=False): return ImageFont.truetype(FB if b else FR,sz,index=2)
FR=[f for f in glob.glob("/usr/share/fonts/**/NotoSansCJK-Regular*",recursive=True)]; FR=(glob.glob("/usr/share/fonts/**/NotoSerifCJK-Regular*",recursive=True) or FR or glob.glob("/usr/share/fonts/**/NotoSansCJK*",recursive=True))[0]; FB=(glob.glob("/usr/share/fonts/**/NotoSerifCJK-Bold.*",recursive=True) or glob.glob("/usr/share/fonts/**/NotoSansCJK-Bold.*",recursive=True) or [FR])[0]
Zn=[("z01","子 鼠","原件现藏 中国国家博物馆"),("z02","丑 牛","原件现藏 保利艺术博物馆"),("z03","寅 虎","原件现藏 保利艺术博物馆"),("z04","卯 兔","原件现藏 中国国家博物馆"),("z05","辰 龙","原件未归 · 参照陈列复制件复原"),("z06","巳 蛇","原件下落不明 · 参照陈列复制件复原"),("z07","午 马","原件已归藏 圆明园"),("z08","未 羊","原件下落不明 · 参照陈列复制件复原"),("z09","申 猴","原件现藏 保利艺术博物馆"),("z10","酉 鸡","原件下落不明 · 推定复原"),("z11","戌 狗","原件下落不明 · 推定复原"),("z12","亥 猪","原件现藏 保利艺术博物馆")]
# shot, seconds shown, dissolve into it
T=[("plate",5.6,0),("s01",6.4,1.3),("s02",7.0,.5),("s06",4.6,.4),("s03",6.0,.4),("s04",4.2,.4),("s05",6.6,.4),("s07",8.2,.5),("s08",6.6,.5),("s09",7.2,.9)]+[(z[0],1.7,0 if i else .5) for i,z in enumerate(Zn)]+[("s11",5.0,.4),("s12",6.4,.4),("s13",7.6,1.0),("s14",5.4,.5),("s15",5.0,1.0),("photo",7.4,1.6),("end",3.2,1.2)]
t=0; TL=[]
for n,d,x in T: t0=t-x; TL.append((n,t0,d,x)); t=t0+d
END=t; AT={n:a for n,a,_,_ in TL}
V=[("n00",.7),("n01",AT["s01"]+1.25),("n02",AT["s02"]+.75),("n03",AT["s03"]+.35),("n04",AT["s05"]+.5),("n05",AT["s07"]+.4),("n06",AT["s08"]+1.5),("n07",AT["s09"]+1.4),("n09a",AT["s11"]+.5),("n09b",AT["s12"]+.5),("n10",AT["s13"]+.6),("n11",AT["s15"]+.9),("n12",AT["photo"]+2.6)]
from script import L; TX=dict(L); TX["n09a"]="每到一个时辰，便有一首吐水。"; TX["n09b"]="正午时分，十二首齐喷。"; TX["n11"]="一八六〇年，大火烧了三天三夜。"
LAB={"plate":"底本　清乾隆《西洋楼铜版画》第十五幅《大水法正面》　1786 年刊成","s02":"大水法","s07":"远瀛观　依 1786 年铜版画与 1870 年代奥尔末照片复原","s09":"海晏堂西面　依《西洋楼铜版画》第十幅复原","s13":"方壶胜境　依 1744 年绢本《圆明园四十景图》复原","photo":"远瀛观残迹　恩斯特·奥尔末摄　1870 年代"}
def rd(p): 
    b=subprocess.run([FF,"-v","error","-i",p,"-ac","1","-ar",str(RATE),"-f","f32le","-"],capture_output=True).stdout; return np.frombuffer(b,np.float32).copy()
def gaps(x,mn=.16):
    e=np.sqrt(np.convolve(x**2,np.ones(960)/960,"same")); q=e<.012; o=[];i=0
    while i<len(q):
        if q[i]:
            j=i
            while j<len(q) and q[j]: j+=1
            if j-i>mn*RATE: o.append((i,j))
            i=j
        else: i+=1
    return o
def voices():
    out=[]; S={n:rd(f"snd/{n}.wav") for n,_ in L}
    g=[x for x in gaps(S["n09"]) if x[0]>RATE*1.2 and x[1]<len(S["n09"])-RATE]; m=max(g,key=lambda x:x[1]-x[0]); S["n09a"]=S["n09"][:m[0]+2400]; S["n09b"]=S["n09"][m[1]-1200:]
    x=S["n08"]; g=[q for q in gaps(x,.10) if q[0]>4000 and q[1]<len(x)-4000]; g=sorted(sorted(g,key=lambda q:q[0]-q[1])[:11]); cut=[0]+[(a+b)//2 for a,b in g]+[len(x)]; print("names",len(cut)-1,[round((b-a)/RATE,2) for a,b in zip(cut,cut[1:])])
    for n,a in V: out.append((a,S[n],TX[n],n))
    for i,z in enumerate(Zn): s=x[cut[i]:cut[i+1]]; k=np.flatnonzero(abs(s)>.02); s=s[max(0,k[0]-1200):k[-1]+3000] if len(k) else s; out.append((AT[z[0]]+.42,s,None,"n08"))
    return sorted(out,key=lambda q:q[0])
def sound(VO):
    n=int(END*RATE); sp=np.zeros(n); 
    for a,s,_,_ in VO: i=int(a*RATE); s=s[:n-i]; sp[i:i+len(s)]+=s
    act=np.convolve((abs(sp)>.01).astype(float),np.ones(int(.35*RATE))/(.35*RATE),"same"); act=np.clip(act*3,0,1); act=np.convolve(act,np.hanning(int(.5*RATE))/np.hanning(int(.5*RATE)).sum(),"same")
    def seg(nm,a,b,sd,fi=1.5,fo=2.):
        m=music.compose(nm,b-a,sd).astype(float); k=min(len(m),n-int(a*RATE)); m=m[:k]; e=np.ones(k); e[:int(fi*RATE)]=np.linspace(0,1,int(fi*RATE))**1.5; e[-int(fo*RATE):]*=np.linspace(1,0,int(fo*RATE)); z=np.zeros((n,2)); z[int(a*RATE):int(a*RATE)+k]=m*e[:,None]; return z
    mu=seg("chinese",0,AT["s09"]+1.5,7,.8,2.5)*.95+seg("epic",AT["s09"]-1,AT["s15"]+1.5,11,2,3)*1.0+seg("sad",AT["s15"]-.5,END,5,2,3)*.9
    def amb(nm,a,b,g,sd=1,f=.6):
        s=synth.ambience(nm,b-a,sd).astype(float); i=int(a*RATE); s=s[:n-i]; k=int(f*RATE); s[:k]*=np.linspace(0,1,k)[:,None]; s[-k:]*=np.linspace(1,0,k)[:,None]; z=np.zeros((n,2)); z[i:i+len(s)]=s*g; return z
    A=np.zeros((n,2)); G=dict(s01=.35,s02=.55,s06=1.,s03=1.1,s04=1.25,s05=.9,s07=.25,s08=.2,s09=.5,s11=1.,s12=1.05,s13=.22,s14=.15)
    for m,a,d,x in TL:
        if m in G: A+=amb("stream",max(0,a),min(END,a+d+.3),G[m]*.55,hash(m)%97 if 0 else len(m)+int(a),max(.3,x))
        if m in("s07","s08","s13","s14","plate"): A+=amb("birds",max(0,a),a+d,.5,3)
        if m[0]=="z": A+=amb("stream",a,a+d+.05,.22,4,.05)
    A+=amb("wind",AT["s15"],END,.8,2,1.5); duck=10**((-9.5*act)/20)
    mix=np.c_[sp,sp]*1.0+mu*(10**(-3/20))*duck[:,None]*.95+A*duck[:,None]**.6; mix*=.93/max(.93,abs(mix).max()); mix[-int(1.2*RATE):]*=np.linspace(1,0,int(1.2*RATE))[:,None]
    with wave.open("snd/mix.wav","wb") as f: f.setnchannels(2); f.setsampwidth(2); f.setframerate(RATE); f.writeframes((np.clip(mix,-1,1)*32767).astype("<i2").tobytes())
_pl=[None,None]
def cropf(im,cx,cy,w,ratio=16/9): h=w/ratio; return im.transform((W,H),Image.AFFINE,(w/W,0,cx-w/2,0,h/H,cy-h/2),Image.BICUBIC)
def ez(t): t=min(1,max(0,t)); return t*t*t*(t*(6*t-15)+10)
def pic(n,tt,d):
    """Picture of clip n at tt seconds."""
    if n=="plate":
        if _pl[0] is None: _pl[0]=Image.open("ref/hi/plate4k.jpg").convert("RGB")
        im=_pl[0]; u=ez((tt-1.0)/3.1); w=1250+(3840-1250)*u; a=(1920-260+90*min(1,tt/1.4),1000); cx=a[0]*(1-u)+1920*u; cy=a[1]*(1-u)+1080*u; w=min(w,2*min(cx,3840-cx),2*16/9*min(cy,2160-cy)); return cropf(im,cx,cy,w)
    if n=="photo":
        if _pl[1] is None: _pl[1]=Image.open("ref/hist/South_Side_of_Yuanyingguan_Ernst_Ohlmer_1870s.jpg").convert("RGB")
        im=_pl[1]; iw,ih=im.size; k=iw/1280; u=ez((tt-1.6)/4.6); w0=iw; cy0=(60+360)*k; w1=ih*16/9*1.04; w=w0+(w1-w0)*u; cy=cy0+(ih/2-cy0)*u; return cropf(im,iw/2,cy,w)
    if n=="end": return Image.new("RGB",(W,H),(8,8,9))
    N=len(glob.glob(f"fr/{n}/*.jpg")) or 1; i=min(N,int(tt*FPS)+1); p=f"fr/{n}/{i:04d}.jpg"
    if os.path.exists(p): return Image.open(p).convert("RGB")
    g=sorted(glob.glob(f"pv/{n}_*.jpg")); return Image.open(g[min(len(g)-1,int(tt/d*len(g)))]).convert("RGB").resize((W,H)) if g else Image.new("RGB",(W,H),(40,40,60))
def text(im,xy,s,f,fill=(255,255,255),anchor="mm",a=1.,sh=2,spacing=0):
    lay=Image.new("L",im.size,0); ImageDraw.Draw(lay).text(xy,s,font=f,fill=255,anchor=anchor); sd=lay.filter(ImageFilter.GaussianBlur(5)); im.paste((0,0,0),(sh,sh),sd.point(lambda v:int(min(255,v*1.7)*a*.75))); im.paste(fill,(0,0),lay.point(lambda v:int(v*a)))
def split(s):
    o=[];b=""
    for ch in s:
        b+=ch
        if ch in "，。；" and len(b)>=(9 if ch!="。" else 1): o.append(b.rstrip("，。；")); b=""
    if b: o.append(b)
    m=[]
    for x in o:
        if m and len(m[-1])+len(x)<15: m[-1]+="　"+x
        else: m.append(x)
    return m
def frame(i):
    t=i/FPS; c=[q for q in TL if q[1]<=t<q[1]+q[2]] or [TL[-1]]; n,a,d,x=c[-1]; im=pic(n,t-a,d)
    if len(c)>1 and x and t-a<x: m,b,e,_=c[-2]; w=(t-a)/x; w=w*w*(3-2*w); im=Image.blend(pic(m,t-b,e),im,w)
    if t<.6: im=Image.blend(Image.new("RGB",(W,H)),im,t/.6)
    for m,b,e,_ in c:
        z=[q for q in Zn if q[0]==m]
        if m in LAB: k=min(1,(t-b-.5)/.5,(b+min(e,5.2)-.4-t)/.5); k>0 and text(im,(72,70),LAB[m],font(30),(244,236,216),"lm",k)
        if z and m==n: k=min(1,(t-b)/.18); text(im,(110,H-330),z[0][1],font(92,True),(248,232,196),"lm",k); text(im,(114,H-256),z[0][2],font(28),(232,226,212),"lm",k)
        if m=="end": k=min(1,max(0,(t-b-1.0)/.7)); text(im,(W//2,H//2-40),"重现圆明园",font(104,True),(240,226,194),"mm",k); text(im,(W//2,H//2+62),"记住它的样子",font(38),(205,196,178),"mm",k)
    for s0,s1,s in SUB:
        if s0<=t<s1: text(im,(W//2,H-92),s,font(46,True),(255,255,255),"mm",min(1,(t-s0)/.12))
    text(im,(W-40,40),"AI 辅助三维复原",font(22),(235,235,235),"rm",.55); im.save(f"cut/{i:05d}.jpg",quality=94); return i
SUB=[]
def subs(VO):
    for a,s,x,n in VO:
        if not x: continue
        p=split(x); L_=len(s)/RATE; tot=sum(len(q)+1.5 for q in p); u=a
        for q in p: w=L_*(len(q)+1.5)/tot; SUB.append((u,u+w+(.25 if q is p[-1] else 0),q)); u+=w
if __name__=="__main__":
    VO=voices(); subs(VO); print("length",round(END,1)); [print(round(a,2),round(a+len(s)/RATE,2),n,x or "") for a,s,x,n in VO]; prev=len(sys.argv)>1
    ov=[(p[3],q[3]) for p,q in zip(VO,VO[1:]) if p[0]+len(p[1])/RATE>q[0]]; print("overlap",ov); sound(VO); os.makedirs("cut",exist_ok=True); [os.remove(f) for f in glob.glob("cut/*.jpg")]
    if prev and sys.argv[1]=="plan": sys.exit()
    with Pool(7) as p: list(p.imap_unordered(frame,range(int(END*FPS)),16))
    subprocess.run([FF,"-y","-v","error","-framerate",str(FPS),"-i","cut/%05d.jpg","-i","snd/mix.wav","-vf","noise=alls=2:allf=t,format=yuv420p","-c:v","libx264","-preset","medium","-crf","19","-maxrate","16M","-bufsize","32M","-c:a","aac","-b:a","192k","-af","loudnorm=I=-16:TP=-1.5:LRA=11","-ar","48000","-movflags","+faststart","-shortest","film.mp4"],check=True); print("DONE")
