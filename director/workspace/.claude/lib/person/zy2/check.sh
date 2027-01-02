#!/bin/bash
# check.sh [SAMPLES] : the whole head in close-ups, 15 pictures on three sheets /tmp/cg/z/k1..k3.jpg
cd ~/lab/zy2; export HAIRF=d/hair1.npz; S=${1:-60}; A="900 800 $S film"
M=Z1 ./hv.sh c1 $A crL,88,0,89,150,130 crF,0,5,0,150,130 crR,-88,0,-89,150,130 crB,180,15,0,140,140 top,0,70,0,60,260 | grep "Err\|again" &
M=Z2 ./hv.sh c2 $A erL,86,0,55,35,120 erR,-86,0,-55,35,120 erLq,50,0,85,35,120 erRq,-50,0,-85,35,120 nape,180,0,0,-40,200 | grep "Err\|again" &
M=Z3 ./hv.sh c3 $A brow,0,0,0,52,120 thF,0,0,0,-105,150 thS,88,0,20,-105,150 thQ,40,-8,0,-100,150 und,20,-35,0,20,140 | grep "Err\|again" & wait
~/lab/uvenv/bin/python - <<'P'
from PIL import Image,ImageDraw
D="/home/ec2-user/lab/zy2/d/v/"
for k,(d,L) in enumerate((("c1",("crL","crF","crR","crB","top")),("c2",("erL","erR","erLq","erRq","nape")),("c3",("brow","thF","thS","thQ","und")))):
    im=Image.new("RGB",(990,590))
    for i,n in enumerate(L): a=Image.open(f"{D}{d}/{n}.png").convert("RGB").resize((330,293),3); ImageDraw.Draw(a).text((5,5),n,fill=(255,255,0)); im.paste(a,(i%3*330,i//3*295))
    im.save(f"/tmp/cg/z/k{k+1}.jpg",quality=90)
P
