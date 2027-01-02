#!/bin/bash
# sw.sh : sword and hand from act_*0.npz
cd ~/lab/zr; P=~/lab/mhr/env/bin/python; export PYTHONWARNINGS=ignore; rm -f hilt.json; for r in 1 2; do cp act_two0.npz act_two.npz; $P swordarm.py two 2>&1 | grep "rror"; $P hilt.py 2>&1 | grep -v Warn; done; cp act_two0.npz act_two.npz; $P swordarm.py two 2>&1 | grep "rror"; $P thumb3.py 2>&1 | grep -v Warn; cp act_two0.npz act_two.npz; $P swordarm.py two 2>&1 | grep "hand off"; $P sz.py act_two.npz 30 /tmp/cg/z/sz.jpg 2>&1 | grep rror
