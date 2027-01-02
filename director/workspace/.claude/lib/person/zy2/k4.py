import os,sys; O="out/fine"; os.makedirs(O,exist_ok=True); import torch,numpy as np; from diffusers import Flux2KleinPipeline; from PIL import Image
p=Flux2KleinPipeline.from_pretrained("/tmp/w/klein/model",torch_dtype=torch.bfloat16).to("cuda"); p.set_progress_bar_config(disable=True)
PR="Restore this blurry enlarged photo into an sharp macro photograph of the same skin, identical composition, identical colours and light: young healthy even skin with fine small pores and delicate lip lines in crisp focus, no roughness, no wrinkles. He is perfectly clean shaven: smooth skin on cheeks, chin and upper lip, absolutely no beard, no stubble, no stray hairs. Brows are neat. Matte dry skin, flat light, no moles."
PF='Extremely sharp macro photograph of plain bare human forehead skin, identical composition, colours and light as this picture: only smooth young healthy skin with fine small pores, empty and even. Nothing else: no eyes, no nose, no ears, no lips, no hair, no moles, no folds.'
# picture, name, tile list (x,y,size in the picture)
import json
for f,n,L in json.load(open("fine.json")):
    im=Image.open(f).convert("RGB")
    for k,(x,y,s) in enumerate(L):
      if len(sys.argv)>1 and str(k) not in sys.argv[1].split(','): continue
      p(image=im.crop((x,y,x+s,y+s)).resize((1280,1280),3),prompt=(PF if k<3 else PR),width=1280,height=1280,num_inference_steps=6,guidance_scale=1.0,generator=torch.Generator("cuda").manual_seed(1)).images[0].save(f"{O}/{n}_{k}.png")
print("ok")
