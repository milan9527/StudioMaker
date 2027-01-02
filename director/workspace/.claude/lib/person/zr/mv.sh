#!/bin/bash
# mv.sh MACHINE ACT OUT W H SMP view from to step
cd ~/lab/cb; M=$1; shift; ./py - <<P
import fm,glob,os; os.chdir("/home/ec2-user/lab/zb"); z="../zy2/"; r="../zr/"
F=[(f,f) for f in ["bk.py","hb.py","hair2.py","fz.py","hand2.py","d/stand.npz","d/arm.npz","d/cloth.npz","d/cut.npz","d/boots.npz","d/hands.npz","d/sword.npz","d/sling.npz"]]+[(z+f,"zy/"+f) for f in ["d/base_s.npz","d/scalp.npy","d/wing.npy","d/crown.npz","d/hair1.npz","d/bald_2_head.npz","d/bald_2_dense.npz","d/bald_2_hairs.npz"]+["tex/"+os.path.basename(x) for x in glob.glob(z+"tex/*.png")]]+[("../cb/who/zhouz/b/"+x,"b/"+x) for x in("hand.npz","char.npz")]+[(r+f,f) for f in("movie.py","swordmat.py","wear.py","rig.npz","act_$1.npz","sim_$1.npz")]
fm.put("$M",F)
P
./py fm.py sh $M "/mnt/work/tools/blender/4.5/python/bin/python3.11 -c 'import scipy' 2>/dev/null; B=\$(dirname \$(readlink -f \$(which blender))); \$B/4.5/python/bin/python3.11 -c 'import scipy' 2>/dev/null || \$B/4.5/python/bin/python3.11 -m pip -q install scipy 2>&1 | grep -i error; rm -rf out/$2; HAIRF=d/hair1.npz blender -b --factory-startup -P movie.py -- $1 out/$2 $3 $4 $5 $6 $7 $8 $9 2>&1 | grep 'FRAME\|rror\|line' | tail -${T:-6}"; sleep 1; mkdir -p ../zr/v/$2; ./py fm.py get $M "out/$2/*" ../zr/v/$2
