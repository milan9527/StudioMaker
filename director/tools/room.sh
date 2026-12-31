#!/bin/bash
# room.sh GB KEEP...: before GB of models are copied to the local disk of a GPU machine, take away those not needed now. As long as there is room they stay, so that nothing is copied twice.
W=${W:-/tmp/w}; need=$1; shift
free() { df -BG --output=avail "$W" | tail -1 | tr -dc 0-9; }
for d in hf/hub/models--Tongyi-MAI--Z-Image-Turbo weights klein tr kpy hf/hub/models--jonatasgrosman--wav2vec2-large-xlsr-53-chinese-zh-cn hpy shot audition film take people; do          # large and rarely shared first
  [ "$(free)" -ge "$need" ] && exit 0
  case " $* " in *" $d "*) continue;; esac
  [ -e "$W/$d" ] && { echo "disk: removing $d"; rm -rf "$W/$d"; }
done
[ "$(free)" -ge "$need" ] || { echo "disk: only $(free) GB free on this machine, $need GB needed. Take another machine: gpu down it, gpu up a new one." >&2; exit 28; }
