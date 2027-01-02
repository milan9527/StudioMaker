#!/bin/bash
# hv.sh NAME W H SMP light views.. (machine ${M:-Z1})
cd ~/lab/cb; n=$1; shift; M=${M:-Z1}; HEAD=${HEAD:-bald_2}; ./py - <<P
import fm,glob,os; os.chdir("/home/ec2-user/lab/zy2"); F=[(f,f) for f in ["bk.py","hb.py","hv.py","hair2.py","d/base_s.npz","d/scalp.npy","d/wing.npy","d/crown.npz"]+["d/$HEAD"+x+".npz" for x in("_head","_dense","_hairs")]+glob.glob("tex/*.png")+([("$HAIRF")] if "$HAIRF" else []) if os.path.exists(f)]; 
for k in range(4):
    try: fm.put("$M",F); break
    except Exception as e: print("put again",k)
P
v=""; for a in "$@"; do v="$v '$a'"; done
./py fm.py sh $M "rm -rf out/$n; CROWN='$CROWN' HEAD=$HEAD HAIRF=$HAIRF CLAY=$CLAY EXPR='$EXPR' LOOK='$LOOK' EXPO=$EXPO timeout 300 blender -b --factory-startup -P hv.py -- out/$n $v 2>&1 | grep -v '^Fra\|^Saved\|^ Time\|^$\|^Time' | tail -${T:-8}"; rm -rf ~/lab/zy2/d/v/$n; ./py fm.py get $M "out/$n/*" ~/lab/zy2/d/v/$n
