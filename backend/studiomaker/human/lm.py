import sys,numpy as np,json
from PIL import Image, ImageDraw
import mediapipe as mp; from mediapipe.tasks import python as P; from mediapipe.tasks.python import vision as V
D=V.FaceLandmarker.create_from_options(V.FaceLandmarkerOptions(base_options=P.BaseOptions(model_asset_path=__import__("os").environ["HUMAN_TASKS"]+"/face_landmarker.task"),num_faces=1,output_face_blendshapes=True,min_face_detection_confidence=.2))
def detect(im):
    r=D.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=np.array(im.convert("RGB")))); 
    if not r.face_landmarks: return None
    return np.array([[p.x*im.width,p.y*im.height,p.z*im.width] for p in r.face_landmarks[0]])
if __name__=="__main__":
    f,o=sys.argv[1:3]; im=Image.open(f).convert("RGB"); L=detect(im)
    # again on the face alone, larger, which is more exact
    c=L[:,:2].mean(0); h=(L[:,1].max()-L[:,1].min())*.85; b=[c[0]-h,c[1]-h,c[0]+h,c[1]+h]; k=1024/(2*h); q=im.transform((1024,1024),Image.EXTENT,b,Image.BICUBIC); L2=detect(q); L=np.c_[L2[:,0]/k+b[0],L2[:,1]/k+b[1],L2[:,2]/k]; np.save(o+".npy",L)
    d=ImageDraw.Draw(q); [d.ellipse((x-1.6,y-1.6,x+1.6,y+1.6),fill=(0,255,0)) for x,y in L2[:,:2]]; q.save(o+".jpg",quality=92); print(L.shape,b)
