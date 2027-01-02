#!/bin/bash
# rig.sh FIGURE.npz PERSON_DIR [marks.json|-] [rules.json] : body, skeleton, clothes, then a walk and a bow to judge them by (about 1 min, CPU only)
#   look at PERSON_DIR/fit.jpg (joints), walk.jpg, bow.jpg ; the measured lines must say GOOD
set -e; H=$(cd "$(dirname "$0")"; pwd); export HUMAN_DATA=${HUMAN_DATA:-$HOME/human_data} PYTHONWARNINGS=ignore; P=$HUMAN_DATA/env/bin/python; X=$1; D=$2; mkdir -p "$D"; M=""; [ -n "$3" ] && [ "$3" != - ] && M=$3
$P $H/fit.py $X $D $M 2>&1 | grep -v "^W0\|^I0\|^INFO\|^WARN"; $P $H/hang.py $X $D $4 | cut -c1-200; $P $H/clips.py walk $D $D/walk.npz 4; $P $H/rite.py $D $D/bow.npz; $P $H/preview.py $X $D $D/walk.npz $D/walk.jpg 20,26,32,38,44,50; $P $H/preview.py $X $D $D/bow.npz $D/bow.jpg 0,42,62,84,108,160
