import os,sys; O="out/a1"; os.makedirs(O,exist_ok=True); import torch; from diffusers import ZImagePipeline
p=ZImagePipeline.from_pretrained("Tongyi-MAI/Z-Image-Turbo",torch_dtype=torch.bfloat16).to("cuda"); p.set_progress_bar_config(disable=True)
B="一位三十三岁的东方男子，清秀儒雅的东汉末年统帅，面容俊朗温和，没有胡须，黑发全部束在头顶，戴鎏金小冠。身形修长挺拔，宽肩窄腰。"
C="身穿深红色交领战袍，领口露出白色中衣，窄袖，袍摆到小腿，布料厚实有自然褶皱；外罩东汉出土样式的铁札甲：几百片竖长方形的深灰色锻铁甲片用暗红色丝绳逐排编缀，甲身合体轻便，到胯部，下接两片甲裙到大腿中部，肩上是同样札甲的短披膊；甲的边缘包深棕色皮革。腰束宽皮带，青铜带钩。小臂戴深棕色皮护臂，脚穿黑色高筒皮靴。没有披风，没有头盔，没有手持兵器。铁片有磨损和暗淡光泽，做工精良，历史正剧服装，不是游戏风格，没有龙头，没有兽面。"
V=dict(full="全身定妆照，正面站立，双脚与肩同宽，双臂自然垂在身体两侧微微张开，平视镜头，从头顶到靴底完整入画，",)
for s in map(int,sys.argv[1].split(",")):
    for n,t in V.items(): p(prompt="真人摄影，超写实，历史正剧剧组服装定妆照，"+t+B+C+"柔和均匀的影棚灯光，纯浅灰色背景，八十五毫米镜头，细节锐利。",width=1088,height=1920,num_inference_steps=9,guidance_scale=0.0,generator=torch.Generator("cuda").manual_seed(s)).images[0].save(f"{O}/{n}_{s}.png")
print("ok")
