"""Pictures with FLUX.2-klein-4B (Apache-2.0): from words, or by editing 1-3 pictures. JOBS.json: [{"name","images":[paths],"prompt","width","height","seeds":[1,2]}] -> pic/NAME_SEED.jpg"""
import json, os, sys, torch
from PIL import Image
from diffusers import Flux2KleinPipeline
os.makedirs("pic", exist_ok=True); p = Flux2KleinPipeline.from_pretrained("/tmp/w/klein/model", torch_dtype=torch.bfloat16).to("cuda")
def fit(f):
    im = Image.open(f).convert("RGB"); k = min(1, 1280 / max(im.size)); return im.resize((max(16, round(im.width * k / 16) * 16), max(16, round(im.height * k / 16) * 16)), 3)
for j in json.load(open(sys.argv[1])):
    a = dict(image=[fit(f) for f in j["images"]]) if j.get("images") else {}
    for s in j.get("seeds", [1, 2]): p(prompt=j["prompt"], width=j.get("width", 1024) // 16 * 16, height=j.get("height", 1024) // 16 * 16, num_inference_steps=6, guidance_scale=1.0, generator=torch.Generator("cuda").manual_seed(s), **a).images[0].save(f"pic/{j['name']}_{s}.jpg", quality=93)
    print("PICTURE", j["name"], flush=True)
