import json,urllib.request as u,os,sys
from concurrent.futures import ThreadPoolExecutor as T
H={"User-Agent":"StudioDirector/1.0"}; R=os.environ.get("PH_DIR","ph")
def J(x): return json.load(u.urlopen(u.Request("https://api.polyhaven.com/"+x,headers=H)))
def one(a):
    n,res=a.split(":"); f=J("files/"+n)["blend"]; f=f.get(res) or f["2k"]; f=f["blend"]; d=f"{R}/{n}"; os.makedirs(d,exist_ok=True); L=[(f["url"],f"{d}/{n}.blend")]+[(v["url"],f"{d}/{k}") for k,v in f["include"].items()]
    for a,b in L:
        os.makedirs(os.path.dirname(b),exist_ok=True)
        if not os.path.exists(b): open(b,"wb").write(u.urlopen(u.Request(a,headers=H)).read())
    print(n,sum(os.path.getsize(b) for a,b in L)//2**20,"MB",flush=True)
list(T(6).map(one,sys.argv[1:]))
