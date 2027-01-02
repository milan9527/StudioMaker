import os,sys; O="out/z3"; os.makedirs(O,exist_ok=True); import torch; from diffusers import ZImagePipeline
p=ZImagePipeline.from_pretrained("Tongyi-MAI/Z-Image-Turbo",torch_dtype=torch.bfloat16).to("cuda")
L="真人面部扫描参考摄影，超写实，一百毫米微距镜头，交叉偏振无影灯，正面均匀平光，没有阴影，没有高光，皮肤毛孔、细小绒毛、细纹、淡淡的痘印和肤色不均清晰可见，完全没有磨皮，没有化妆。正面头像，脸部完全正对镜头，平视，表情平静放松，嘴唇自然闭合，双眼自然睁开。纯色亮蓝色背景。"
F="一位三十三岁的东方男子，虚构人物，历史正剧里的古代名将，仪表堂堂，英俊挺拔，儒雅而有威严，成熟男人的骨相，素颜，没有口红，没有画眉。脸形修长，额头饱满，眉骨明显，浓密的剑眉微微上扬、能看见一根根眉毛，修长的丹凤眼，内双眼皮，黑亮的眼睛，眼神沉着锐利，眼角有极淡的细纹，鼻梁高挺笔直、鼻翼窄，嘴唇薄厚适中、天然淡肤色，下颌线条清楚有力，颧骨略高，脸颊略瘦。胡须刮净，唇上和下巴有极淡的青色。小麦色皮肤，毛孔明显。"
H="黑发全部向后向上梳起，在头顶束成一个小发髻，发际线自然，边缘有细短的绒发，鬓角清晰，两只耳朵完全露出，没有头饰，没有刘海。脖子修长结实，穿白色交领里衣。发髻到锁骨完整入画。"
for s in range(int(sys.argv[1]),int(sys.argv[2])): p(prompt=L+F+H,width=1408,height=1760,num_inference_steps=9,guidance_scale=0.0,generator=torch.Generator("cuda").manual_seed(s)).images[0].save(f"{O}/f{s}.png")
print("ok")
