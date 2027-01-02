#!/bin/bash
# sv.sh NAME W H SMP light views.. (machine ${M:-Z1})
cd ~/lab/cb; n=$1; shift; M=${M:-Z1}; ./py - <<P
import fm,glob,os; os.chdir("/home/ec2-user/lab/zb"); z="../zy2/"; F=[(f,f) for f in ["bk.py","hb.py","hair2.py","fz.py","sv.py","hand2.py","d/stand.npz","d/arm.npz","d/cloth.npz","d/cut.npz","d/boots.npz","d/hand.npz","d/hands.npz"] if os.path.exists(f)]+[(z+f,"zy/"+f) for f in ["d/base_s.npz","d/scalp.npy","d/wing.npy","d/crown.npz","d/hair1.npz","d/bald_2_head.npz","d/bald_2_dense.npz","d/bald_2_hairs.npz"]+["tex/"+os.path.basename(x) for x in glob.glob(z+"tex/*.png")]]+[("../cb/who/zhouz/b/"+x,"b/"+x) for x in("hand.npz","char.npz")]
for k in range(4):
    try: fm.put("$M",F); break
    except Exception as e: print("put again",k)
P
v=""; for a in "$@"; do v="$v '$a'"; done
./py fm.py sh $M "rm -rf out/$n; HAIRF=d/hair1.npz DIST=$DIST EXPR='$EXPR' LOOK='$LOOK' timeout 500 blender -b --factory-startup -P sv.py -- out/$n $v 2>&1 | grep -v '^Fra\|^Saved\|^ Time\|^$\|^Time' | tail -${T:-8}"; sleep 1; rm -rf ~/lab/zb/d/v/$n; ./py fm.py get $M "out/$n/*" ~/lab/zb/d/v/$n
