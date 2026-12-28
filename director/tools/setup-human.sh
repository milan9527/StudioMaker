#!/bin/bash
# Adds what realistic people need to /mnt/work/tools/human (run as root on a GPU machine with the tools mounted writable; setup.sh first). $1: signed links: name url
set -ex; T=/mnt/work/tools; H=$T/human; mkdir -p $H/tasks $H/people /tmp/s; cd /tmp/s
while read -r n u; do case $n in code.tar) rm -rf $H/studiomaker; curl -sf "$u" | tar -xf - -C $H;; person-*) mkdir -p $H/people; curl -sf "$u" | tar -xf - -C $H/people;; esac; done < "$1"
# Pixal3D at 1536 fits into 44 GB only when its parts take turns on the GPU
sed -i 's/I.init_pipeline()/I.init_pipeline(low_vram=True)/; s/m=ms\[0\]; print(/m=ms[0]; torch.cuda.empty_cache(); print(/' $H/studiomaker/human/model3d.py
# the edge of the mouth is the loop with most points (74), not the widest: a wrong loop pushes the teeth out of the chin
sed -i 's/best=max(np.flatnonzero(L>12),key=lambda q: np.ptp(v\[ids\[lab\[ids\]==q\],0\]))/best=max(np.flatnonzero(L>12),key=lambda q: L[q])/' $H/studiomaker/human/lips.py; grep -q 'key=lambda q: L\[q\]' $H/studiomaker/human/lips.py
for q in face_landmarker/face_landmarker/float16/latest/face_landmarker.task:face_landmarker hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task:hand_landmarker pose_landmarker/pose_landmarker_heavy/float16/latest/pose_landmarker_heavy.task:pose; do
  [ -s $H/tasks/${q##*:}.task ] || curl -sf -o $H/tasks/${q##*:}.task https://storage.googleapis.com/mediapipe-models/${q%%:*}; done
if [ ! -f $H/hpy.tar ]; then rm -rf hpy; pip install -q --no-cache-dir --target /tmp/s/hpy --extra-index-url https://download.pytorch.org/whl/cu130 torch==2.11.0 torchvision transformers==4.57.3 diffusers==0.37.0 accelerate==1.13.0 'numpy<2.3' scipy scikit-image opencv-python-headless \
  mediapipe numba pypinyin trimesh fast-simplification sentencepiece safetensors pillow imageio-ffmpeg 'pydantic>=2.11' 'boto3>=1.42' anthropic==1.13.0 openai==3.73.0 fastapi 'pyjwt[crypto]' httpx; tar -cf $H/hpy.tar.part hpy; mv $H/hpy.tar.part $H/hpy.tar; fi
python - <<'P'
import json,os,urllib.request as u,time
from concurrent.futures import ThreadPoolExecutor as X
for r,only in (("Tongyi-MAI/Z-Image-Turbo",None),("jonatasgrosman/wav2vec2-large-xlsr-53-chinese-zh-cn",("json","txt","safetensors","bin"))):
    c=json.load(u.urlopen(f"https://huggingface.co/api/models/{r}"))["sha"]; t=json.load(u.urlopen(f"https://huggingface.co/api/models/{r}/tree/{c}?recursive=1")); b="/mnt/work/tools/human/hub/models--"+r.replace("/","--"); d=f"{b}/snapshots/{c}"
    F=[x for x in t if x["type"]=="file" and not x["path"].startswith(("assets","language_model")) and (not only or x["path"].endswith(only))]; names=[x["path"] for x in F]; F=[x for x in F if not(x["path"].endswith(".bin") and any(n.endswith(".safetensors") for n in names))]
    def g(x):
        p=f"{d}/{x['path']}"; os.makedirs(os.path.dirname(p),exist_ok=True)
        for k in range(5):
            if os.path.exists(p) and os.path.getsize(p)==x["size"]: return
            try: u.urlretrieve(f"https://huggingface.co/{r}/resolve/{c}/{x['path']}",p)
            except Exception as e: print(x["path"],e); time.sleep(3)
        raise SystemExit("failed "+p)
    list(X(8).map(g,F)); os.makedirs(b+"/refs",exist_ok=True); open(b+"/refs/main","w").write(c); print(r,sum(x["size"] for x in F)/1e9,"GB",flush=True)
P
# outlines of the design pictures: rembg with its ISNet model
if [ ! -d $H/extra/rembg ]; then pip install -q --no-cache-dir --target /tmp/extra --no-deps rembg onnxruntime pooch pymatting jsonschema jsonschema-specifications fastjsonschema referencing rpds-py platformdirs attrs coloredlogs humanfriendly protobuf flatbuffers; mkdir -p $H/extra $H/u2net; cp -r /tmp/extra/. $H/extra/; rm -rf /tmp/extra; fi
[ -d $H/u2net/models ] || PYTHONPATH=/tmp/s/hpy:$H/extra U2NET_HOME=$H/u2net python -c "from rembg import new_session; new_session('isnet-general-use')"
chmod -R a+rX $H; du -sh $H/*; echo HUMAN READY
