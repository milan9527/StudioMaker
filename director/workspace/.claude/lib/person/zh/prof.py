"""prof.py : breadth of every finger along its way in the photographs, as a share of the breadth at the middle joint"""
import numpy as np; s=open("hand4.py").read(); a=s.index("import sys"); pre=s[a:s.index("def fit(")]; exec(pre); g=nd.gaussian_filter; b=s.index("import mediapipe"); exec(s[b:s.index("PA,MA=fit")].replace("; PA,MA","")+"") if 0 else None
import mediapipe as mp; from mediapipe.tasks import python as MP; from mediapipe.tasks.python import vision as MV
def lms(im): D=MV.HandLandmarker.create_from_options(MV.HandLandmarkerOptions(base_options=MP.BaseOptions(model_asset_path="hd/hand_landmarker.task"),num_hands=1,min_hand_detection_confidence=.2)); r=D.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=np.ascontiguousarray(im.astype(np.uint8)))); return np.array([[p.x*im.shape[1],p.y*im.shape[0]] for p in r.hand_landmarks[0]])
for nm,p in(("back","base.png"),("palm","d/h7/p6.png")):
    A=np.asarray(Image.open(p).convert("RGB"),float); M=skinmask(A); L=lms(A)
    for i,f in enumerate(fing):
        q=[L[5+4*i+k] for k in range(4)]; e=walk(M,q[3],un(q[3]-q[2])); q[3]=e; w=[]; W0=None; len_=[np.linalg.norm(q[k+1]-q[k]) for k in range(3)]
        for k in range(3):
            u=un(q[k+1]-q[k]); m=np.array([-u[1],u[0]])
            for t in((.5,.6,.7,.8,.9) if k==0 else (0,.12,.25,.4,.55,.7,.85) if k==1 else (0,.12,.25,.4,.55,.7,.82,.92)): c=q[k]+(q[k+1]-q[k])*t; w.append((k+1,t,np.linalg.norm(walk(M,c,m,120)-walk(M,c,-m,120))))
        pk=max(x[2] for x in w if(x[0],x[1]) in((1,.9),(2,0),(2,.12))); print(nm,f,"lengths/pip",[round(l/pk,2) for l in len_]," ".join(f"{a}:{t:.2f}={x/pk:.2f}" for a,t,x in w))
