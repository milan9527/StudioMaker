"""Two pictures to two textured models with Pixal3D (MIT). Usage: model3d.py folder [faces], in the folder of the person. Makes only what is missing."""
import os,sys,time; os.environ.update(TORCH_HOME=os.environ["HF_HOME"]+"/torch",ATTN_BACKEND="xformers",SPARSE_ATTN_BACKEND="xformers",PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True")
R3=os.environ["PIXAL3D"]; sys.path[:0]=[R3+"/py",R3+"/Pixal3D"]; sys.path=[x for x in sys.path if x not in os.environ.get("NOT_FOR_PIXAL3D","").split(":")]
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
for c in I.IMAGE_COND_CONFIGS.values(): c["model_name"]=os.environ["HF_HOME"]+"/dinov3"
O=sys.argv[1]; FACES=int(sys.argv[2]) if len(sys.argv)>2 else 700000; t=time.time(); p=I.init_pipeline(); print("loaded",round(time.time()-t))
FOV=0.2; rot=np.array([[-1,0,0,0],[0,0,-1,0],[0,-1,0,0],[0,0,0,1]],float)
dist=I.distance_from_fov(FOV,torch.tensor([-1.,0,0]),torch.tensor([0,511]),1.0,512)["distance_from_x"]; print("distance",dist)
for n in "hface hfull".split():
    if os.path.exists(f"{O}/{n}_1.glb"): continue
    im=Image.open(f"in/{n}.png").convert("RGB"); im.putalpha(Image.open(f"in/{n}_mask.png").convert("L")); im=p.preprocess_image(im); im.save(f"{O}/{n}_pre.png")
    for seed in (1,):
        t=time.time(); torch.manual_seed(seed); ms,(_,_,res)=p.run(im,camera_params={"camera_angle_x":FOV,"distance":dist,"mesh_scale":1.0},seed=seed,preprocess_image=False,return_latent=True,pipeline_type="1536_cascade",
            sparse_structure_sampler_params=dict(steps=12,guidance_strength=7.5,guidance_rescale=.7,rescale_t=5.0),shape_slat_sampler_params=dict(steps=12,guidance_strength=7.5,guidance_rescale=.5,rescale_t=3.0),tex_slat_sampler_params=dict(steps=12,guidance_strength=1.0,guidance_rescale=0.0,rescale_t=3.0),max_num_tokens=49152)
        m=ms[0]; print(n,seed,"generated",m.vertices.shape,round(time.time()-t))
        g=o_voxel.postprocess.to_glb(vertices=m.vertices,faces=m.faces,attr_volume=m.attrs,coords=m.coords,attr_layout=p.pbr_attr_layout,grid_size=res,aabb=[[-.5,-.5,-.5],[.5,.5,.5]],decimation_target=FACES,texture_size=4096,remesh=True,remesh_band=1,remesh_project=0,verbose=False)
        g.apply_transform(rot); g.export(f"{O}/part.glb"); os.replace(f"{O}/part.glb",f"{O}/{n}_{seed}.glb"); print("glb",round(time.time()-t),"vram",round(torch.cuda.max_memory_allocated()/1e9,1)); torch.cuda.empty_cache()
