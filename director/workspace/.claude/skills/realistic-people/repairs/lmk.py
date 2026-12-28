# landmarks of pictures: eye height/width, cheek widths, relative to the distance between the eye centres and face height
import sys, os, numpy as np; sys.path.insert(0,"/mnt/work/tools/human/studiomaker/human"); sys.argv=[sys.argv[0]]+sys.argv[1:]
from PIL import Image; import lm
for f in sys.argv[1:]:
    im=Image.open(f).convert("RGB"); L=lm.detect(im); c=L[:,:2].mean(0); h=(L[:,1].max()-L[:,1].min())*.85; b=[c[0]-h,c[1]-h,c[0]+h,c[1]+h]; k=1024/(2*h); L2=lm.detect(im.transform((1024,1024),Image.EXTENT,b,Image.BICUBIC)); L=np.c_[L2[:,0]/k+b[0],L2[:,1]/k+b[1]]
    d=lambda i,j: np.hypot(*(L[i]-L[j])); er,el=(L[33]+L[133])/2,(L[263]+L[362])/2; I=np.hypot(*(er-el)); m=(L[61]+L[291])/2; e=(er+el)/2
    eh=(d(159,145)+d(386,374))/2; ew=(d(33,133)+d(263,362))/2
    print(os.path.basename(f), "| eye height/IOD %.3f width/IOD %.3f open %.3f | eyes-mouth %.3f eyes-chin %.3f | width at cheek %.3f mouth level %.3f jaw %.3f | brow-eye %.3f mouth w %.3f lip gap %.4f"%(eh/I,ew/I,eh/ew,(m-e)[1]/I,(L[152]-e)[1]/I,d(234,454)/I,d(58,288)/I,d(172,397)/I,((L[105]+L[334])/2-(L[159]+L[386])/2)[1]/-I,d(61,291)/I,d(13,14)/I),flush=True)
    np.save("work/lm_"+os.path.basename(f)[:-4]+".npy",L)
