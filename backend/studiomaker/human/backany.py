"""The painted back of any costume: brought onto the outline of the model, hair taken off the cloth, brightness of the front."""
import numpy as np,cv2; from PIL import Image; from scipy.ndimage import binary_dilation,gaussian_filter,binary_opening,label
fl=np.array(Image.open("in/hfull_flat.png").convert("RGB")).astype(float)/255; R=len(fl); im=np.array(Image.open("in/hfull_back_raw.png").convert("RGB").resize((R,R))).astype(float)/255
def out(a): bg=np.median(np.concatenate([a[:60].reshape(-1,3),a[:,:60].reshape(-1,3),a[:,-60:].reshape(-1,3)]),0); m=binary_opening(np.abs(a-bg).max(2)>.09,iterations=3); l,n=label(m); m=l==np.bincount(l.ravel())[1:].argmax()+1; y,x=np.where(m); return m,np.array([np.percentile(x,.2),np.percentile(y,.2),np.percentile(x,99.8),np.percentile(y,99.8)])
ma,a=out(fl); mb,b=out(im); print("outline",a.round(),b.round()); M=np.float32([[(a[2]-a[0])/(b[2]-b[0]),0,0],[0,(a[3]-a[1])/(b[3]-b[1]),0]]); M[0,2]=a[0]-b[0]*M[0,0]; M[1,2]=a[1]-b[1]*M[1,1]; im=cv2.warpAffine(im,M,(R,R),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE).clip(0,1); mb,b=out(im)
J=np.load("out/pose_hfull.npy")/2048.; J[:,0]=1-J[:,0]; yy,xx=np.mgrid[0:R,0:R]/float(R); sh,hip=J[[11,12],1].mean(),J[[23,24],1].mean(); cx=J[[11,12,23,24],0].mean(); w=abs(J[11,0]-J[12,0]); lum=im@[.3,.59,.11]; sat=im.max(2)-im.min(2)
hair=(lum<.24)&(sat<.12)&(np.abs(xx-cx)<w*.42)&(yy>sh-.06)&(yy<sh+(hip-sh)*.98); hair=binary_opening(hair,iterations=2); m=binary_dilation(hair,iterations=int(R*.006))
belt=np.zeros(R)          # rows that are dark from side to side are a belt and stay
for y in range(int(sh*R),int(hip*R)): k=mb[y]&(np.abs(xx[y]-cx)<w*.45)&(np.abs(xx[y]-cx)>w*.20); belt[y]=((lum[y][k]<.26)&((sat[y][k]>.13)|(yy[y][k]>sh+(hip-sh)*.74))).mean() if k.sum()>8 else 0
belt=binary_dilation(gaussian_filter(belt,2)>.55,iterations=int(R*.004)); m&=~belt[:,None]
o8=im.copy()
for y in range(R):
    if not m[y].any(): continue
    k=mb[y]&~m[y]&(np.abs(xx[y]-cx)<w*.40); k=k if k.sum()>8 else mb[y]&~m[y]; 
    if k.sum()>8: xs=np.flatnonzero(k); med=np.median(im[y][k],0); o8[y][m[y]]=med
s=gaussian_filter(m.astype(float),3)[...,None]; b2=gaussian_filter(o8,(4,2,0)); fin=np.where(m[...,None],b2,im*(1-s)+b2*s)
D=np.array(Image.open("in/hfull_design.png").convert("RGB").resize((R,R)))/255.; q=(yy>hip+.03)&(yy<hip+.17)&(np.abs(xx-.5)<w*.35)&mb; g=np.median(D[(yy>hip+.03)&(yy<hip+.17)&(np.abs(xx-(1-cx))<w*.35)],0)/np.median(fin[q],0); g=np.clip(g,.7,1.5); print("gain of the back",g.round(2)); sk=(fin[...,0]>fin[...,2]+.12)&(lum>.3); fin=np.where(sk[...,None],fin,fin*(1+(g-1)*np.clip((lum-.12)/.2,0,1)[...,None])); Image.fromarray((np.clip(fin,0,1)*255).astype(np.uint8)).save("in/hfull_back2.png"); Image.fromarray((np.clip(fin,0,1)*255).astype(np.uint8)).save("in/hfull_back.png")
