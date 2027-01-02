#!/bin/bash
# sim.sh ACT : robe of act_ACT.npz on the GPU -> sim_ACT.npz
cd ~/lab/cb; M=${M:-Z2}; ./py - <<P
import fm,os; os.chdir("/home/ec2-user/lab/zr"); fm.put("$M",[(f,f) for f in("simr.py","wear.py","rig.npz","act_$1.npz")]+[("../zb/d/"+f,"d/"+f) for f in("cut.npz","cloth.npz","arm.npz","boots.npz")])
P
./py fm.py sh $M "ulimit -n 4096; python3 -c 'import scipy,warp' 2>/dev/null || pip3 install --break-system-packages -q scipy numpy warp-lang 2>&1 | grep -i error; python3 simr.py act_$1.npz sim_$1.npz 2>&1 | grep -v '^Warp\|^   [^ ]*:\|^   \+\"\|^Kernel\|^Module' | tail -14"; sleep 1; ./py fm.py get $M "sim_$1.npz" ../zr
