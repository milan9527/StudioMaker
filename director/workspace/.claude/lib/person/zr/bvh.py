import numpy as np
def read(f):
    """-> names, parents, rest offsets, world places (frames,joints,3) and axes (frames,joints,3,3), frames a second; units of the file"""
    L=open(f,errors="ignore").read().split("\n"); nm,par,off,ch,st=[],[],[],[],[]; i=0
    while not L[i].startswith("MOTION"):
        t=L[i].split(); i+=1
        if not t: continue
        if t[0] in("ROOT","JOINT","End"): nm.append(t[1] if t[0]!="End" else nm[-1]+"_end"); par.append(st[-1] if st else -1); st.append(len(nm)-1); off.append([0,0,0]); ch.append([])
        elif t[0]=="OFFSET": off[st[-1]]=[float(x) for x in t[1:4]]
        elif t[0]=="CHANNELS": ch[st[-1]]=t[2:]
        elif t[0]=="}": st.pop()
    n=int(L[i+1].split()[1]); dt=float(L[i+2].split()[-1]); M=np.array([l.split() for l in L[i+3:i+3+n] if l.strip()],float); off=np.array(off); N=len(M); P=np.zeros((N,len(nm),3)); R=np.tile(np.eye(3),(N,len(nm),1,1)); c=0
    def rot(a,d):
        a=np.radians(a); C,S=np.cos(a),np.sin(a); o=np.zeros((len(a),3,3)); x,y={"X":(1,2),"Y":(2,0),"Z":(0,1)}[a_]; o[:,d,d]=1; o[:,x,x]=C; o[:,y,y]=C; o[:,x,y]=-S; o[:,y,x]=S; return o
    for j in range(len(nm)):
        q=np.tile(np.eye(3),(N,1,1)); t=np.tile(off[j],(N,1)); tr=False
        for h in ch[j]:
            a_=h[0]; v=M[:,c]; c+=1
            if h.endswith("position"): t[:,"XYZ".index(a_)]=v if not tr else v; tr=True
            else: q=q@rot(v,"XYZ".index(a_))
        p=par[j]
        if p<0: P[:,j]=t; R[:,j]=q
        else: R[:,j]=R[:,p]@q; P[:,j]=P[:,p]+(R[:,p]@t[...,None])[...,0]
    return nm,par,off,P,R,1/dt
