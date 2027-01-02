"""mh.py : the hands out of MHR. hand(pose dict, identity, side) -> points (m), joints"""
import sys,numpy as np,torch; sys.path.insert(0,"/home/ec2-user/lab/mhr/pkg"); torch.set_num_threads(6)
from mhr import MHR
M=MHR.from_files(folder="/home/ec2-user/lab/mhr/assets",device="cpu",lod=0); R=np.load("/home/ec2-user/lab/mhr/assets/rig.npz"); PN=[str(x) for x in R["parameter_names"]]; JN=[str(x) for x in R["joint_names"]]; L=np.load("/home/ec2-user/lab/mhr/assets/lod0.npz"); F=L["faces"]; SI,SW=L["skin_indices"],L["skin_weights"]
def run(pose={},ident=None,cor=True):
    p=torch.zeros(1,204); [p.__setitem__((0,PN.index(k)),float(v)) for k,v in pose.items()]; i=torch.zeros(1,45)
    for k,v in (ident or {}).items(): i[0,k]=v
    with torch.no_grad(): v,s=M(i,p,None,apply_correctives=cor)
    return v[0].numpy()/100,s[0].numpy()[:,:3]/100
def part(side): 
    J=[j for j,n in enumerate(JN) if n.startswith(side+"_") and any(t in n for t in("wrist","thumb","index","middle","ring","pinky"))]; n=int(SI.max(1).max() if SI.ndim>1 else 0); w=np.zeros(len(L["base_shape"]))
    if SI.ndim==2: w=(np.isin(SI,J)*SW).sum(1)
    return J,w
