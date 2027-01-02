#!/bin/bash
# body.sh ROOT : after hand.sh: the scanned body laid into the stand, with its joints -> ROOT/zr/body.npz (1 min). rigb.py then hangs clothes and armour on it (needs the npz of zb/), poses.py and follow.py move it
set -e; cd "$1"/zr; P=$PWD/../env/bin/python; export PYTHONWARNINGS=ignore
$P relsk.py '{"thumb0_rz":0.30,"thumb0_ry":-0.16,"thumb1_rz":0.18,"index1_ry":-0.055,"index1_rz":0.27,"index2_rz":0.40,"index3_rz":0.18,"middle1_ry":-0.01,"ring1_ry":0.085,"pinky1_ry":0.145}'; $P rest.py; $P fitb.py | grep "459\|tall"
