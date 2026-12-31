#!/bin/bash
# gpu run A 'bash $TOOLS/pictures.sh jobs.json'
set -e; T=/mnt/work/tools; W=/tmp/w; mkdir -p $W/klein
if [ ! -f $W/kpy/.ok ] || [ ! -f $W/klein/model/.ok ]; then
  n=3; [ -f $W/kpy/.ok ] || n=$((n + 6)); [ -f $W/klein/model/.ok ] || n=$((n + 15)); bash $T/room.sh $n klein kpy
  [ -f $W/kpy/.ok ] || { python $T/pcopy.py cat $T/klein/kpy.tar | tar -C $W -xf -; touch $W/kpy/.ok; } & a=$!
  [ -f $W/klein/model/.ok ] || { mkdir -p $W/klein/model; python $T/pcopy.py tree $T/klein/model $W/klein/model; touch $W/klein/model/.ok; } & b=$!
  wait $a; wait $b
fi
HF_HUB_OFFLINE=1 PYTHONPATH=/tmp/w/kpy python -u $T/pictures.py "$1" 2>&1 | grep --line-buffered -v "it/s\|s/it\|Warning\|deprecate\|offline\|Loading"
