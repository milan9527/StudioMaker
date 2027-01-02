"""sword.py : a sword of the Eastern Han in its scabbard, 1.06 m, for the belt -> d/sword.npz. Own frame: s runs from the pommel (0) to the tip, u = edge to edge (towards the front of the man), v = outwards.
  Sources: iron swords of the Han are 0.9-1.2 m long with a narrow blade (3-3.5 cm), hilt bound with cord (缑), round pommel (首), guard (格), lacquered wooden scabbard with jade slide (璏) for the belt and jade chape (珌)."""
import numpy as np; O={}; tau=np.linspace(0,2*np.pi,72,endpoint=False)
def loft(name,S,A,B,pw=2.,c=(0,0),seg=72,cap=True):
    """rings along s with half widths A (u) and B (v); pw 2 = ellipse, more = boxy"""
    S,A,B=map(lambda x:np.asarray(x,float),(S,A,B)); pw=np.broadcast_to(pw,S.shape); t=np.linspace(0,2*np.pi,seg,endpoint=False); cs,sn=np.cos(t),np.sin(t); V=np.stack([np.stack([np.full(seg,s),c[0]+a*np.sign(cs)*np.abs(cs)**(2/p),c[1]+b*np.sign(sn)*np.abs(sn)**(2/p)],1) for s,a,b,p in zip(S,A,B,pw)]); n=len(S); g=np.arange(n*seg).reshape(n,seg); F=np.stack([g[:-1],g[1:],np.roll(g[1:],-1,1),np.roll(g[:-1],-1,1)],-1).reshape(-1,4); V=V.reshape(-1,3); F=np.r_[F[:,[0,1,2]],F[:,[0,2,3]]]
    if cap:
        k=len(V); V=np.r_[V,[[S[0],*c],[S[-1],*c]]]; F=np.r_[F,np.stack([np.roll(g[0],-1),g[0],np.full(seg,k)],1)[:,::-1],np.stack([g[-1],np.roll(g[-1],-1),np.full(seg,k+1)],1)[:,::-1]]
    add(name,V,F)
def add(name,V,F):
    if name in O: n=len(O[name][0]); O[name]=(np.r_[O[name][0],V],np.r_[O[name][1],F+n])
    else: O[name]=(V,F)
def bev(s0,s1,a,b,r,n=5): q=np.linspace(0,np.pi/2,n); return np.r_[s0+r*(1-np.sin(q)),s1-r*(1-np.sin(q))[::-1]] if 0 else np.r_[s0+r*(1-np.cos(q)),s1-r*(1-np.cos(q))[::-1]],np.r_[a-r*(1-np.sin(q)),(a-r*(1-np.sin(q)))[::-1]],np.r_[b-r*(1-np.sin(q)),(b-r*(1-np.sin(q)))[::-1]]
# pommel: a round bronze disc with a raised rim and a boss
S=[0,.0012,.0030,.0055,.0085,.0110,.0125]; loft("bronze",S,[.0195,.0222,.0232,.0232,.0215,.0165,.0120],[.0195,.0222,.0232,.0232,.0215,.0165,.0120]); loft("bronze",[-.0032,-.0026,-.0012,.0004],[.0030,.0065,.0092,.0100],[.0030,.0065,.0092,.0100])
for r in(.0135,.0178): a=np.linspace(0,2*np.pi,90,endpoint=False); b=np.linspace(0,2*np.pi,8,endpoint=False); V=np.stack([-.0002+.0011*np.sin(b)[None]*np.ones((90,1)),(r+.0011*np.cos(b))[None]*np.cos(a)[:,None],(r+.0011*np.cos(b))[None]*np.sin(a)[:,None]],-1).reshape(-1,3); g=np.arange(720).reshape(90,8); add("bronze",V,np.concatenate([np.stack([g,np.roll(g,-1,0),np.roll(np.roll(g,-1,0),-1,1)],-1).reshape(-1,3),np.stack([g,np.roll(np.roll(g,-1,0),-1,1),np.roll(g,-1,1)],-1).reshape(-1,3)]))
# grip: wood under a close winding of dark cord, two raised rings
n=700; s=np.linspace(.012,.172,n); w=.0122+.0018*np.sin(np.pi*np.clip((s-.012)/.16,0,1))+sum(.0024*np.exp(-.5*((s-c)/.0042)**2) for c in(.062,.112)); wind=.00055*np.abs(np.sin(np.pi*(s-.012)/.0019)); loft("grip",s,w+wind,w*.80+wind,cap=False)
# guard: cast bronze, straight to the hilt, a low point towards the blade
S,A,B=bev(.172,.190,.0300,.0118,.0030); loft("bronze",S,A,B,3.4); q=np.linspace(0,1,8); loft("bronze",.190+.0075*q,.030*(1-q)**.8+.0015,.0112*(1-.35*q),2.6)
# mouth of the scabbard, lacquered scabbard (wood in two halves), bronze mouth band
S,A,B=bev(.191,.203,.0262,.0118,.0015); loft("bronze",S,A,B,3.); s=np.linspace(.202,.992,160); f=(s-.202)/.79; loft("lacquer",s,.0248-.0042*f,.0108-.0022*f,2.7)
for c in(.375,.600,.800): S,A,B=bev(c-.0045,c+.0045,.0258-.0042*(c-.202)/.79,.0118-.0022*(c-.202)/.79,.0012); loft("bronze",S,A,B,2.7)
# chape of jade: widens a little to the end
q=np.linspace(0,1,24); w=.0208+.0052*q**1.6; r=np.minimum(1,np.sqrt(np.clip(1-((q-.90)/.10).clip(0)**2,0,1))+.15*(q>.9)); loft("jade",.985+.062*q,w*np.where(q>.9,.94+.06*r,1),(.0098+.0012*q)*np.where(q>.9,.80+.20*r,1),3.)
# slide of jade on the outer face, 9 cm long: plate, two feet, the belt goes between; ends curl
def plank(name,P,hw,th,pw=3.2):          # a bent bar: middle line P (s,v), half width along u, thickness
    P=np.asarray(P,float); d=np.gradient(P,axis=0); d/=np.linalg.norm(d,axis=1,keepdims=True); nrm=np.stack([-d[:,1],d[:,0]],1); t=np.linspace(0,2*np.pi,28,endpoint=False); cs,sn=np.cos(t),np.sin(t); u=hw*np.sign(cs)*np.abs(cs)**(2/pw); v=th/2*np.sign(sn)*np.abs(sn)**(2/pw); V=np.stack([np.stack([P[i,0]+nrm[i,0]*v,u,P[i,1]+nrm[i,1]*v],1) for i in range(len(P))]); g=np.arange(len(P)*28).reshape(-1,28); F=np.stack([g[:-1],g[1:],np.roll(g[1:],-1,1),np.roll(g[:-1],-1,1)],-1).reshape(-1,4); V=V.reshape(-1,3); k=len(V); V=np.r_[V,[V[:28].mean(0)],[V[-28:].mean(0)]]; add(name,V,np.r_[F[:,[0,1,2]],F[:,[0,2,3]],np.stack([np.roll(g[0],-1),g[0],np.full(28,k)],1),np.stack([g[-1],np.roll(g[-1],-1),np.full(28,k+1)],1)])
s0,s1=.232,.326; x=np.linspace(0,1,60); top=.0245; e=np.where(x<.10,1-np.cos((.10-x)/.10*np.pi/2),0)+np.where(x>.90,1-np.cos((x-.90)/.10*np.pi/2),0); plank("jade",np.stack([s0+(s1-s0)*x,top-.0052*e],1),.0118,.0050)
for c in(.2585,.2995): plank("jade",np.stack([np.full(6,c),np.linspace(.0095,top,6)],1),.0108,.0060,4.)
# grains in rows on the slide, as on Han jades
for i in range(11):
    for j in(-1,0,1): a=np.linspace(0,np.pi/2,5); loft("jade",[0],[0],[0]) if 0 else None; c=(s0+.012+(s1-s0-.024)*i/10,j*.0062); r=.0021; V=[[c[0]+r*np.cos(h)*np.cos(k),c[1]+r*np.cos(h)*np.sin(k),top+.0023+.0011*np.sin(h)] for h in a for k in np.linspace(0,2*np.pi,12,endpoint=False)]; g=np.arange(60).reshape(5,12); add("jade",np.array(V),np.concatenate([np.stack([g[:-1],np.roll(g[:-1],-1,1),np.roll(g[1:],-1,1)],-1).reshape(-1,3),np.stack([g[:-1],np.roll(g[1:],-1,1),g[1:]],-1).reshape(-1,3)]))
# a strap of leather through the slide, up round the belt: two falls and the loop
for c in(.3655,): y=np.linspace(0,1,80); ang=y*2*np.pi; hw=.0095; P=np.stack([c-.035+.039*np.cos(ang)*-1+0*ang,.0165+.0035+.0000*y+.0052*np.sin(ang)],1)
out={}; 
for k,(V,F) in O.items(): out[k+"_v"]=V.astype(np.float32); out[k+"_f"]=F.astype(np.int32); print(k,len(V),V.min(0).round(4),V.max(0).round(4))
np.savez("d/sword.npz",**out)
