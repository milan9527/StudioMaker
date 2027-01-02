#!/bin/bash
cd ~/lab/zr; V1="27,3,0,.97,2.1"; V2="26,3,0,1.00,2.0"; V3="-16,2,0,1.27,1.0"
(./mv.sh Z1 walk walk_a 1280 720 64 "$V1" 30 150; ./mv.sh Z1 two near_a 1280 720 64 "$V3" 42 72) > /tmp/r1.log 2>&1 &
(./mv.sh Z2 two two_a 1280 720 64 "$V2" 30 132; ./mv.sh Z2 two near_b 1280 720 64 "$V3" 72 120) > /tmp/r2.log 2>&1 &
(./mv.sh Z3 two two_b 1280 720 64 "$V2" 132 234; ./mv.sh Z3 two near_c 1280 720 64 "$V3" 120 168) > /tmp/r3.log 2>&1 &
wait; echo done > /tmp/ra.done
