#!/bin/bash
# lib.sh MACHINE : builds lib/zhou there and brings it back
cd ~/lab/cb; M=$1; ./py - <<P
import fm,glob,os; os.chdir("/home/ec2-user/lab/zb"); z="../zy2/"; L="/home/ec2-user/project/StudioMaker/director/workspace/.claude/lib/"
F=[(f,f) for f in ["bk.py","hb.py","hair2.py","fz.py","lib1.py","limits.json","note.txt","swordmat.py","sword0.npy","d/sword.npz","d/sling.npz","libshow.py","hand2.py","d/stand.npz","d/arm.npz","d/cloth.npz","d/cut.npz","d/boots.npz","d/hands.npz","d/hand.npz"] if os.path.exists(f)]+[(z+f,"zy/"+f) for f in ["d/base_s.npz","d/scalp.npy","d/wing.npy","d/crown.npz","d/hair1.npz","d/bald_2_head.npz","d/bald_2_dense.npz","d/bald_2_hairs.npz"]+["tex/"+os.path.basename(x) for x in glob.glob(z+"tex/*.png")]]+[("../zr/"+f,f) for f in("rig.npz","act_walk.npz","act_two.npz")]+[("../cb/who/zhouz/b/"+x,"b/"+x) for x in("hand.npz","char.npz")]+[(f,"benchlib/"+os.path.basename(f)) for f in glob.glob(L+"*.py")]
fm.put("$M",F)
P
./py fm.py sh $M "rm -rf lib/zhou; HAIRF=d/hair1.npz blender -b --factory-startup -P lib1.py -- lib/zhou 2>&1 | grep -v '^Fra\|^\$\|^Saved\|Time:' | tail -${T:-25} | cut -c1-900"; ./py fm.py sh $M "rm -rf out/ls; blender -b --factory-startup lib/zhou/model.blend -P libshow.py -- out/ls 2>&1 | grep \"Err\|FRAME\|keys\|line\" | cut -c1-1500"; sleep 1; rm -rf ../zb/d/v/ls; ./py fm.py get $M "out/ls/*" ../zb/d/v/ls; ./py fm.py get $M "lib/zhou/*" ../zb/lib/zhou
