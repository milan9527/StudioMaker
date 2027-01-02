"""loop.py IN OUT SECONDS : two steps of a recorded walk made into an endless one: the place where the pose comes back is found and blended"""
from move import *; f,o,sec=sys.argv[1:4]; th=np.load(f)["th"]; n=len(th); nr=[i for i in range(6,136)]; tr=[0,1,2]; best=None
for a in range(0,n-20):
    for b in range(a+20,min(a+36,n-4)):
        d=np.abs(th[a:a+4][:,nr]-th[b:b+4][:,nr]).sum()/4+3*np.abs((th[a+1:a+4][:,nr]-th[a:a+3][:,nr])-(th[b+1:b+4][:,nr]-th[b:b+3][:,nr])).sum()
        if best is None or d<best[0]: best=(d,a,b)
d,a,b=best; T=b-a; ty=PN.index("root_tx"); tz=[PN.index("root_tx"),PN.index("root_tz")]; step=th[b][tz]-th[a][tz]; step[0]=0; print("cycle",a,b,"frames",T,"seconds",round(T/24,2),"difference",round(d,3),"steps a minute",round(2*60/(T/24)))
cyc=th[a:b].copy(); err=th[b]-th[a]; err[tz]-=(th[b][tz]-th[a][tz]); u=np.arange(T)/T; cyc-=(u[:,None]-.5)*err[None]; cyc[:,tz[0]]-=u*(th[b][tz[0]]-th[a][tz[0]]); N=int(float(sec)*24); out=np.array([cyc[i%T]+0 for i in range(N)]); out[:,tz[1]]+=(np.arange(N)//T)*step[1]; np.savez(o,th=out,T=T)
