import os,sys; O="out/h3"; os.makedirs(O,exist_ok=True); import torch; from diffusers import ZImagePipeline
p=ZImagePipeline.from_pretrained("Tongyi-MAI/Z-Image-Turbo",torch_dtype=torch.bfloat16).to("cuda"); p.set_progress_bar_config(disable=True)
H="成年东方男性的手，三十多岁，手型宽厚有力、比例真实，指节清楚，手背有淡淡筋络和细纹，指甲短而整齐、有自然的淡粉色甲床，小麦色皮肤。"
B="真人摄影，超写实，特写，一个成年男子放松站立，穿着纯亮蓝色的绿幕抠像紧身衣，背景也是同样的纯亮蓝色。画面只拍他垂在大腿旁边的一只手和手腕：手臂竖直向下，手完全放松，四指自然微弯、彼此轻轻靠着，拇指自然垂在食指旁边，中间有一点自然的空隙，手没有用力，没有握拳，没有张开。"
E="手腕以上被蓝色袖子盖住。手完整入画，占画面大部分，均匀柔光，没有强阴影，没有戒指，没有手表，细节锐利。"
V=dict(front="从他的正前方拍，看到的是手的拇指一侧：拇指和食指在前，手背朝外。",side="从他的侧面拍，手背正对镜头，能看到四根手指和拇指。",q="从斜前方四十五度拍，同时看到手背、食指和拇指。")
for n in sys.argv[1].split(","):
    for s in map(int,sys.argv[2].split(",")): p(prompt=B+V[n]+H+E,width=1024,height=1408,num_inference_steps=9,guidance_scale=0.0,generator=torch.Generator("cuda").manual_seed(s)).images[0].save(f"{O}/{n}_{s}.png")
print("ok")
