"""Hands that do something: named poses of the fingers (degrees of bend at the three joints, spread) and the skin that follows. Pure numpy."""
import numpy as np
# thumb (across the palm, base, tip, away), then fore, middle, ring and little finger (knuckle, middle joint, last joint, spread)
POSES={
 "relaxed":[(6,8,10,-6),(10,17,8,1),(14,22,11,0),(17,25,12,0),(19,26,13,-1)],
 "together":[(6,6,8,-9),(4,9,5,0),(5,11,6,0),(6,13,7,0),(7,14,7,0)],
 "soft":[(4,6,8,-4),(6,13,7,0),(9,17,9,0),(11,20,10,0),(13,21,10,-1)],
 "open":[(-8,-4,-4,12),(-5,3,0,9),(-3,4,1,2),(-2,6,2,-6),(-4,6,2,-14)],
 "offer":[(-2,4,6,2),(3,10,5,2),(7,14,7,0),(10,18,9,-1),(13,20,10,-3)],
 "three":[(42,30,38,0),(-3,3,0,8),(-2,2,0,0),(0,4,1,-8),(66,84,48,-3)],
 "point":[(36,30,34,0),(-2,4,1,0),(66,86,48,0),(70,88,50,0),(70,86,48,0)],
 "fist":[(38,36,42,0),(76,92,56,0),(80,94,58,0),(80,94,58,0),(76,90,54,0)],
 "orchid":[(34,20,22,0),(4,14,6,4),(46,42,22,0),(20,24,12,-3),(-2,9,4,-9)],
 "chest":[(5,8,10,-5),(5,11,6,0),(6,13,7,0),(7,15,8,0),(8,16,8,0)],
 "clutch":[(20,18,20,-4),(26,34,20,0),(29,38,23,0),(31,40,24,0),(31,40,23,0)],
 "fold":[(6,7,9,-9),(9,14,7,0),(11,17,9,0),(13,19,10,0),(14,20,10,0)],
 "folded":[(10,10,12,-9),(12,18,9,0),(14,21,11,0),(16,23,12,0),(17,24,12,0)],
 "hold":[(24,16,18,0),(34,38,20,0),(38,42,22,0),(42,44,24,0),(44,44,24,0)]}
P=lambda name: np.array(POSES[name],float)
def turn(axis,a):
    x,y,z=axis; c,s=np.cos(a),np.sin(a); C=1-c; return np.array([[c+x*x*C,x*y*C-z*s,x*z*C+y*s],[y*x*C+z*s,c+y*y*C,y*z*C-x*s],[z*x*C-y*s,z*y*C+x*s,c+z*z*C]])
def side_by_side(q,H): return H[q+"_par"] if q+"_par" in H else np.zeros((5,4))
def joints(q,H,pose):
    """Where the joints of all fingers are in a pose."""
    pose=np.array(pose,float)+side_by_side(q,H); J=H[q+"_joints"]; N,S,L=H[q+"_N"],H[q+"_S"],H[q+"_L"]; un=lambda x: x/np.linalg.norm(x); sg=1 if np.dot(np.cross(N,L),S)<0 else -1; o=J.copy()
    for i in range(5):
        c=1+4*i; R=np.eye(3); at=J[c].copy()
        for j in range(3):
            b0=un(J[c+j+1]-J[c+j]); d=N if i else (un(N*.85+S*.45) if j==0 else un(S*.80+N*.45)); M=turn(un(np.cross(b0,d)),np.radians(pose[i][j]))
            if j==0: M=M@turn(N,np.radians(pose[i][3])*sg)
            R=R@M; at=at+R@(J[c+j+1]-J[c+j]); o[c+j+1]=at
    return o
def bend(v,q,H,pose):
    """Vertices of the hand at rest with the fingers in a pose. v: all vertices of the body at rest; returns ids and new places."""
    pose=np.array(pose,float)+side_by_side(q,H); ids=H[q+"_ids"]; W=H[q+"_w"]; J=H[q+"_joints"]; L,N,S=H[q+"_L"],H[q+"_N"],H[q+"_S"]; p=v[ids]; out=p*W[:,:1]; un=lambda x: x/np.linalg.norm(x)
    for i in range(5):
        c=1+4*i; R=np.eye(3); at=J[c].copy(); b=un(J[c+1]-J[c]); th=i==0
        for j in range(3):
            j0=J[c+j]; b0=un(J[c+j+1]-J[c+j]); a=np.radians(pose[i][j])
            if th: d=un(N*.85+S*.45) if j==0 else un(S*.80+N*.45)          # the thumb goes across the palm, then bends towards the fingers
            else: d=N
            ax=un(np.cross(b0,d)); M=turn(ax,a)
            if j==0: M=M@turn(N,np.radians(pose[i][3])*(1 if np.dot(np.cross(N,L),S)<0 else -1)) if not th else M@turn(N,np.radians(pose[i][3])*(1 if np.dot(np.cross(N,L),S)<0 else -1))
            # R carries everything before this joint
            place=at if j==0 else at; R=R@M; k=W[:,1+i*3+j:2+i*3+j]; out=out+((p-j0)@R.T+place)*k; at=place+R@(J[c+j+1]-j0)
    return ids,out
