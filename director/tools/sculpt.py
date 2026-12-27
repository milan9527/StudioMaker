"""Sculpture from one picture with Pixal3D (MIT). The picture: one object, whole, on plain saturated blue."""
import os,sys,time; os.environ.update(TORCH_HOME="/lab/hf/torch",ATTN_BACKEND="xformers",SPARSE_ATTN_BACKEND="xformers",PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True")
sys.path[:0]=["/tr/py","/tr/Pixal3D"]; 
import types,torch as _t,torch.nn.functional as _F          # attention by torch itself instead of xformers
_x,_o=types.ModuleType("xformers"),types.ModuleType("xformers.ops")
class _Mask:
    def __init__(s,q,k): s.q,s.k=list(q),list(k if k is not None else q)
    @classmethod
    def from_seqlens(c,q,k=None): return c(q,k)
def _att(q,k,v,attn_bias=None):
    one=lambda a,b,c: _F.scaled_dot_product_attention(a.transpose(1,2),b.transpose(1,2),c.transpose(1,2)).transpose(1,2)
    if attn_bias is None or len(attn_bias.q)==1: return one(q,k,v)
    return _t.cat([one(a,b,c) for a,b,c in zip(q.split(attn_bias.q,1),k.split(attn_bias.k,1),v.split(attn_bias.k,1))],1)
_o.memory_efficient_attention=_att; _o.fmha=types.SimpleNamespace(BlockDiagonalMask=_Mask); _x.ops=_o; sys.modules["xformers"]=_x; sys.modules["xformers.ops"]=_o
import torch,numpy as np; from PIL import Image
from pixal3d.pipelines import rembg
class NoRembg:                          # the pictures come with their outline; RMBG-2.0 is not licensed for commercial use
    def __init__(s,*a,**k): pass
    def to(s,d): return s
    def cpu(s): return s
    def cuda(s): return s
for n in dir(rembg):
    if isinstance(getattr(rembg,n),type): setattr(rembg,n,NoRembg)
import inference as I, o_voxel, math
for c in I.IMAGE_COND_CONFIGS.values(): c["model_name"]="/lab/hf/dinov3"
t=time.time(); p=I.init_pipeline(); print("loaded",round(time.time()-t))
FOV=0.2; rot=np.array([[-1,0,0,0],[0,0,-1,0],[0,-1,0,0],[0,0,0,1]],float)
dist=I.distance_from_fov(FOV,torch.tensor([-1.,0,0]),torch.tensor([0,511]),1.0,512)["distance_from_x"]; print("distance",dist)
import json,traceback
from scipy import ndimage as nd
from PIL import Image as Im
# LIST.json: [{name, picture, faces, texture}] -> glb/NAME.glb
def cut(f):
    im=Im.open(f).convert("RGB"); a=np.asarray(im).astype(np.float32)/255; b=np.median(np.r_[a[:12].reshape(-1,3),a[-12:].reshape(-1,3),a[:,:12].reshape(-1,3),a[:,-12:].reshape(-1,3)],0); d=np.abs(a-b).max(2); key=(a[...,2]-np.maximum(a[...,0],a[...,1])); kb=b[2]-max(b[0],b[1])
    bg=(key>kb*.42)|(d<.10); l,n=nd.label(bg); e=np.unique(np.r_[l[0],l[-1],l[:,0],l[:,-1]]); sz=nd.sum(bg,l,range(n+1)); keep=[k for k in range(1,n+1) if k in e or sz[k]>500]; bg=np.isin(l,keep); fg=nd.binary_opening(~bg,iterations=1); l,n=nd.label(fg); sz=nd.sum(fg,l,range(1,n+1)); fg=np.isin(l,[k+1 for k in range(n) if sz[k]>sz.max()*.02]); al=nd.gaussian_filter(fg.astype(np.float32),.7)
    g=a.copy(); lim=np.maximum(a[...,0],a[...,1])*1.02; g[...,2]=np.minimum(a[...,2],lim); o=Im.fromarray((np.dstack([g,al])*255).astype(np.uint8)); return o
os.makedirs("glb",exist_ok=True)
for j in json.load(open(sys.argv[1])):
    n,f,dec,tex=j["name"],j["picture"],j.get("faces",300000),j.get("texture",2048)
    try:
        t=time.time(); im=cut(f); im.save(f"glb/{n}_cut.png"); im=p.preprocess_image(im); torch.manual_seed(1)
        ms,(_,_,res)=p.run(im,camera_params={"camera_angle_x":FOV,"distance":dist,"mesh_scale":1.0},seed=1,preprocess_image=False,return_latent=True,pipeline_type="1024_cascade",sparse_structure_sampler_params=dict(steps=12,guidance_strength=7.5,guidance_rescale=.7,rescale_t=5.0),shape_slat_sampler_params=dict(steps=12,guidance_strength=7.5,guidance_rescale=.5,rescale_t=3.0),tex_slat_sampler_params=dict(steps=12,guidance_strength=1.0,guidance_rescale=0.0,rescale_t=3.0),max_num_tokens=49152)
        m=ms[0]; g=o_voxel.postprocess.to_glb(vertices=m.vertices,faces=m.faces,attr_volume=m.attrs,coords=m.coords,attr_layout=p.pbr_attr_layout,grid_size=res,aabb=[[-.5,-.5,-.5],[.5,.5,.5]],decimation_target=dec,texture_size=tex,remesh=True,remesh_band=1,remesh_project=0,verbose=False)
        g.apply_transform(rot); g.export(f"glb/{n}.glb"); print(n,"glb",round(time.time()-t),g.vertices.min(0).round(2),g.vertices.max(0).round(2),flush=True); torch.cuda.empty_cache()
    except Exception as e: traceback.print_exc(); print(n,"FAILED",repr(e)[:300],flush=True)
print("PDONE")
