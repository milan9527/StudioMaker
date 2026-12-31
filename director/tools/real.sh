#!/bin/bash
# Realistic people on a GPU machine: gpu run A 'bash $TOOLS/real.sh COMMAND ...'   (design | pick | tidy | model | audition | perform | film; see .claude/lib/real.py)
set -e; T=/mnt/work/tools; H=$T/human; W=/tmp/w; HF=$W/hf; mkdir -p $HF/hub; PY=/usr/local/bin/python
tarred() { [ -f $W/$2/.ok ] || { $PY $T/pcopy.py cat $1 | tar -C $W -xf -; touch $W/$2/.ok; }; }
tree() { [ -f $2/.ok ] || { mkdir -p $2; $PY $T/pcopy.py tree $1 $2; touch $2/.ok; }; }
room() { bash $T/room.sh "$@"; }
[ -f $W/hpy/.ok ] || { room 9 hpy people; tarred $H/hpy.tar hpy; }
Z=models--Tongyi-MAI--Z-Image-Turbo; V=models--jonatasgrosman--wav2vec2-large-xlsr-53-chinese-zh-cn; K=$HF/hub/models--black-forest-labs--FLUX.2-klein-4B
case $1 in
design) [ -f $HF/hub/$Z/.ok ] || { room 34 hpy hf/hub/$Z people; tree $H/hub/$Z $HF/hub/$Z; };;
tidy|model)  n=0; for x in klein/model=15 weights=25 tr=6; do [ -f $W/${x%=*}/.ok ] || n=$((n + ${x#*=})); done; [ $n = 0 ] || room $((n + 3)) hpy klein weights tr people; tree $T/klein/model $W/klein/model & a=$!; tree $T/sculpt/weights $W/weights & b=$!; tarred $T/sculpt/tr.tar tr; wait $a; wait $b; [ -d $W/bin ] || tar -C $W -xf $T/sculpt/zig.tar
        mkdir -p $K/refs $K/snapshots; echo -n x > $K/refs/main; ln -sfn $W/klein/model $K/snapshots/x; ln -sfn $W/weights/dinov3 $HF/dinov3; ln -sfn $W/weights/torch $HF/torch; for d in $W/weights/hub/*; do ln -sfn $d $HF/hub/$(basename $d); done;;
perform) [ -f $HF/hub/$V/.ok ] || { room 6 hpy hf/hub/$V people take film; tree $H/hub/$V $HF/hub/$V; };;
esac
export HF_HOME=$HF HF_HUB_OFFLINE=1 HUMAN_TASKS=$H/tasks PIXAL3D=$W/tr NOT_FOR_PIXAL3D=$W/hpy LOCAL_GPU=1 AWS_REGION=us-east-1 MEDIA_BUCKET=none JOBS_TABLE=none SERIES_TABLE=none HUMAN=$H CC=$W/bin/gcc PATH=$W/bin:$PATH PYTHONPATH=$W/hpy:$H:$H/extra U2NET_HOME=$H/u2net NUMBA_CACHE_DIR=$W/numba
exec $PY -u $PROJECT/.claude/lib/real.py "$@"
