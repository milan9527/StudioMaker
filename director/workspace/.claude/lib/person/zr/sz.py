"""sz.py ACT frame OUT.jpg : the hand on the sword, from his left, front-left, front, above"""
import sys; A=sys.argv[1:]; sys.argv=["x"]; exec(open("prev.py").read().split('if __name__')[0]); z=np.load(A[0]); f=int(A[1]); G=z["G"][f].astype(float); M=z["sword"][f].astype(float); S=np.load(Z3+"sword.npz"); _s=skin
for k,c in(("bronze",(.75,.6,.25)),("lacquer",(.12,.1,.1)),("grip",(.35,.2,.16)),("jade",(.75,.85,.7))): OB.append(("sw_"+k,S[k+"_v"].astype(float),S[k+"_f"],c))
def skin(nm,V,G): return V@M[:3,:3].T+M[:3,3] if nm.startswith("sw_") else _s(nm,V,G)
exec(open("gz.py").read().split("def up(")[1].join(["def up(",""]).split("for f in map")[0]) if 0 else None
c=M[:3,3]+M[:3,0]*.10; OB[:]=[o for o in OB if o[0].startswith(("sw_","handL"))]; r=[pic(G,a,W=330,H=330,ce=c,hi=h) for a,h in((90,.26),(45,.26),(5,.26),(-45,.26),(-80,.26),(150,.26))]
Image.fromarray(np.concatenate([np.concatenate(r[:3],1),np.concatenate(r[3:],1)],0)).save(A[2],quality=90)
