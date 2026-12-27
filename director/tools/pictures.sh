#!/bin/bash
# gpu run A 'bash $TOOLS/pictures.sh jobs.json'
set -e; T=/mnt/work/tools; [ -f /tmp/w/klein/.ok ] || { rm -rf /tmp/w/weights /tmp/w/tr; mkdir -p /tmp/w/klein; python $T/pcopy.py cat $T/klein/kpy.tar | tar -C /tmp/w -xf - & python $T/pcopy.py tree $T/klein/model /tmp/w/klein/model & wait -n; wait -n; touch /tmp/w/klein/.ok; }
HF_HUB_OFFLINE=1 PYTHONPATH=/tmp/w/kpy python -u $T/pictures.py "$1" 2>&1 | grep --line-buffered -v "it/s\|s/it\|Warning\|deprecate\|offline\|Loading"
