#!/bin/bash
# bash long2.sh <version folder> <out name> <jobs>: 28 moments, two flashes of 4.5 s each, 12 s
export MUJOCO_GL=egl OMP_NUM_THREADS=1 LP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; cd $(dirname $0); D=$(pwd); v=$1; n=$2; mkdir -p s/$n; cd $v
for s in 20 50 80 110 140 170 200; do for l in 1 3 22 24; do echo $l $s $((s + 1)) $((s + 7)) $((s + 12)); done; done | xargs -P $3 -L 1 bash -c 'python3 sim.py $0 '$D'/s/'$n'/$0_$1 --shake 1 --arm 3 --light 1 --resume '$D'/v4/f/$0/at_$1.pkl --until $4 --arcs $2 4.5 $3 4.5 > '$D'/s/'$n'/$0_$1.log 2>&1'; echo done > $D/s/$n.done
