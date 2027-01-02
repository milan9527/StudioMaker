#!/bin/bash
cd ~/lab/zr; P=~/lab/mhr/env/bin/python; export PYTHONWARNINGS=ignore; $P anim.py 2>&1 | grep -v Warn
for a in walk two; do ./sim.sh $a | grep "SIM\|Err\|Trace"; done; ($P prevw.py act_walk.npz /tmp/cg/z/p4.jpg a sim_walk.npz 2>&1 | grep Err) & $P prevw.py act_two.npz /tmp/cg/z/p5.jpg 50,70,92,112,150,190 sim_two.npz 2>&1 | grep Err; wait
