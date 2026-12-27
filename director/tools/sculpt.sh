#!/bin/bash
# gpu run A 'bash $TOOLS/sculpt.sh list.json'   (needs the whole GPU and disk; do all pictures first, or use two machines; about 2 min to start, 1 min per object)
set -e; T=/mnt/work/tools; [ -f /tmp/w/weights/.ok ] || { rm -rf /tmp/w/klein /tmp/w/kpy; mkdir -p /tmp/w/weights; python $T/pcopy.py cat $T/sculpt/tr.tar | tar -C /tmp/w -xf - & python $T/pcopy.py tree $T/sculpt/weights /tmp/w/weights & wait -n; wait -n; tar -C /tmp/w -xf $T/sculpt/zig.tar; touch /tmp/w/weights/.ok; }
export PATH=/tmp/w/bin:$PATH CC=/tmp/w/bin/gcc HF_HOME=/lab/hf HF_HUB_OFFLINE=1
python -u $T/sculpt.py "$1" 2>&1 | grep --line-buffered -a " glb \|FAILED\|Error\|PDONE\|loaded"
