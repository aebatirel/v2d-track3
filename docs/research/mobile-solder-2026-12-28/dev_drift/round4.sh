#!/bin/bash
# version C: 28 moments, then 8 whole panels, 4 at a time. bash round4.sh <version folder> <name>
export MUJOCO_GL=egl OMP_NUM_THREADS=1 LP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; cd $(dirname $0); v=$1; mkdir -p $v/r
#bash long2.sh $v $2 4
printf '%s\n' "$v l 24" "$v l 1" "$v l 3" "$v l 22" "$v f 24" "$v f 3" "$v u 2" "$v f 22" | xargs -P 4 -L 1 bash -c '
v=$0; c=$1; l=$2; k=""; [ $c = f ] && k="--flash_knocks 1"; [ $c = l ] && k="--arcs $(for t in $(seq 25 30 265); do echo -n "$t 4.5 "; done)"
cd $v; python3 sim.py $l r/${c}_$l --shake 1 --arm 3 --light 1 $k > r/${c}_$l.log 2>&1'
echo done > $v/r/done
