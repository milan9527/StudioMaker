#!/bin/bash
# hand.sh ROOT : real hands at both wrists -> ROOT/zb/d/hands.npz ; look at ROOT/look/cl5.jpg (about 4 min, needs 20 GB)
set -e; cd "$1"; R=$PWD; P=$R/env/bin/python; export PYTHONWARNINGS=ignore
(cd mhr; $P pose1.py '{"thumb0_rz":0.30,"thumb0_ry":-0.16,"thumb1_rz":0.18,"index1_ry":-0.055,"index1_rz":0.27,"index2_rz":0.40,"index3_rz":0.18,"middle1_ry":-0.01,"ring1_ry":0.085,"pinky1_ry":0.145}' | tail -1)          # the angles of the hand, radians
(cd real; [ -f linc/b.npz ] || $P look2.py; [ -f linc/fit.npz ] || $P fitl.py | tail -2 | cut -c1-300; [ -f linc/disp.npz ] || $P disp.py | grep used)
(cd zh; $P hand5.py | grep "want\|relief\|lowest"; $P gaps.py; $P clay5.py ../zb/d/hands.npz; echo "look at $R/look/cl5.jpg")
