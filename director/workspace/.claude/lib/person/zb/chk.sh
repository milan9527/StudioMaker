#!/bin/bash
# chk.sh [SAMPLES] : twelve close-ups of the dressed man -> /tmp/cg/z/b1.jpg b2.jpg
cd ~/lab/zb; S=${1:-45}; A="900 900 $S film"
M=Z1 ./sv.sh k1 $A neck,0,0,0,1.52,.34 neckL,60,0,.02,1.52,.36 neckR,-60,0,-.02,1.52,.36 neckB,180,0,0,1.52,.45 | grep "Err\|again" &
M=Z2 ./sv.sh k2 $A shL,70,5,.06,1.45,.45 shR,-70,5,-.06,1.45,.45 pitL,35,-12,.14,1.33,.40 backT,180,0,0,1.33,.60 | grep "Err\|again" &
M=Z3 ./sv.sh k3 $A belt,0,0,0,1.07,.42 beltB,180,0,0,1.02,.50 slL,90,0,.0,1.20,.45 slR,-45,0,-.20,1.20,.45 | grep "Err\|again" & wait
~/lab/uvenv/bin/python - <<'P'
from PIL import Image,ImageDraw
D="/home/ec2-user/lab/zb/d/v/"; L=[("k1",n) for n in("neck","neckL","neckR","neckB")]+[("k2",n) for n in("shL","shR","pitL","backT")]+[("k3",n) for n in("belt","beltB","slL","slR")]
for k in(0,1):
    im=Image.new("RGB",(990,660))
    for i,(d,n) in enumerate(L[k*6:k*6+6]): a=Image.open(f"{D}{d}/{n}.png").convert("RGB").resize((330,330),3); ImageDraw.Draw(a).text((5,5),n,fill=(255,255,0)); im.paste(a,(i%3*330,i//3*330))
    im.save(f"/tmp/cg/z/b{k+1}.jpg",quality=89)
P
