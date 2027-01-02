# joints with axes of the hanging hand (pose1.py), metres; and its parameters
import sys,json,re; sys.path.insert(0,"/home/ec2-user/lab/mhr"); from mh import *
src=open("/home/ec2-user/lab/mhr/pose1.py").read(); ID={40:2.2}; exec("REL="+re.search(r"REL=(dict\(.*?\))\n",src).group(1)); REL.update(json.loads(sys.argv[1])); p=torch.zeros(1,204); [p.__setitem__((0,PN.index("l_"+k)),float(v)) for k,v in REL.items()]; i=torch.zeros(1,45)
for k,v in ID.items(): i[0,k]=v
with torch.no_grad(): v,s=M(i,p,None,apply_correctives=True)
np.savez("relsk.npz",sk=s[0].numpy(),names=list(REL),val=list(REL.values())); z=np.load("/home/ec2-user/lab/mhr/poses.npz"); print("same as the hand:",np.abs(s[0].numpy()[:,:3]/100*1.06-z["jr"]).max())
