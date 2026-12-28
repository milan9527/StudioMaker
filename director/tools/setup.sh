#!/bin/bash
# Fills /mnt/work/tools once (run as root on a GPU machine with the tools mounted writable). $1: signed links, one per line: name url
set -ex; T=/mnt/work/tools; mkdir -p $T/klein $T/sculpt $T/ph $T/library/yuanmingyuan /tmp/s; cd /tmp/s
while read -r n u; do case $n in *.glb) [ -s $T/library/yuanmingyuan/$n ] || curl -sf -o $T/library/yuanmingyuan/$n "$u";; tr.tar) [ -s $T/sculpt/tr.tar ] || { curl -sf -o $T/sculpt/tr.tar.part "$u"; mv $T/sculpt/tr.tar.part $T/sculpt/tr.tar; };; *.tar) curl -sf "$u" | tar -xf - -C /tmp/s;; esac; done < "$1"
W=$T/sculpt/weights; mkdir -p $W/hub; cp -rn weights/dinov3 $W/ 2>/dev/null || true; cp -rn torch $W/ 2>/dev/null || true; cp -rn hub/* $W/hub/ 2>/dev/null || true
if [ ! -f $T/klein/kpy.tar ]; then pip install -q --no-cache-dir --target /tmp/s/kpy --extra-index-url https://download.pytorch.org/whl/cu128 torch torchvision diffusers transformers accelerate sentencepiece safetensors pillow; tar -cf $T/klein/kpy.tar.part kpy; mv $T/klein/kpy.tar.part $T/klein/kpy.tar; fi
if [ ! -f $T/sculpt/zig.tar ]; then pip install -q --target /tmp/s/zig ziglang; mkdir -p bin; printf '#!/bin/sh\nexec /tmp/w/zig/ziglang/zig cc "$@"\n' > bin/gcc; chmod +x bin/gcc; tar -cf $T/sculpt/zig.tar zig bin; fi
python - <<'P'
import json,os,urllib.request as u,time
from concurrent.futures import ThreadPoolExecutor as X
def repo(r,root,rev=None,skip=()):
    c=rev or json.load(u.urlopen(f"https://huggingface.co/api/models/{r}"))["sha"]; t=json.load(u.urlopen(f"https://huggingface.co/api/models/{r}/tree/{c}?recursive=1")); d=root(c)
    def g(x):
        p=f"{d}/{x['path']}"; os.makedirs(os.path.dirname(p),exist_ok=True)
        for k in range(5):
            if os.path.exists(p) and os.path.getsize(p)==x["size"]: return
            try: u.urlretrieve(f"https://huggingface.co/{r}/resolve/{c}/{x['path']}",p)
            except Exception as e: print(x["path"],e); time.sleep(3)
        raise SystemExit("failed "+p)
    F=[x for x in t if x["type"]=="file" and not any(s in x["path"] for s in skip)]; list(X(8).map(g,F)); print(r,sum(x["size"] for x in F)/1e9,"GB",flush=True); return c
T="/mnt/work/tools"; repo("black-forest-labs/FLUX.2-klein-4B",lambda c:T+"/klein/model",skip=("flux-2-klein-4b.safetensors",))
b=T+"/sculpt/weights/hub/models--TencentARC--Pixal3D"; c=repo("TencentARC/Pixal3D",lambda c:f"{b}/snapshots/{c}","b0cb2e1b794cab9aa0ac38a95d794a4d9337437f",("assets","_mv")); os.makedirs(b+"/refs",exist_ok=True); open(b+"/refs/main","w").write(c)
P
PH_DIR=$T/ph python $T/polyhaven.py pine_tree_01:1k fir_tree_01:1k tree_small_02:1k island_tree_02:1k island_tree_03:1k shrub_01:1k shrub_02:1k shrub_03:1k shrub_04:1k fir_sapling_medium:1k pine_sapling_medium:1k rock_moss_set_02:1k periwinkle_plant:1k grass_bermuda_01:1k rock_face_01:2k namaqualand_boulder_05:2k grass_medium_01:1k grass_medium_02:1k fern_02:1k boulder_01:2k
chmod -R a+rX $T; du -sh $T/*; echo TOOLS READY
