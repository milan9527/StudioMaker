"""Lips by syllable: what is said (words with times) gives the shapes, the recording gives how far they open."""
import numpy as np
V={"a":(.85,.30,0),"o":(.50,0,.60),"e":(.42,.25,.05),"i":(.16,.70,0),"u":(.18,0,.90),"v":(.14,0,.85),"E":(.36,.50,0),"n":(.12,.30,0),"N":(.24,.22,.05),"I":(.12,.35,.08),"U":(.26,0,.60)}
F={"a":"a","o":"o","e":"e","i":"i","u":"u","v":"v","ai":"aE","ei":"Ei","ao":"aU","ou":"oU","an":"an","en":"en","ang":"aN","eng":"eN","ong":"uN","ia":"ia","ie":"iE","iao":"iaU","iu":"ioU","ian":"iEn","in":"in","iang":"iaN","ing":"iN","iong":"vuN","ua":"ua","uo":"uo","uai":"uaE","ui":"uEi","uan":"uan","un":"uen","uang":"uaN","ue":"vE","ve":"vE","van":"vEn","vn":"vn","er":"eI"}
I={"b":"m","p":"m","m":"m","f":"f","d":"t","t":"t","n":"t","l":"t","g":"k","k":"k","h":"k","zh":"S","ch":"S","sh":"S","r":"S","z":"s","c":"s","s":"s","j":"x","q":"x","x":"x"}
def parts(p):
    p=p.rstrip("012345"); ini=next((i for i in("zh","ch","sh") if p.startswith(i)),p[0] if p[0] in "bpmfdtnlgkhrzcsjqx" else ""); f=p[len(ini):]
    if not ini:
        if p[0]=="y": f={"yi":"i","yin":"in","ying":"ing","yu":"v","yue":"ve","yuan":"van","yun":"vn","you":"iu","yong":"iong"}.get(p,"i"+p[1:])
        elif p[0]=="w": f={"wu":"u","wei":"ui","wen":"un","weng":"ueng"}.get(p,"u"+p[1:])
    elif ini in "jqx" and f.startswith("u"): f="v"+f[1:]
    if ini in("zh","ch","sh","r","z","c","s") and f=="i": return ini,"I"
    return ini,F.get(f,"".join(c for c in f if c in V) or "e")
def tracks(words,t,loud):
    """words: [character, start, end, .., pinyin] with times already on the clock t; loud: 0..1 on the same clock."""
    K=[]          # time, jaw, wide, round, lips closed, lip under the teeth, hiss
    for w in words:
        a,b=w[1],min(w[2],w[1]+.42); ini,fin=parts(w[-1]); d=b-a; c=I.get(ini); v0=a+(.32*d if c else .08*d); f0=V[fin[0]]
        if c=="m": K+=[(a-.045,.02,.2,.1,.8,0),(a+.012,0,.2,.1,1,0)]
        elif c=="f": K.append((a+.015,.05,.25,0,0,1))
        elif c=="t": K.append((a+.01,.15,.30*(1-f0[2]),f0[2]*.6,0,0))
        elif c=="k": K.append((a+.01,.17,f0[1]*.7,f0[2]*.7,0,0))
        elif c=="S": K.append((a+.02,.08,.1,.48,0,0))
        elif c=="s": K.append((a+.02,.05,.5*(1-f0[2]),f0[2]*.6,0,0))
        elif c=="x": K.append((a+.02,.07,.6*(1-f0[2]),f0[2]*.7,0,0))
        wt=np.array([1.5 if x in "aoeE" else 1. for x in fin]); e=np.r_[0,np.cumsum(wt)]/wt.sum()
        for i,x in enumerate(fin): K.append((v0+(b-v0)*(e[i]+e[i+1])/2,*V[x],0,0))
    K.sort(); ks=[]; 
    for k in K:
        if ks and k[0]-ks[-1][0]>.26: ks+=[(ks[-1][0]+.10,.03,.2,.05,0,0),(k[0]-.09,.05,.2,.05,0,0)]
        if ks and k[0]<=ks[-1][0]: k=(ks[-1][0]+.012,*k[1:])
        ks.append(k)
    ks=[(ks[0][0]-.12,0,.2,0,0,0)]+ks+[(ks[-1][0]+.16,0,.2,0,0,0)]; q=np.array(ks); r=[np.interp(t,q[:,0],q[:,i]) for i in range(1,6)]; k3=np.array([.22,.56,.22]); r=[np.convolve(np.pad(x,1,"edge"),k3,"valid") for x in r]
    jaw,wide,rnd,shut,teeth=r; jaw=jaw*(.62+.48*loud)*np.clip(1-shut*1.1,0,1); on=np.clip(jaw*6+rnd*2+shut,0,1)
    T={"jawOpen":jaw*.64,"mouthFunnel":rnd*(.14+.34*np.clip(jaw*2,0,1)),"mouthPucker":rnd*.50*on,"mouthRollLower":teeth*.42+shut*.08,"mouthRollUpper":shut*.10,"mouthShrugLower":teeth*.10}
    for s in "LR": T["mouthStretch_"+s]=wide*.30*on; T["mouthLowerDown_"+s]=np.clip(jaw*.34+wide*.14*on-teeth*.2,0,1); T["mouthUpperUp_"+s]=jaw*.17+teeth*.08; T["mouthPress_"+s]=shut*.30; T["mouthSmile_"+s]=wide*.05*on
    return T,jaw
