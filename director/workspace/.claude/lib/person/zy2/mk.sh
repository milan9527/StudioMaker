#!/bin/bash
# geometry of the head from fit to hairs (about 1 min)
cd ~/lab/zy2; P=~/lab/uvenv/bin/python; n=${1:-bald_2}; $P fit.py $n 2>&1 | grep "walls\|still\|fit 8\|Err"; $P eyes.py $n | grep "opening\|blink\|Err"; $P dense.py $n | tail -1; $P hairs.py $n | tail -2; $P groom.py $n front_1 d/hair1 | grep "hole\|area\|Err\|done"
