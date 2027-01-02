#!/bin/bash
# setup.sh [DIR] : the human skeleton and recorded human movement, each from its own source (about 200 MB, 1 min). Afterwards: export HUMAN_DATA=DIR ; python = DIR/env/bin/python
#   MHR, Meta, Apache-2.0 | CMU motion capture, mocap.cs.cmu.edu, free also for commercial work | MediaPipe pose model, Apache-2.0
set -e; D=${1:-$HOME/human_data}; mkdir -p "$D/clips"; cd "$D"; U="curl -fsSL --retry 3"
[ -x env/bin/python ] || { python3 -m venv env; env/bin/pip -q install "numpy" scipy trimesh pillow numba mediapipe; env/bin/pip -q uninstall -y opencv-contrib-python opencv-python 2>/dev/null || true; env/bin/pip -q install --force-reinstall --no-deps opencv-contrib-python-headless; env/bin/pip -q install torch --index-url https://download.pytorch.org/whl/cpu; }
[ -d MHR ] || git clone -q --depth 1 -b v1.2.2 https://github.com/facebookresearch/MHR MHR
[ -f assets/lod1.npz ] || (cd MHR; "$D"/env/bin/python -m mhr.download_assets --release v1.2.2 --lod 1 --dest "$D" >/dev/null; rm -f "$D"/mhr-assets-*.zip)
[ -f pose.task ] || $U -o pose.task https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_heavy/float16/latest/pose_landmarker_heavy.task
[ -f index.txt ] || $U -o index.txt https://raw.githubusercontent.com/una-dinosauria/cmu-mocap/master/cmu-mocap-index-text.txt
echo "ready: $D"
