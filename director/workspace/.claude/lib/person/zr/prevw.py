import sys; A=sys.argv[1:]; sys.argv=["x"]; exec(open("prev.py").read().split('if __name__')[0]); from wear import Wear; w=Wear("rig.npz",Z3); z=np.load(A[0]); S=np.load(A[3]) if len(A)>3 else None; _sk=skin; CUR={}
def skin(nm,V,G): return w.thing(nm,G,CUR["th"]) if nm in w.V else S["skirt"][CUR["i"]] if nm=="skirt" and S is not None else _sk(nm,V,G)
n=np.linspace(z["lead"],len(z["G"])-1,6).astype(int) if A[2]=="a" else [int(x) for x in A[2].split(",")]; rows=[]
for an in(75,-20,160):
    r=[]
    for i in n: CUR.update(th=z["flap"][i],i=i); p=z["P"][i,0]; r.append(pic(z["G"][i].astype(float),an,W=165,H=300,ce=(p[0],p[1],.95)))
    rows.append(np.concatenate(r,1))
Image.fromarray(np.concatenate(rows,0)).save(A[1],quality=88)
