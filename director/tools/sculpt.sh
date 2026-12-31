#!/bin/bash
# gpu run A 'bash $TOOLS/sculpt.sh list.json'   (needs the whole GPU: nothing else at the same time; about 2 min to start, 1 min per object)
set -e; T=/mnt/work/tools; W=/tmp/w; mkdir -p $W
if [ ! -f $W/weights/.ok ] || [ ! -f $W/tr/.ok ]; then
  n=3; [ -f $W/tr/.ok ] || n=$((n + 6)); [ -f $W/weights/.ok ] || n=$((n + 25)); bash $T/room.sh $n weights tr
  [ -f $W/tr/.ok ] || { python $T/pcopy.py cat $T/sculpt/tr.tar | tar -C $W -xf -; touch $W/tr/.ok; } & a=$!
  [ -f $W/weights/.ok ] || { mkdir -p $W/weights; python $T/pcopy.py tree $T/sculpt/weights $W/weights; touch $W/weights/.ok; } & b=$!
  wait $a; wait $b
fi
[ -d $W/bin ] || tar -C $W -xf $T/sculpt/zig.tar
export PATH=/tmp/w/bin:$PATH CC=/tmp/w/bin/gcc HF_HOME=/lab/hf HF_HUB_OFFLINE=1
python -u $T/sculpt.py "$1" 2>&1 | grep --line-buffered -a " glb \|FAILED\|Error\|PDONE\|loaded"
