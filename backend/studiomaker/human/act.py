"""The performance of a dialogue: act.py scene.json folder. Writes for every person perf.json (face, head, eyes) and score.json (hands), and stage.json (cameras), and dialogue.wav."""
import sys,json,os,wave,numpy as np; from studiomaker import lipsync,narration; from pathlib import Path; from pypinyin import pinyin,Style; import mouth
S=json.load(open(sys.argv[1])); O=sys.argv[2]; FPS=24; L=S.get("lines",[]); V=Path(S["voice"]) if L else None; AL=json.load(open(S["align"])) if L else []; N=int(S["seconds"]*FPS); ts=np.arange(N)/FPS; clock=np.arange(-24,N)/FPS
def ez(ks,w=11):
    ks=sorted(ks); v=np.interp(clock,[k for k,_ in ks],[v for _,v in ks]); w|=1; k=np.hanning(w+2)[1:-1]; return np.convolve(np.pad(v,w//2,"edge"),k/k.sum(),"valid")[24:]
def pulse(cues,kind,w=11,up=.35,down=.45):
    """Something that comes, stays and goes, for every cue of a kind."""
    r=np.zeros(N)
    for c in cues:
        if c["do"]==kind: a,b,k=c["t"],c.get("until",c["t"]+.8),c.get("much",1.); r=r+ez([(-1,0),(a,0),(a+up,k),(max(b,a+up+.01),k),(max(b,a+up+.01)+down,0),(999,0)],w)
    return r
MOOD={"calm":dict(inner=.05,smile=.06,frown=0,squint=.03),"tender":dict(inner=.13,smile=.16,frown=0,squint=.06),"sad":dict(inner=.30,smile=0,frown=.07,squint=.05),"surprised":dict(inner=.22,smile=0,frown=0,squint=0),"happy":dict(inner=.05,smile=.30,frown=0,squint=.12)}
sound=np.zeros(int(S["seconds"]*48000)); talk={}
for i,l in enumerate(L):
    x=narration.read(V/f"{i}.wav",48000); a=int(l["t"]*48000); n=min(len(x),len(sound)-a); sound[a:a+n]+=x[:n]; l["end"]=l["t"]+len(x)/48000
with wave.open(O+"/dialogue.wav","wb") as f: f.setnchannels(1); f.setsampwidth(2); f.setframerate(48000); f.writeframes((np.clip(sound,-1,1)*32767).astype("<i2").tobytes())
for seed,(who,p) in enumerate(S["people"].items()):
    rng=np.random.default_rng(11+seed); T={}; words=[]; loud=np.zeros(N); cues=p.get("cues",[]); mine=[(i,l) for i,l in enumerate(L) if l["who"]==who]
    for i,l in mine:
        sh=np.array(lipsync.shapes(narration.read(V/f"{i}.wav",16000))); loud=np.maximum(loud,np.interp(ts-l["t"]+.02,np.arange(len(sh))/lipsync.FPS,sh[:,0],left=0,right=0)); al=AL[i]; py=[q[0] for q in pinyin("".join(c for c,_,_ in al),style=Style.TONE3)]
        for j,((c,a,b),y) in enumerate(zip(al,py)): st=max(a-.055,0); nx=al[j+1][1]-.055 if j+1<len(al) else a+.24; words.append([c,round(l["t"]+st-.03,3),round(l["t"]+min(nx,a+.30)-.03,3),1.0,y])
    if words: M,jaw=mouth.tracks(sorted(words,key=lambda w:w[1]),ts,loud); T.update(M)
    else: jaw=np.zeros(N); [T.__setitem__("mouthSmile_"+q,np.zeros(N)) for q in "LR"]
    # feelings: the mood of the person changes at given moments and stays
    ks=[(-1,p["moods"][0][1])]+[(t,m) for t,m in p["moods"]]
    def feel(key):
        q=[]; 
        for j,(t,m) in enumerate(ks): v=MOOD[m][key]; q+=[(t,q[-1][1] if q else v),(t+.7,v)]
        return ez(q,17)
    down,away,nodc,shut=pulse(cues,"down"),pulse(cues,"away"),pulse(cues,"nod",9,.18,.3),pulse(cues,"close",7,.22,.3); smile=pulse(cues,"smile",19,.8,1.0); up=p.get("level",0.)          # level: how much higher the eyes of the other are, degrees
    look0=ez([(-1,p.get("first_look",[0,0])[0]),(p.get("meets",-1),p.get("first_look",[0,0])[0]),(p.get("meets",-1)+.18,0),(999,0)],3); turn0=ez([(-1,p.get("first_turn",0)),(p.get("meets",-1)+.05,p.get("first_turn",0)),(p.get("meets",-1)+.75,0),(999,0)],15); drop0=ez([(-1,p.get("first_look",[0,0])[1]),(p.get("meets",-1),p.get("first_look",[0,0])[1]),(p.get("meets",-1)+.2,0),(999,0)],3)
    T["look_x"]=look0+away*-11+rng.normal(0,.10,N); T["look_z"]=-3.0+up*.45+drop0-10*down-3*away; T["nod"]=-up*.5+6*down+2.2*nodc+.35*loud+p.get("nod",0)+(-drop0*.35); T["turn"]=turn0+5*away; T["tilt"]=ez([(-1,p.get("tilt",0)),(999,p.get("tilt",0))])+ez([(-1,0)]+[(c["t"],c["much"]) for c in cues if c["do"]=="tilt"]+[(999,[c["much"] for c in cues if c["do"]=="tilt"][-1] if any(c["do"]=="tilt" for c in cues) else 0)],21); T["lean"]=np.full(N,1.2)+2.0*down
    bl=np.zeros(N); t=.7+rng.random(); marks=[]
    while t<S["seconds"]: marks.append(t); t+=2.0+rng.random()*2.6
    marks+=[c["t"]+.05 for c in cues if c["do"] in("down","away","blink")]+([p["meets"]+.08] if "meets" in p else []); marks=sorted(marks); marks=[m for j,m in enumerate(marks) if j==0 or m-marks[j-1]>.5]
    for b in marks: d=ts-b; bl=np.maximum(bl,np.where(d<0,np.clip(1+d/.075,0,1),np.clip(1-(d-.055)/.14,0,1)))
    lid=.03+.30*down+np.clip(-drop0/15,0,1)*.30+shut*1.16
    for q in "LR":
        T["eyeBlink_"+q]=np.maximum(bl*1.16,np.clip(lid,0,1.16)); T["browDown_"+q]=np.zeros(N); T["browInnerUp_"+q]=feel("inner")*p.get("brows",1.)+.03*loud+.06*down; T["browOuterUp_"+q]=np.zeros(N); T["eyeSquint_"+q]=feel("squint")+.08*smile; T["cheekSquint_"+q]=.04+.12*smile+feel("smile")*.2; T["mouthFrown_"+q]=feel("frown")*(1-loud); T["mouthSmile_"+q]=(np.array(T["mouthSmile_"+q])+feel("smile")*(1-.4*loud)+.26*smile)*np.clip(1-1.6*np.array(T.get("mouthPucker",0)),.15,1)
    for k in("x","y","heading","light"): T[k]=np.full(N,p.get("light",0.) if k=="light" else 0.)
    D=f"{O}/{who}"; os.makedirs(D,exist_ok=True); json.dump({"tracks":{k:[round(float(v),4) for v in x] for k,x in T.items()},"skip":int(p.get("skip",0)*FPS),"stand":p.get("stand",2.7),"soft":p.get("soft",20)},open(D+"/perf.json","w")); json.dump(p["score"],open(D+"/score.json","w")); print(who,N,"frames, jaw",jaw.max().round(2),"blinks",len(marks))
json.dump({"size":S["size"],"samples":S.get("samples",48),"frames":N,"people":[{"id":w,"place":p["place"]} for w,p in S["people"].items()],"shots":S["shots"]},open(O+"/stage.json","w"))
