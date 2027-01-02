#!/bin/bash
# mkall.sh : body, armour, cut, drape (about 1 min)
cd ~/lab/zb; P=~/lab/uvenv/bin/python; $P pose.py | grep "head from"; $P arm.py | grep "let out\|Err"; $P cloth.py | tail -4; T=2 ./drape.sh bs ${M:-Z2}; cp d/drape_bs.npz d/drape.npz; $P collar.py | tail -7; $P mkcloth.py d/drape.npz
