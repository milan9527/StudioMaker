#!/bin/bash
# setup.sh ROOT [hand|skin|head|motion|all] : lays out a working copy of these scripts under ROOT and fetches the measured data from its makers.
#   hand: MHR (Meta, Apache-2.0) + life cast of Lincoln's left hand (Smithsonian)   skin: head scan of Lee Perry-Smith (CC BY 3.0)   head: ICT FaceKit (MIT)   motion: CMU recordings
# Nothing of it is passed on from here; every part comes from its own source. About 3 GB and 3-5 min for "all".
set -e; HERE=$(cd "$(dirname "$0")"; pwd); ROOT=$(mkdir -p "$1"; cd "$1"; pwd); W=${2:-all}; U="curl -fsSL --retry 3"; want(){ [ "$W" = all ] || [ "$W" = "$1" ]; }
cp -rn "$HERE"/{*.py,zy2,zb,zh,zr,mhr,real} "$ROOT"/; mkdir -p "$ROOT"/look "$ROOT"/zb/d "$ROOT"/zy2/{d,tex,glb}
grep -rlE '/home/ec2-user/lab|/tmp/lab|/tmp/cg/z|~/lab' "$ROOT" --include=*.py --include=*.sh | grep -v '/env/\|/pkg/\|/src/' | xargs -r sed -i "s#/home/ec2-user/lab#$ROOT#g; s#/tmp/lab2\?#$ROOT#g; s#/tmp/cg/z#$ROOT/look#g; s#~/lab#$ROOT#g"
cd "$ROOT"; [ -f zb/d/stand.npz ] || cp zb/d/stand_small.npz zb/d/stand.npz
[ -x env/bin/python ] || { python3 -m venv env; env/bin/pip -q install numpy scipy trimesh networkx pillow numba mediapipe; env/bin/pip -q uninstall -y opencv-contrib-python opencv-python; env/bin/pip -q install --force-reinstall --no-deps opencv-contrib-python-headless; env/bin/pip -q install torch --index-url https://download.pytorch.org/whl/cpu; }
[ -f face_landmarker.task ] || $U -o face_landmarker.task https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task
if want hand; then
  env/bin/python -c "from PIL import Image; Image.open('zh/base.jpg').save('zh/base.png'); Image.open('zh/d/h7/p6.jpg').save('zh/d/h7/p6.png')"
  [ -f zh/hd/hand_landmarker.task ] || $U -o zh/hd/hand_landmarker.task https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task
  [ -d mhr/pkg ] || git clone -q --depth 1 -b v1.2.2 https://github.com/facebookresearch/MHR mhr/pkg
  [ -f mhr/assets/lod0.npz ] || (cd mhr/pkg; "$ROOT"/env/bin/python -m mhr.download_assets --release v1.2.2 --lod 0 --dest "$ROOT"/mhr)
  [ -f real/linc/l.glb ] || $U -o real/linc/l.glb "https://3d-api.si.edu/content/document/3d_package:d8c642d6-4ebc-11ea-b77f-2e728ce88125/resources/lincoln_hands-150k-4096.glb"
fi
if want skin; then [ -f real/lps/x/bump.png ] || { mkdir -p real/lps/x; $U -o real/lps/lps.zip https://casual-effects.com/g3d/data10/research/model/lpshead/lpshead.zip; env/bin/python -m zipfile -e real/lps/lps.zip real/lps/x; }; fi
if want head; then [ -f ict.npz ] || { mkdir -p src; [ -d src/ICT-FaceKit ] || git clone -q --depth 1 https://github.com/USC-ICT/ICT-FaceKit src/ICT-FaceKit; env/bin/python pack_ict.py; }; fi
if want motion; then mkdir -p motion; for c in 035/35_12 035/35_13 111/111_02 113/113_02; do f=motion/$(basename $c).bvh; [ -f $f ] || $U -o $f https://raw.githubusercontent.com/una-dinosauria/cmu-mocap/master/data/$c.bvh; done; fi          # recorded walks and bows (CMU, free also for commercial work)
echo "ready: $ROOT"
