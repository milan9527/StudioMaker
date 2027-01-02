import sys; sys.path.insert(0,"/home/ec2-user/lab/mhr"); from mh import *
with torch.no_grad(): v,s=M(torch.zeros(1,45),torch.zeros(1,204),None,apply_correctives=False)
np.savez("/home/ec2-user/lab/zr/rest.npz",q=s[0].numpy()[:,3:7].astype(float),p=s[0].numpy()[:,:3]/100)
