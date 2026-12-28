"""Pictures by open image models on this machine's GPU (both Apache 2.0). Usage: paint.py jobs.json
jobs: {"model": "z-image" | "klein", "jobs": [{"prompt", "size": [w, h], "seed", "out", "images": [paths]}]}"""
import json
import sys

import torch
from PIL import Image

work = json.load(open(sys.argv[1]))
if work["model"] == "z-image":
    from diffusers import ZImagePipeline
    pipe = ZImagePipeline.from_pretrained("Tongyi-MAI/Z-Image-Turbo", torch_dtype=torch.bfloat16).to("cuda")
    options = {"num_inference_steps": 9, "guidance_scale": 0.0}
else:
    from diffusers import Flux2KleinPipeline
    pipe = Flux2KleinPipeline.from_pretrained("black-forest-labs/FLUX.2-klein-4B", torch_dtype=torch.bfloat16).to("cuda")
    options = {"num_inference_steps": 6, "guidance_scale": 1.0}
for job in work["jobs"]:
    pictures = {"image": [Image.open(p).convert("RGB") for p in job["images"]]} if job.get("images") else {}
    pipe(prompt=job["prompt"], width=job["size"][0], height=job["size"][1], generator=torch.Generator("cuda").manual_seed(job["seed"]), **pictures, **options).images[0].save(job["out"])
    print("painted", job["out"], flush=True)
