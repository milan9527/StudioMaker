import os,sys; O="out/k2"; os.makedirs(O,exist_ok=True); import torch; from diffusers import Flux2KleinPipeline; from PIL import Image
p=Flux2KleinPipeline.from_pretrained("/tmp/w/klein/model",torch_dtype=torch.bfloat16).to("cuda"); p.set_progress_bar_config(disable=True); G=lambda s:torch.Generator("cuda").manual_seed(s)
im=Image.open("g.png").convert("RGB").resize((1120,1400),Image.LANCZOS)
K=" Same man, exactly the same identity, same gentle relaxed expression and face proportions, flat even shadowless light, plain saturated blue background, photograph, clear even healthy skin with fine natural pores, no moles, no spots, no scars."
HR=" His long black hair is combed up tightly into a topknot on top of the head, real single hairs at the hairline, white cross-collar robe."
BD=" His head is completely shaved bald, smooth bare scalp, no hair at all on the head, the eyebrows stay, bare neck and shoulders."
V={"front":"Same front view, no make-up, natural pale lips, natural eyebrows with single hairs, the topknot is completely inside the picture."+HR,
"l90":"We see his exact left profile, camera exactly at his side, he looks straight to the left edge of the picture, neck upright."+HR,"r90":"We see his exact right profile, camera exactly at his side, he looks straight to the right edge of the picture, neck upright."+HR,
"q45":"Three-quarter view, his head is turned 45 degrees to the left of the picture."+HR,"q45r":"Three-quarter view, his head is turned 45 degrees to the right of the picture."+HR,"back":"Seen exactly from behind: back of the head, hair combed up smoothly into the topknot, nape of the neck, collar."+HR,
"bald":"Same front view, same expression."+BD,"bl90":"We see his exact left profile, camera exactly at his side, he looks straight to the left edge of the picture, neck upright."+BD,"bq45":"Three-quarter view, his head is turned 45 degrees to the left of the picture."+BD,"bq45r":"Three-quarter view, his head is turned 45 degrees to the right of the picture."+BD,
"closed":"Same front view, his eyes are gently closed."+HR,"smile":"Same front view, a slight confident warm smile, lips closed, the eyes smile too."+HR,"frown":"Same front view, stern and resolute, brows drawn together, jaw firm."+HR,"ah":"Same front view, he is speaking, mouth open saying ah, upper teeth visible."+HR,"shout":"Same front view, he shouts a command, mouth wide open, tense brows, fierce eyes."+HR,"oo":"Same front view, lips rounded and pushed forward saying oo."+HR}
for n in sys.argv[1].split(","):
    for s in map(int,sys.argv[2].split(',')): p(image=im,prompt=V[n]+K,width=1120,height=1400,num_inference_steps=6,guidance_scale=1.0,generator=G(s)).images[0].save(f"{O}/{n}_{s}.png")
print("ok")
