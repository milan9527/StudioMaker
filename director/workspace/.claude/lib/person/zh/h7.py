import os,sys; O="out/h7"; os.makedirs(O,exist_ok=True); import torch; from diffusers import ZImagePipeline
p=ZImagePipeline.from_pretrained("Tongyi-MAI/Z-Image-Turbo",torch_dtype=torch.bfloat16).to("cuda"); p.set_progress_bar_config(disable=True)
T="真人摄影，超写实，医学级参考照片。一只成年东方男性的左手，手心正对镜头，手掌平放展开，四指自然伸直、微微分开，拇指向旁边张开。能看清掌纹、指节横纹、指腹纹路，肤色自然，掌心偏粉。手臂竖直，手腕在画面上方，指尖朝下，完整入画，四周留白。没有衣服，没有戒指，没有手表，没有另一只手。均匀柔光，没有阴影，纯色亮蓝色背景，细节锐利。"
for s in range(1,7): p(prompt=T,width=1024,height=1408,num_inference_steps=9,guidance_scale=0.0,generator=torch.Generator("cuda").manual_seed(s)).images[0].save(f"{O}/p{s}.png")
print("ok")
