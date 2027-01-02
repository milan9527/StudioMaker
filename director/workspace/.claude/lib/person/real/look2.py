import numpy as np,trimesh,sys; from shade import view; from PIL import Image
s=trimesh.load("linc/l.glb",process=False); gs=list(s.geometry.values())
for h,k in((0,"a"),(3,"b")):
    m=trimesh.util.concatenate([trimesh.Trimesh(g.vertices,g.faces,process=False) for g in gs[h:h+3]]); m.merge_vertices(merge_tex=True,merge_norm=True); print(len(m.vertices),m.is_watertight); N=np.asarray(m.vertex_normals); V,F=np.asarray(m.vertices),np.asarray(m.faces); np.savez(f"linc/{k}.npz",V=V,F=F)
    o=[view(V,F,N,d,u) for d,u in(((1,0,.01),(0,1,0)),((0,0,1),(0,1,0)),((-1,0,.01),(0,1,0)),((0,0,-1),(0,1,0)),((0,1,0),(0,0,1)),((0,-1,0),(0,0,1)))]; Image.fromarray(np.concatenate([np.concatenate(o[:3],1),np.concatenate(o[3:],1)],0)).resize((1000,667)).save(f"/tmp/cg/z/l{k}.jpg",quality=88)
