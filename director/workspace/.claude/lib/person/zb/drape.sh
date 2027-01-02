#!/bin/bash
# drape.sh [bs] [machine]
cd ~/lab/cb; M=${2:-Z2}; ./py fm.py put $M ../zb/drape.py ../zb/d/cut.npz; ./py fm.py sh $M "python3 -c 'import warp' 2>/dev/null || pip3 install --break-system-packages -q numpy warp-lang 2>&1 | tail -1; python3 drape.py cut.npz out/drape_${1:-bs}.npz ${1:-bs} 2>&1 | grep -v '^   \|Kernel\|Module\|^Warp' | tail -${T:-14}"; sleep 1; ./py fm.py get $M "out/drape_${1:-bs}.npz" ../zb/d
